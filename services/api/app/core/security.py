"""Authentication and role-based access control for Cognito and local dev."""

import secrets
from enum import Enum
from functools import lru_cache
from typing import Iterable, Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)
_EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)


class UserRole(str, Enum):
    """Supported authorization roles."""

    FAMILY = "FAMILY"
    ADMIN = "ADMIN"


class AuthenticatedUser(BaseModel):
    """Authenticated principal extracted from a verified JWT."""

    sub: str
    email: str
    name: Optional[str] = None
    role: UserRole = UserRole.FAMILY


@lru_cache
def _get_jwks_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


def get_dev_signing_secret(settings: Settings) -> str:
    """Return signing secret for local development mode only."""
    return settings.dev_jwt_secret or _EPHEMERAL_DEV_SECRET


def create_dev_access_token(
    user: AuthenticatedUser,
    settings: Settings,
    expires_seconds: int = 86400,
) -> str:
    """Issue a signed HS256 token for local development when Cognito is not configured."""
    import time

    now = int(time.time())
    payload = {
        "sub": user.sub,
        "email": user.email,
        "name": user.name or user.email.split("@")[0],
        "cognito:groups": [user.role.value],
        "token_use": "id",
        "iat": now,
        "exp": now + expires_seconds,
    }
    return jwt.encode(payload, get_dev_signing_secret(settings), algorithm="HS256")


def _extract_role(claims: dict) -> UserRole:
    groups = claims.get("cognito:groups") or claims.get("groups") or []
    if isinstance(groups, str):
        groups = [groups]
    normalized = {str(g).upper() for g in groups}
    if UserRole.ADMIN.value in normalized:
        return UserRole.ADMIN
    return UserRole.FAMILY


def decode_token(token: str, settings: Settings) -> AuthenticatedUser:
    """Verify and decode a Cognito or local-dev JWT token."""
    mode = settings.effective_auth_mode

    try:
        if mode == "cognito":
            if not settings.cognito_user_pool_id:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Cognito User Pool is not configured.",
                )
            issuer = (
                f"https://cognito-idp.{settings.aws_region}.amazonaws.com/"
                f"{settings.cognito_user_pool_id}"
            )
            jwks_url = f"{issuer}/.well-known/jwks.json"
            signing_key = _get_jwks_client(jwks_url).get_signing_key_from_jwt(token)

            decode_kwargs: dict = {
                "algorithms": ["RS256"],
                "issuer": issuer,
                "options": {"verify_aud": bool(settings.cognito_app_client_id)},
            }
            if settings.cognito_app_client_id:
                decode_kwargs["audience"] = settings.cognito_app_client_id

            claims = jwt.decode(token, signing_key.key, **decode_kwargs)
        else:
            claims = jwt.decode(
                token,
                get_dev_signing_secret(settings),
                algorithms=["HS256"],
            )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    sub = claims.get("sub")
    email = claims.get("email") or claims.get("cognito:username") or ""
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing subject claim.",
        )

    return AuthenticatedUser(
        sub=str(sub),
        email=str(email),
        name=claims.get("name"),
        role=_extract_role(claims),
    )


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency that authenticates the caller via Bearer JWT."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return decode_token(credentials.credentials, settings)


def require_roles(*allowed_roles: UserRole):
    """Dependency factory enforcing that the authenticated user holds one of allowed_roles."""

    allowed: Iterable[UserRole] = set(allowed_roles)

    def _dependency(
        current_user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if current_user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return _dependency
