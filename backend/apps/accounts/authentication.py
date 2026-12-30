"""OIDC Bearer JWT authentication (Keycloak JWKS in oidc mode, signed HS256 in mock mode)."""

from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings
from django.db import IntegrityError, transaction
from jwt import PyJWKClient
from rest_framework import authentication, exceptions

from apps.accounts.models import ALL_ROLES, User

SEED_SUB_PREFIX = "mock-sub-"

_JWK_CLIENT: PyJWKClient | None = None


def _get_jwk_client() -> PyJWKClient:
    global _JWK_CLIENT
    if _JWK_CLIENT is None:
        _JWK_CLIENT = PyJWKClient(settings.OIDC_JWKS_URL)
    return _JWK_CLIENT


def issue_mock_token(user: User) -> str:
    """Issue a short-lived signed JWT for mock SSO mode (no passwords)."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user.oidc_sub,
        "preferred_username": user.username,
        "name": user.name,
        "email": user.email,
        "realm_access": {"roles": [user.role]},
        "ward": user.ward,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=settings.OIDC_TOKEN_TTL_SECONDS)).timestamp()),
        "iss": "bloodbridge-mock-oidc",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def _extract_role(payload: dict) -> str | None:
    realm_roles = payload.get("realm_access", {}).get("roles", [])
    for r in realm_roles:
        if r in ALL_ROLES:
            return r
    direct_role = payload.get("role")
    if direct_role in ALL_ROLES:
        return direct_role
    return None


class BloodBridgeAuthentication(authentication.BaseAuthentication):
    """Validates Authorization: Bearer <token> against Keycloak JWKS or mock OIDC key."""

    keyword = "Bearer"

    def authenticate(self, request):
        auth_header = authentication.get_authorization_header(request).decode("utf-8")
        if not auth_header:
            return None

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise exceptions.AuthenticationFailed("Invalid authorization header format.")

        token = parts[1]
        payload = self._decode_token(token)

        sub = payload.get("sub")
        role = _extract_role(payload)
        if not sub or not role:
            raise exceptions.AuthenticationFailed("Token missing required subject or role claim.")

        username = payload.get("preferred_username") or sub
        defaults = {
            "username": username,
            "name": payload.get("name") or username,
            "email": payload.get("email") or f"{username}@example.local",
            "role": role,
            "ward": payload.get("ward", ""),
            "is_active": True,
        }
        user = User.objects.filter(oidc_sub=sub).first()
        if user is None:
            user = self._link_or_create(sub, username, defaults)
        if not user.is_active:
            raise exceptions.AuthenticationFailed("User account is inactive.")
        # The identity provider owns the role: a change there takes effect on the next call.
        if user.role != role:
            user.role = role
            user.save(update_fields=["role"])
        return (user, token)

    @staticmethod
    def _link_or_create(sub: str, username: str, defaults: dict) -> User:
        """First sign-in: adopt the seeded demo row with this username, else create a user.

        Only rows still carrying the seed placeholder (``mock-sub-``) can be adopted, so a new
        identity can never take over an account that already belongs to another subject.
        """
        User.objects.filter(username=username, oidc_sub__startswith=SEED_SUB_PREFIX).update(
            oidc_sub=sub
        )
        try:
            with transaction.atomic():
                user, _ = User.objects.get_or_create(oidc_sub=sub, defaults=defaults)
        except IntegrityError as exc:
            raise exceptions.AuthenticationFailed(
                "This username is already linked to another identity."
            ) from exc
        return user

    def authenticate_header(self, request) -> str:
        return self.keyword

    def _decode_token(self, token: str) -> dict:
        try:
            if settings.AUTH_MODE == "oidc":
                signing_key = _get_jwk_client().get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["RS256", "ES256"],
                    issuer=settings.OIDC_ISSUER,
                    options={"verify_aud": False},
                )
                # Keycloak names the requesting client in ``azp`` (``aud`` is not set to it).
                if payload.get("azp") != settings.OIDC_AUDIENCE:
                    raise jwt.InvalidAudienceError("Token was issued to another client.")
                return payload
            return jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=["HS256"],
                issuer="bloodbridge-mock-oidc",
            )
        except jwt.PyJWTError as exc:
            raise exceptions.AuthenticationFailed("Invalid or expired token.") from exc
