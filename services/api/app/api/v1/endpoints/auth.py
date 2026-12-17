"""Authentication discovery, user info, and local dev auth endpoints."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import Settings, get_settings
from app.core.security import (
    AuthenticatedUser,
    UserRole,
    create_dev_access_token,
    get_current_user,
)
from app.db.dynamodb import get_table
from app.schemas.auth import (
    AuthConfigResponse,
    DevAuthResponse,
    DevLoginRequest,
    DevRegisterRequest,
    UserResponse,
)
from app.services.saathi_service import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/config", response_model=AuthConfigResponse)
def get_auth_config(settings: Settings = Depends(get_settings)) -> AuthConfigResponse:
    """Return active authentication mode and Cognito identifiers for the frontend."""
    return AuthConfigResponse(
        mode=settings.effective_auth_mode,
        region=settings.aws_region,
        cognito_user_pool_id=settings.cognito_user_pool_id,
        cognito_app_client_id=settings.cognito_app_client_id,
    )


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> UserResponse:
    """Return the authenticated user's identity and role."""
    return UserResponse(
        sub=current_user.sub,
        email=current_user.email,
        name=current_user.name,
        role=current_user.role,
    )


@router.post(
    "/dev/register",
    response_model=DevAuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def dev_register(
    payload: DevRegisterRequest,
    settings: Settings = Depends(get_settings),
) -> DevAuthResponse:
    """Register a user in local dev mode (disabled when Cognito is active)."""
    if settings.effective_auth_mode != "dev":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local dev registration is disabled when Cognito auth is active.",
        )

    email_key = payload.email.strip().lower()
    table = get_table(settings)
    existing = table.get_item(Key={"PK": f"USER#{email_key}", "SK": "METADATA"}).get(
        "Item"
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    sub = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    table.put_item(
        Item={
            "PK": f"USER#{email_key}",
            "SK": "METADATA",
            "GSI1PK": f"USER_SUB#{sub}",
            "GSI1SK": "METADATA",
            "entity_type": "USER",
            "sub": sub,
            "email": email_key,
            "name": payload.name.strip(),
            "role": payload.role.value,
            "password_hash": hash_password(payload.password),
            "created_at": now,
        }
    )

    user = AuthenticatedUser(
        sub=sub,
        email=email_key,
        name=payload.name.strip(),
        role=payload.role,
    )
    token = create_dev_access_token(user, settings)
    return DevAuthResponse(
        access_token=token,
        user=UserResponse(sub=user.sub, email=user.email, name=user.name, role=user.role),
    )


@router.post("/dev/login", response_model=DevAuthResponse)
def dev_login(
    payload: DevLoginRequest,
    settings: Settings = Depends(get_settings),
) -> DevAuthResponse:
    """Authenticate a user in local dev mode (disabled when Cognito is active)."""
    if settings.effective_auth_mode != "dev":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Local dev login is disabled when Cognito auth is active.",
        )

    email_key = payload.email.strip().lower()
    table = get_table(settings)
    item = table.get_item(Key={"PK": f"USER#{email_key}", "SK": "METADATA"}).get("Item")
    if not item or not verify_password(payload.password, item.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user = AuthenticatedUser(
        sub=item["sub"],
        email=item["email"],
        name=item.get("name"),
        role=UserRole(item.get("role", UserRole.FAMILY.value)),
    )
    token = create_dev_access_token(user, settings)
    return DevAuthResponse(
        access_token=token,
        user=UserResponse(sub=user.sub, email=user.email, name=user.name, role=user.role),
    )
