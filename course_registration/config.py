from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlparse

from course_registration.errors import ValidationError


@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    capacity: int
    offering_id: str
    oidc_issuer: str | None
    oidc_audience: str | None
    oidc_jwks_url: str | None

    @property
    def oidc_configured(self) -> bool:
        return all(
            (
                self.oidc_issuer,
                self.oidc_audience,
                self.oidc_jwks_url,
            )
        )

    @classmethod
    def from_env(cls) -> Settings:
        environment = os.getenv("APP_ENV", "development").lower()
        if environment not in {"development", "production", "test"}:
            raise ValidationError("APP_ENV must be development, test, or production.")
        database_url = os.getenv(
            "DATABASE_URL",
            "sqlite+pysqlite:///./course-registration.db",
        )
        if environment == "production" and not database_url.startswith(
            ("postgresql://", "postgresql+psycopg://")
        ):
            raise ValidationError("Production requires a PostgreSQL DATABASE_URL.")
        try:
            capacity = int(os.getenv("OFFERING_CAPACITY", "2"))
        except ValueError as error:
            raise ValidationError(
                "OFFERING_CAPACITY must be a positive integer."
            ) from error
        if capacity < 1:
            raise ValidationError("OFFERING_CAPACITY must be a positive integer.")
        offering_id = os.getenv("OFFERING_ID", "default")
        if not offering_id or len(offering_id) > 64:
            raise ValidationError("OFFERING_ID must be 1-64 characters.")

        oidc_values = tuple(
            os.getenv(name)
            for name in ("OIDC_ISSUER", "OIDC_AUDIENCE", "OIDC_JWKS_URL")
        )
        if any(oidc_values) and not all(oidc_values):
            raise ValidationError(
                "OIDC_ISSUER, OIDC_AUDIENCE, and OIDC_JWKS_URL must be set together."
            )
        if environment == "production" and not all(oidc_values):
            raise ValidationError("Production requires OIDC configuration.")
        if environment == "production" and all(oidc_values):
            issuer_scheme = urlparse(oidc_values[0] or "").scheme
            jwks_scheme = urlparse(oidc_values[2] or "").scheme
            if issuer_scheme != "https" or jwks_scheme != "https":
                raise ValidationError(
                    "Production OIDC issuer and JWKS URLs must use HTTPS."
                )

        return cls(
            environment=environment,
            database_url=database_url,
            capacity=capacity,
            offering_id=offering_id,
            oidc_issuer=oidc_values[0],
            oidc_audience=oidc_values[1],
            oidc_jwks_url=oidc_values[2],
        )
