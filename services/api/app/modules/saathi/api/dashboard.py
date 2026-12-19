"""Dashboard aggregation and explicit demo seeding endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.dashboard import DashboardSummaryResponse
from app.modules.saathi.schemas.profile import ElderlyProfileResponse
from app.modules.saathi.services import saathi_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    include_all: bool = Query(
        default=False,
        description="ADMIN only: aggregate across all families",
    ),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> DashboardSummaryResponse:
    """Return persisted dashboard metrics, recent activity, upcoming check-ins, and profile cards."""
    table = get_table(settings)
    return saathi_service.get_dashboard_summary(
        table, current_user, include_all=include_all
    )


@router.post(
    "/demo-seed",
    response_model=List[ElderlyProfileResponse],
    status_code=status.HTTP_201_CREATED,
)
def seed_demo_records(
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> List[ElderlyProfileResponse]:
    """Explicitly seed clearly-marked demo records (is_demo=True) for previewing."""
    table = get_table(settings)
    return saathi_service.seed_demo_data(table, current_user)
