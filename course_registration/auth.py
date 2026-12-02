from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

import jwt
from jwt import PyJWKClient


@dataclass(frozen=True)
class Principal:
    subject: str
    scopes: frozenset[str]

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


class Authenticator(Protocol):
    def authenticate(self, token: str) -> Principal: ...


class OIDCAuthenticator:
    def __init__(
        self,
        issuer: str,
        audience: str,
        jwks_url: str,
    ) -> None:
        if not issuer or not audience or not jwks_url:
            raise ValueError("OIDC issuer, audience, and JWKS URL are required.")
        self._issuer = issuer
        self._audience = audience
        self._jwks = PyJWKClient(
            jwks_url,
            cache_jwk_set=True,
            lifespan=300,
            timeout=3,
        )

    def authenticate(self, token: str) -> Principal:
        signing_key = self._jwks.get_signing_key_from_jwt(token)
        claims: dict[str, Any] = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=self._audience,
            issuer=self._issuer,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise jwt.InvalidTokenError("Token subject is missing.")
        raw_scopes = claims.get("scope", "")
        scopes = set(raw_scopes.split()) if isinstance(raw_scopes, str) else set()
        raw_scp = claims.get("scp", [])
        if isinstance(raw_scp, list):
            scopes.update(value for value in raw_scp if isinstance(value, str))
        return Principal(subject=subject, scopes=frozenset(scopes))
