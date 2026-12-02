import json
import logging
import re
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Annotated, cast

import jwt
import uvicorn
from fastapi import (
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.exceptions import RequestValidationError
from jwt import PyJWKClientError
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import RequestResponseEndpoint

from course_registration.auth import Authenticator, OIDCAuthenticator, Principal
from course_registration.clock import SystemClock
from course_registration.config import Settings
from course_registration.errors import (
    DomainError,
    ErrorCode,
    PrerequisiteNotMetError,
    ValidationError,
    error_response_for,
)
from course_registration.models import RegistrationState, validate_learner_id
from course_registration.prerequisites import (
    PrerequisiteProvider,
    PrerequisiteProviderUnavailable,
    UnconfiguredPrerequisiteProvider,
    load_production_prerequisite_provider,
)
from course_registration.repository import MAX_PAGE_SIZE
from course_registration.services import DropPromotionService, EnrollmentService
from course_registration.sql_repository import (
    SqlAlchemyOfferingRepository,
    SqlBase,
)

_CORRELATION_ID = ContextVar("correlation_id", default="-")
_CORRELATION_ID_PATTERN = re.compile(r"[A-Za-z0-9._:-]{1,64}\Z")
_HTTP_REQUESTS = Counter(
    "registration_http_requests_total",
    "HTTP requests handled by the course registration API.",
    labelnames=("method", "route", "status"),
)
_HTTP_DURATION = Histogram(
    "registration_http_request_duration_seconds",
    "HTTP request latency in seconds.",
    labelnames=("method", "route"),
)
_REGISTRATION_OPERATIONS = Counter(
    "registration_operations_total",
    "Enrollment and drop operation outcomes.",
    labelnames=("operation", "outcome"),
)

logger = logging.getLogger("course_registration.api")


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": (
                    datetime.fromtimestamp(record.created, UTC)
                    .isoformat(timespec="milliseconds")
                    .replace("+00:00", "Z")
                ),
                "level": record.levelname,
                "event": record.getMessage(),
                "correlation_id": _CORRELATION_ID.get(),
            },
            separators=(",", ":"),
        )


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def create_app(
    settings: Settings | None = None,
    repository: SqlAlchemyOfferingRepository | None = None,
    prerequisite_provider: PrerequisiteProvider | None = None,
    authenticator: Authenticator | None = None,
) -> FastAPI:
    runtime_settings = Settings.from_env() if settings is None else settings
    store = repository or SqlAlchemyOfferingRepository(
        runtime_settings.database_url,
        runtime_settings.capacity,
        runtime_settings.offering_id,
        SystemClock(),
    )
    eligibility = prerequisite_provider
    if eligibility is None:
        eligibility = (
            load_production_prerequisite_provider()
            if runtime_settings.environment == "production"
            else UnconfiguredPrerequisiteProvider()
        )
    token_authenticator = authenticator
    if token_authenticator is None and runtime_settings.oidc_configured:
        token_authenticator = OIDCAuthenticator(
            cast(str, runtime_settings.oidc_issuer),
            cast(str, runtime_settings.oidc_audience),
            cast(str, runtime_settings.oidc_jwks_url),
        )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if runtime_settings.environment != "production":
            SqlBase.metadata.create_all(store.engine)
        store.ensure_offering()
        yield
        store.close()

    app = FastAPI(
        title="Course Registration API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if runtime_settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=(
            None if runtime_settings.environment == "production" else "/openapi.json"
        ),
    )
    enrollment = EnrollmentService(store, eligibility)
    dropping = DropPromotionService(store, eligibility)

    @app.middleware("http")
    async def request_context(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        supplied_id = request.headers.get("X-Correlation-Id", "")
        correlation_id = (
            supplied_id
            if _CORRELATION_ID_PATTERN.fullmatch(supplied_id)
            else str(uuid.uuid4())
        )
        token = _CORRELATION_ID.set(correlation_id)
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Correlation-Id"] = correlation_id
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "DENY")
            return response
        finally:
            route = request.scope.get("route")
            route_name = getattr(route, "path", "unmatched")
            logger.info(
                "http_request_completed method=%s route=%s status=%d",
                request.method,
                route_name,
                status,
            )
            _HTTP_REQUESTS.labels(
                request.method,
                route_name,
                str(status),
            ).inc()
            _HTTP_DURATION.labels(request.method, route_name).observe(
                time.perf_counter() - started
            )
            _CORRELATION_ID.reset(token)

    @app.exception_handler(DomainError)
    async def domain_error_handler(
        request: Request,
        exception: DomainError,
    ) -> Response:
        del request
        status_by_code = {
            ErrorCode.VALIDATION_FAILED: 400,
            ErrorCode.PREREQUISITE_NOT_MET: 403,
            ErrorCode.RESOURCE_NOT_FOUND: 404,
            ErrorCode.CONFLICT: 409,
            ErrorCode.ALREADY_ENROLLED: 409,
            ErrorCode.ALREADY_WAITLISTED: 409,
            ErrorCode.NOT_ENROLLED: 404,
            ErrorCode.RATE_LIMITED: 429,
            ErrorCode.INTERNAL_ERROR: 500,
        }
        error = error_response_for(exception)
        return Response(
            content=error.to_json(),
            status_code=status_by_code[error.code],
            media_type="application/json",
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_error_handler(
        request: Request,
        exception: RequestValidationError,
    ) -> Response:
        del request, exception
        error = error_response_for(ValidationError())
        return Response(
            content=error.to_json(),
            status_code=400,
            media_type="application/json",
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(
        request: Request,
        exception: Exception,
    ) -> Response:
        del request
        logger.error(
            "unhandled_application_error exception_type=%s",
            type(exception).__name__,
        )
        error = error_response_for(exception)
        return Response(
            content=error.to_json(),
            status_code=500,
            media_type="application/json",
        )

    def require_principal(
        authorization: str | None = Header(default=None),
    ) -> Principal:
        if authorization is None:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        scheme, separator, token = authorization.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token:
            raise HTTPException(
                status_code=401,
                detail="Authentication required.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if token_authenticator is None:
            raise HTTPException(
                status_code=503,
                detail="Identity provider is not configured.",
            )
        try:
            principal = token_authenticator.authenticate(token)
            validate_learner_id(principal.subject)
        except PyJWKClientError as error:
            logger.warning("oidc_key_provider_unavailable")
            raise HTTPException(
                status_code=503,
                detail="Identity provider is unavailable.",
            ) from error
        except (jwt.PyJWTError, ValidationError) as error:
            raise HTTPException(
                status_code=401,
                detail="Invalid bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from error
        return principal

    def require_admin(
        principal: Annotated[Principal, Depends(require_principal)],
    ) -> Principal:
        if not principal.has_scope("course-registration:admin"):
            raise HTTPException(status_code=403, detail="Insufficient permissions.")
        return principal

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/health/ready")
    def readiness() -> Response:
        dependencies: dict[str, str] = {
            "database": "unavailable",
            "identity": "configured" if token_authenticator else "unconfigured",
            "prerequisites": "unavailable",
        }
        try:
            with store.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                dependencies["database"] = "ready"
        except SQLAlchemyError:
            logger.warning("readiness_database_check_failed")
        try:
            if eligibility.check_ready():
                dependencies["prerequisites"] = "ready"
        except PrerequisiteProviderUnavailable:
            logger.warning("readiness_prerequisite_check_failed")
        ready = all(value in {"ready", "configured"} for value in dependencies.values())
        status_code = 200 if ready else 503
        return Response(
            content=json.dumps(
                {
                    "status": "ready" if ready else "not_ready",
                    "dependencies": dependencies,
                },
                separators=(",", ":"),
            ),
            status_code=status_code,
            media_type="application/json",
        )

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

    @app.post("/v1/registrations")
    def enroll_learner(
        principal: Annotated[Principal, Depends(require_principal)],
    ) -> Response:
        try:
            existing = store.find_by_learner_id(principal.subject)
            if existing is not None:
                eligible = existing.eligible
            else:
                eligible = eligibility.is_eligible(principal.subject)
            if not eligible:
                raise PrerequisiteNotMetError()
            result = enrollment.enroll(principal.subject, eligible=True)
        except PrerequisiteProviderUnavailable as error:
            raise HTTPException(
                status_code=503,
                detail="Prerequisite service is unavailable.",
            ) from error
        _REGISTRATION_OPERATIONS.labels(
            "enroll",
            result.outcome.value,
        ).inc()
        status_code = (
            201
            if result.outcome.value == "ENROLLED"
            else 202
            if result.outcome.value == "WAITLISTED"
            else 200
        )
        return Response(
            content=json.dumps(
                {"learner_id": result.learner_id, "outcome": result.outcome.value},
                separators=(",", ":"),
            ),
            status_code=status_code,
            media_type="application/json",
        )

    @app.delete("/v1/registrations/me")
    def drop_learner(
        principal: Annotated[Principal, Depends(require_principal)],
    ) -> dict[str, object]:
        result = dropping.drop(principal.subject)
        _REGISTRATION_OPERATIONS.labels(
            "drop",
            result.promotion.value,
        ).inc()
        return {
            "learner_id": result.learner_id,
            "dropped": result.dropped,
            "promotion": result.promotion.value,
        }

    @app.post("/v1/registrations/promote")
    def promote_available_waiters(
        _: Annotated[Principal, Depends(require_admin)],
    ) -> dict[str, object]:
        try:
            promoted = dropping.promote_available()
        except PrerequisiteProviderUnavailable as error:
            raise HTTPException(
                status_code=503,
                detail="Prerequisite service is unavailable.",
            ) from error
        outcome = "PROMOTED" if promoted else "NO_ELIGIBLE_WAITER"
        _REGISTRATION_OPERATIONS.labels("promotion", outcome).inc()
        return {"promoted": list(promoted), "count": len(promoted)}

    @app.get("/v1/registrations")
    def list_learner_registrations(
        _: Annotated[Principal, Depends(require_admin)],
        state: str | None = Query(default=None),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    ) -> dict[str, object]:
        registration_state = None
        if state is not None:
            try:
                registration_state = RegistrationState(state.upper())
            except ValueError as error:
                raise ValidationError(
                    "state must be ENROLLED or WAITLISTED."
                ) from error
        page = store.list_registrations(registration_state, offset, limit)
        return {
            "items": [
                {
                    "learner_id": record.learner_id,
                    "state": record.state.value,
                    "created_at": record.created_at.isoformat(),
                    "updated_at": record.updated_at.isoformat(),
                    "waitlist_sequence": record.waitlist_sequence,
                }
                for record in page.records
            ],
            "offset": page.offset,
            "limit": page.limit,
            "total": page.total,
            "has_next": page.has_next,
        }

    return app


def main() -> None:
    configure_logging()
    uvicorn.run(
        "course_registration.api:app",
        # Container exposure is restricted by the deployment ingress.
        host="0.0.0.0",  # nosec B104
        port=8000,
        access_log=False,
        timeout_graceful_shutdown=30,
        timeout_keep_alive=5,
    )


app = create_app()
