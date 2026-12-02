from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from course_registration.config import Settings
from course_registration.errors import ValidationError


class ProductionSettingsTest(unittest.TestCase):
    def _production_environment(self, **overrides: str) -> dict[str, str]:
        values = {
            "APP_ENV": "production",
            "DATABASE_URL": "postgresql+psycopg://service@db/registration",
            "OFFERING_CAPACITY": "12",
            "OFFERING_ID": "fall-2026",
            "OIDC_ISSUER": "https://identity.example.test/",
            "OIDC_AUDIENCE": "course-registration",
            "OIDC_JWKS_URL": "https://identity.example.test/jwks",
        }
        values.update(overrides)
        return values

    def test_loads_valid_production_settings(self) -> None:
        with patch.dict(os.environ, self._production_environment(), clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.environment, "production")
        self.assertEqual(settings.capacity, 12)
        self.assertTrue(settings.oidc_configured)

    def test_production_rejects_sqlite_and_missing_oidc(self) -> None:
        invalid_environments = (
            self._production_environment(
                DATABASE_URL="sqlite+pysqlite:///./registration.db"
            ),
            self._production_environment(OIDC_JWKS_URL=""),
        )
        for values in invalid_environments:
            with (
                self.subTest(values=values),
                patch.dict(os.environ, values, clear=True),
            ):
                with self.assertRaises(ValidationError):
                    Settings.from_env()

    def test_production_requires_https_oidc_urls(self) -> None:
        values = self._production_environment(
            OIDC_ISSUER="http://identity.example.test/",
        )
        with patch.dict(os.environ, values, clear=True):
            with self.assertRaises(ValidationError):
                Settings.from_env()

    def test_rejects_invalid_environment_capacity_and_offering(self) -> None:
        invalid_environments = (
            {"APP_ENV": "production-ish"},
            {"APP_ENV": "development", "OFFERING_CAPACITY": "not-a-number"},
            {"APP_ENV": "development", "OFFERING_CAPACITY": "0"},
            {"APP_ENV": "development", "OFFERING_ID": ""},
        )
        for values in invalid_environments:
            with (
                self.subTest(values=values),
                patch.dict(
                    os.environ,
                    values,
                    clear=True,
                ),
            ):
                with self.assertRaises(ValidationError):
                    Settings.from_env()

    def test_rejects_partial_and_missing_production_oidc_configuration(self) -> None:
        invalid_environments = (
            self._production_environment(OIDC_JWKS_URL=""),
            self._production_environment(
                OIDC_ISSUER="",
                OIDC_AUDIENCE="",
                OIDC_JWKS_URL="",
            ),
        )
        for values in invalid_environments:
            with (
                self.subTest(values=values),
                patch.dict(
                    os.environ,
                    values,
                    clear=True,
                ),
            ):
                with self.assertRaises(ValidationError):
                    Settings.from_env()
