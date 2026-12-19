"""Elderly profile CRUD endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.profile import (
    ElderlyProfileCreate,
    ElderlyProfileResponse,
    ElderlyProfileUpdate,
    PaginatedProfilesResponse,
)
from app.modules.saathi.services import saathi_service

router = APIRouter(prefix="/profiles", tags=["Elderly Profiles"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.get("", response_model=PaginatedProfilesResponse)
def list_profiles(
    limit: int = Query(default=20, ge=1, le=50),
    cursor: Optional[str] = Query(default=None),
    include_all: bool = Query(
        default=False,
        description="ADMIN only: list profiles across all families",
    ),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> PaginatedProfilesResponse:
    """List elderly profiles owned by the caller (or all profiles for ADMIN)."""
    table = get_table(settings)
    items, next_cursor = saathi_service.list_profiles(
        table,
        current_user,
        limit=limit,
        cursor=cursor,
        include_all=include_all,
    )
    return PaginatedProfilesResponse(
        items=items,
        next_cursor=next_cursor,
        count=len(items),
    )


@router.post(
    "",
    response_model=ElderlyProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_profile(
    payload: ElderlyProfileCreate,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> ElderlyProfileResponse:
    """Create a new elderly profile owned by the authenticated user."""
    table = get_table(settings)
    return saathi_service.create_profile(table, current_user, payload)


@router.get("/{profile_id}", response_model=ElderlyProfileResponse)
def get_profile(
    profile_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> ElderlyProfileResponse:
    """Retrieve a single elderly profile if owned by caller or caller is ADMIN."""
    table = get_table(settings)
    return saathi_service.get_profile(table, current_user, profile_id)


@router.patch("/{profile_id}", response_model=ElderlyProfileResponse)
def update_profile(
    profile_id: str,
    payload: ElderlyProfileUpdate,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> ElderlyProfileResponse:
    """Update an elderly profile."""
    table = get_table(settings)
    return saathi_service.update_profile(table, current_user, profile_id, payload)


@router.post("/{profile_id}/deactivate", response_model=ElderlyProfileResponse)
def deactivate_profile(
    profile_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> ElderlyProfileResponse:
    """Deactivate an elderly profile."""
    table = get_table(settings)
    return saathi_service.deactivate_profile(table, current_user, profile_id)
