from __future__ import annotations

import unittest
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from jwt import PyJWKClientError
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool

from course_registration.api import create_app
from course_registration.auth import Principal
from course_registration.config import Settings
from course_registration.models import RegistrationState
from course_registration.prerequisites import PrerequisiteProviderUnavailable
from course_registration.sql_repository import (
    SqlAlchemyOfferingRepository,
)
from tests.support.clock import FrozenClock, default_test_time


class FakeAuthenticator:
    def authenticate(self, token: str) -> Principal:
        if token == "admin":
            return Principal("learner-admin", frozenset({"course-registration:admin"}))
        if token == "invalid":
            raise jwt.InvalidTokenError()
        if token == "jwks-down":
            raise PyJWKClientError("JWKS unavailable")
        if token == "invalid-subject":
            return Principal("bad subject", frozenset())
        return Principal(token, frozenset())


class FakePrerequisiteProvider:
    def __init__(self) -> None:
        self.unavailable = False
        self.ineligible: set[str] = set()
        self.failure: Exception | None = None

    def check_ready(self) -> bool:
        if self.unavailable:
            raise PrerequisiteProviderUnavailable()
        if self.failure is not None:
            raise self.failure
        return not self.unavailable

    def is_eligible(self, learner_id: str) -> bool:
        if self.unavailable:
            raise PrerequisiteProviderUnavailable()
        if self.failure is not None:
            raise self.failure
        return learner_id not in self.ineligible


class ProductionApiIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.repository = SqlAlchemyOfferingRepository(
            "sqlite+pysqlite://",
            capacity=1,
            offering_id="test-offering",
            clock=FrozenClock(default_test_time()),
            engine=self.engine,
        )
        self.prerequisites = FakePrerequisiteProvider()
        settings = Settings(
            environment="test",
            database_url="sqlite+pysqlite://",
            capacity=1,
            offering_id="test-offering",
            oidc_issuer=None,
            oidc_audience=None,
            oidc_jwks_url=None,
        )
        self.app = create_app(
            settings=settings,
            repository=self.repository,
            prerequisite_provider=self.prerequisites,
            authenticator=FakeAuthenticator(),
        )
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.client.__enter__()

    def tearDown(self) -> None:
        self.client.__exit__(None, None, None)

    def test_authenticated_enrollment_and_drop_are_self_scoped(self) -> None:
        enrollment = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(enrollment.status_code, 201)
        self.assertEqual(enrollment.json()["outcome"], "ENROLLED")

        dropped = self.client.delete(
            "/v1/registrations/me",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(dropped.status_code, 200)
        self.assertTrue(dropped.json()["dropped"])

    def test_authentication_and_admin_listing_are_enforced(self) -> None:
        unauthenticated = self.client.post("/v1/registrations")
        self.assertEqual(unauthenticated.status_code, 401)

        forbidden = self.client.get(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(forbidden.status_code, 403)

        allowed = self.client.get(
            "/v1/registrations",
            headers={"Authorization": "Bearer admin"},
        )
        self.assertEqual(allowed.status_code, 200)

    def test_invalid_bearer_and_unavailable_identity_provider(self) -> None:
        malformed = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Basic not-a-token"},
        )
        self.assertEqual(malformed.status_code, 401)

        invalid = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer invalid"},
        )
        self.assertEqual(invalid.status_code, 401)

        invalid_subject = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer invalid-subject"},
        )
        self.assertEqual(invalid_subject.status_code, 401)

        unavailable = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer jwks-down"},
        )
        self.assertEqual(unavailable.status_code, 503)

    def test_missing_auth_configuration_fails_closed(self) -> None:
        app = create_app(
            settings=Settings(
                environment="test",
                database_url="sqlite+pysqlite://",
                capacity=1,
                offering_id="test-offering",
                oidc_issuer=None,
                oidc_audience=None,
                oidc_jwks_url=None,
            ),
            repository=self.repository,
            prerequisite_provider=self.prerequisites,
        )
        with TestClient(app) as client:
            response = client.post(
                "/v1/registrations",
                headers={"Authorization": "Bearer learner-1"},
            )
        self.assertEqual(response.status_code, 503)

    def test_health_readiness_and_correlation_id(self) -> None:
        live = self.client.get(
            "/health/live",
            headers={"X-Correlation-Id": "request-123"},
        )
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.headers["X-Correlation-Id"], "request-123")
        self.assertEqual(live.headers["Cache-Control"], "no-store")
        self.assertEqual(live.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.client.get("/health/ready").status_code, 200)

        self.prerequisites.unavailable = True
        readiness = self.client.get("/health/ready")
        self.assertEqual(readiness.status_code, 503)
        self.assertEqual(
            readiness.json()["dependencies"]["prerequisites"],
            "unavailable",
        )

    def test_production_disables_interactive_api_documentation(self) -> None:
        production_app = create_app(
            settings=Settings(
                environment="production",
                database_url="postgresql+psycopg://ignored",
                capacity=1,
                offering_id="test-offering",
                oidc_issuer="https://identity.example.test/",
                oidc_audience="course-registration",
                oidc_jwks_url="https://identity.example.test/jwks",
            ),
            repository=self.repository,
            prerequisite_provider=self.prerequisites,
            authenticator=FakeAuthenticator(),
        )
        with TestClient(production_app, raise_server_exceptions=False) as client:
            self.assertEqual(client.get("/docs").status_code, 404)
            self.assertEqual(client.get("/openapi.json").status_code, 404)

    def test_readiness_handles_database_and_prerequisite_outages(self) -> None:
        with patch.object(
            self.engine,
            "connect",
            side_effect=OperationalError("SELECT 1", {}, RuntimeError("offline")),
        ):
            database_unavailable = self.client.get("/health/ready")
        self.assertEqual(database_unavailable.status_code, 503)
        self.assertEqual(
            database_unavailable.json()["dependencies"]["database"],
            "unavailable",
        )

        self.prerequisites.unavailable = True
        prerequisite_unavailable = self.client.get("/health/ready")
        self.assertEqual(prerequisite_unavailable.status_code, 503)

    def test_metrics_and_invalid_correlation_id(self) -> None:
        response = self.client.get(
            "/metrics",
            headers={"X-Correlation-Id": "invalid value with spaces"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("registration_http_requests_total", response.text)
        self.assertNotEqual(
            response.headers["X-Correlation-Id"],
            "invalid value with spaces",
        )

    def test_prerequisite_outage_fails_closed_for_enrollment(self) -> None:
        self.prerequisites.unavailable = True

        response = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.repository.enrolled_count, 0)

    def test_ineligible_and_duplicate_enrollment_results(self) -> None:
        self.prerequisites.ineligible.add("learner-1")
        ineligible = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(ineligible.status_code, 403)
        self.assertEqual(self.repository.enrolled_count, 0)

        self.prerequisites.ineligible.clear()
        first = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.prerequisites.unavailable = True
        duplicate = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json()["outcome"], "ALREADY_ENROLLED")

    def test_prerequisite_outage_drops_but_defers_promotion(self) -> None:
        first = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        second = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-2"},
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 202)

        self.prerequisites.unavailable = True
        dropped = self.client.delete(
            "/v1/registrations/me",
            headers={"Authorization": "Bearer learner-1"},
        )

        self.assertEqual(dropped.status_code, 200)
        self.assertEqual(
            dropped.json()["promotion"],
            "ELIGIBILITY_CHECK_UNAVAILABLE",
        )
        self.assertEqual(self.repository.enrolled_count, 0)

        self.prerequisites.unavailable = False
        recovered_promotion = self.client.post(
            "/v1/registrations/promote",
            headers={"Authorization": "Bearer admin"},
        )
        self.assertEqual(recovered_promotion.status_code, 200)
        self.assertEqual(
            recovered_promotion.json()["promoted"],
            ["learner-2"],
        )
        self.assertEqual(self.repository.enrolled_count, 1)

    def test_new_enrollment_does_not_jump_a_waitlist_after_outage(self) -> None:
        self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-2"},
        )
        self.prerequisites.unavailable = True
        self.client.delete(
            "/v1/registrations/me",
            headers={"Authorization": "Bearer learner-1"},
        )

        self.prerequisites.unavailable = False
        response = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-3"},
        )
        self.assertEqual(response.status_code, 202)
        enrolled = self.repository.list_registrations(
            state=RegistrationState.ENROLLED,
            limit=10,
        )
        self.assertEqual(
            [record.learner_id for record in enrolled.records], ["learner-2"]
        )

    def test_invalid_admin_filter_is_sanitized(self) -> None:
        response = self.client.get(
            "/v1/registrations?state=unknown",
            headers={"Authorization": "Bearer admin"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")

        invalid_page = self.client.get(
            "/v1/registrations?limit=101",
            headers={"Authorization": "Bearer admin"},
        )
        self.assertEqual(invalid_page.status_code, 400)
        self.assertEqual(invalid_page.json()["error"]["code"], "VALIDATION_FAILED")

    def test_not_enrolled_drop_and_no_eligible_promotion(self) -> None:
        missing_drop = self.client.delete(
            "/v1/registrations/me",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.assertEqual(missing_drop.status_code, 404)

        self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )
        self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-2"},
        )
        self.prerequisites.ineligible.add("learner-2")
        self.client.delete(
            "/v1/registrations/me",
            headers={"Authorization": "Bearer learner-1"},
        )
        promoted = self.client.post(
            "/v1/registrations/promote",
            headers={"Authorization": "Bearer admin"},
        )
        self.assertEqual(promoted.status_code, 200)
        self.assertEqual(promoted.json(), {"promoted": [], "count": 0})

    def test_unexpected_error_is_returned_as_sanitized_internal_error(self) -> None:
        self.prerequisites.failure = RuntimeError("sensitive provider detail")

        response = self.client.post(
            "/v1/registrations",
            headers={"Authorization": "Bearer learner-1"},
        )

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"]["code"], "INTERNAL_ERROR")
        self.assertNotIn("sensitive provider detail", response.text)
