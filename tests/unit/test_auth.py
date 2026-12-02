from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from course_registration.auth import OIDCAuthenticator


class OIDCAuthenticatorTest(unittest.TestCase):
    def setUp(self) -> None:
        self.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        self.authenticator = OIDCAuthenticator(
            issuer="https://identity.example.test/",
            audience="course-registration",
            jwks_url="https://identity.example.test/.well-known/jwks.json",
        )
        self.key_lookup = patch.object(
            self.authenticator._jwks,
            "get_signing_key_from_jwt",
            return_value=SimpleNamespace(key=self.private_key.public_key()),
        )
        self.key_lookup.start()
        self.addCleanup(self.key_lookup.stop)

    def _token(self, **overrides: object) -> str:
        now = datetime.now(UTC)
        claims: dict[str, object] = {
            "iss": "https://identity.example.test/",
            "aud": "course-registration",
            "sub": "learner-1",
            "iat": now,
            "exp": now + timedelta(minutes=5),
            "scope": "course-registration:read course-registration:write",
        }
        claims.update(overrides)
        return jwt.encode(claims, self.private_key, algorithm="RS256")

    def test_authenticates_valid_token_and_scopes(self) -> None:
        principal = self.authenticator.authenticate(self._token())

        self.assertEqual(principal.subject, "learner-1")
        self.assertTrue(principal.has_scope("course-registration:write"))
        self.assertFalse(principal.has_scope("course-registration:admin"))

    def test_rejects_expired_or_wrong_audience_tokens(self) -> None:
        expired = self._token(exp=datetime.now(UTC) - timedelta(seconds=1))
        wrong_audience = self._token(aud="other-service")

        with self.assertRaises(jwt.ExpiredSignatureError):
            self.authenticator.authenticate(expired)
        with self.assertRaises(jwt.InvalidAudienceError):
            self.authenticator.authenticate(wrong_audience)

    def test_rejects_tokens_without_subject(self) -> None:
        token = self._token(sub="")

        with self.assertRaises(jwt.InvalidTokenError):
            self.authenticator.authenticate(token)
