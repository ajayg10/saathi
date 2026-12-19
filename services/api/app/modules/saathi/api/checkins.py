"""Check-in schedule configuration endpoints."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.checkin import CheckinSettingsResponse, CheckinSettingsUpsert
from app.modules.saathi.services import saathi_service

router = APIRouter(
    prefix="/profiles/{profile_id}/checkin-settings",
    tags=["Check-in Settings"],
)

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.get("", response_model=CheckinSettingsResponse)
def get_checkin_settings(
    profile_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> CheckinSettingsResponse:
    """Retrieve check-in schedule preferences for an elderly profile."""
    table = get_table(settings)
    return saathi_service.get_checkin_settings(table, current_user, profile_id)


@router.put("", response_model=CheckinSettingsResponse)
def upsert_checkin_settings(
    profile_id: str,
    payload: CheckinSettingsUpsert,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> CheckinSettingsResponse:
    """Configure preferred check-in times, days of week, language, and enabled status."""
    table = get_table(settings)
    return saathi_service.upsert_checkin_settings(
        table, current_user, profile_id, payload
    )
