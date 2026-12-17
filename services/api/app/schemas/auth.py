"""Authentication and user schemas."""

from typing import Optional
from pydantic import BaseModel, Field

from app.core.security import UserRole


class AuthConfigResponse(BaseModel):
    """Public auth configuration discovered by the frontend."""

    mode: str
    region: str
    cognito_user_pool_id: Optional[str] = None
    cognito_app_client_id: Optional[str] = None


class UserResponse(BaseModel):
    """Authenticated user details."""

    sub: str
    email: str
    name: Optional[str] = None
    role: UserRole


class DevRegisterRequest(BaseModel):
    """Local dev registration payload (active only when auth_mode=dev)."""

    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=120)
    role: UserRole = UserRole.FAMILY


class DevLoginRequest(BaseModel):
    """Local dev login payload (active only when auth_mode=dev)."""

    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class DevAuthResponse(BaseModel):
    """JWT response for local dev authentication."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse
