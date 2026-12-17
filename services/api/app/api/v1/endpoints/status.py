"""Status endpoint for API v1."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.system import PhaseCapabilities, StatusResponse

router = APIRouter(tags=["System"])


@router.get(
    "/status",
    response_model=StatusResponse,
    summary="Get API v1 operational status",
)
def get_api_status(settings: Settings = Depends(get_settings)) -> StatusResponse:
    """Return versioned service status and Phase 0 capability flags."""
    return StatusResponse(
        status="operational",
        api_version="v1",
        service=f"{settings.app_name.lower()}-api",
        region=settings.aws_region,
        phase="Phase 0 - Foundation",
        capabilities=PhaseCapabilities(),
        timestamp=datetime.now(timezone.utc),
    )
