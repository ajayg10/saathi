"""Emergency contacts endpoints for an elderly profile."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.contact import (
    EmergencyContactCreate,
    EmergencyContactReorderRequest,
    EmergencyContactResponse,
    EmergencyContactUpdate,
    PaginatedContactsResponse,
)
from app.modules.saathi.services import saathi_service

router = APIRouter(
    prefix="/profiles/{profile_id}/contacts",
    tags=["Emergency Contacts"],
)

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.get("", response_model=PaginatedContactsResponse)
def list_contacts(
    profile_id: str,
    limit: int = Query(default=20, ge=1, le=50),
    cursor: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> PaginatedContactsResponse:
    """List emergency contacts for a profile ordered by priority."""
    table = get_table(settings)
    items, next_cursor = saathi_service.list_contacts(
        table, current_user, profile_id, limit=limit, cursor=cursor
    )
    return PaginatedContactsResponse(
        items=items,
        next_cursor=next_cursor,
        count=len(items),
    )


@router.post(
    "",
    response_model=EmergencyContactResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_contact(
    profile_id: str,
    payload: EmergencyContactCreate,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> EmergencyContactResponse:
    """Add an emergency contact with validated Indian phone number."""
    table = get_table(settings)
    return saathi_service.add_contact(table, current_user, profile_id, payload)


@router.put("/reorder", response_model=List[EmergencyContactResponse])
def reorder_contacts(
    profile_id: str,
    payload: EmergencyContactReorderRequest,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> List[EmergencyContactResponse]:
    """Reorder emergency contacts and reassign priorities (1 = primary)."""
    table = get_table(settings)
    return saathi_service.reorder_contacts(
        table, current_user, profile_id, payload.contact_ids
    )


@router.patch("/{contact_id}", response_model=EmergencyContactResponse)
def update_contact(
    profile_id: str,
    contact_id: str,
    payload: EmergencyContactUpdate,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> EmergencyContactResponse:
    """Update an emergency contact."""
    table = get_table(settings)
    return saathi_service.update_contact(
        table, current_user, profile_id, contact_id, payload
    )
