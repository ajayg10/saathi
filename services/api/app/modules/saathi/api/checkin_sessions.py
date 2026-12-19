"""REST endpoints for check-in workflow execution, callbacks, cancellation, and history."""

import uuid
from typing import Optional

from fastapi import APIRouter, Body, Depends, Header, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.checkin_session import (
    CheckinSessionDetailResponse,
    CheckinSessionResponse,
    ManualCheckinStartRequest,
    PaginatedCheckinSessionsResponse,
    SessionTriggerType,
    VoiceCallbackRequest,
)
from app.modules.saathi.services import checkin_workflow_service, saathi_service

router = APIRouter(tags=["Check-in Workflows"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.post(
    "/profiles/{profile_id}/checkins/start",
    response_model=CheckinSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def start_manual_checkin(
    profile_id: str,
    payload: Optional[ManualCheckinStartRequest] = Body(default=None),
    x_idempotency_key: Optional[str] = Header(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> CheckinSessionResponse:
    """Manually trigger a check-in workflow for testing or immediate verification."""
    table = get_table(settings)
    profile = saathi_service._get_authorized_profile_item(table, profile_id, current_user)
    req = payload or ManualCheckinStartRequest()
    idem_key = (
        req.idempotency_key
        or x_idempotency_key
        or f"manual:{profile_id}:{uuid.uuid4()}"
    )
    session, _ = checkin_workflow_service.start_checkin_session(
        table,
        settings,
        profile_id=profile_id,
        owner_id=profile["owner_id"],
        trigger_type=SessionTriggerType.MANUAL,
        idempotency_key=idem_key,
        target_phone_override=req.target_phone,
        bypass_schedule_enabled_check=True,
    )
    return session


@router.get(
    "/profiles/{profile_id}/checkins/sessions",
    response_model=PaginatedCheckinSessionsResponse,
)
def list_profile_checkin_sessions(
    profile_id: str,
    limit: int = Query(default=20, ge=1, le=50),
    cursor: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> PaginatedCheckinSessionsResponse:
    """List check-in sessions for an elderly profile."""
    table = get_table(settings)
    items, next_cursor = checkin_workflow_service.list_profile_sessions(
        table, current_user, profile_id, limit=limit, cursor=cursor
    )
    return PaginatedCheckinSessionsResponse(
        items=items, next_cursor=next_cursor, count=len(items)
    )


@router.get(
    "/checkins/sessions/{session_id}",
    response_model=CheckinSessionDetailResponse,
)
def get_checkin_session_detail(
    session_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> CheckinSessionDetailResponse:
    """Get a check-in session and its Step Functions / workflow execution history."""
    table = get_table(settings)
    return checkin_workflow_service.get_session_detail(
        table, settings, current_user, session_id
    )


@router.post(
    "/checkins/sessions/{session_id}/cancel",
    response_model=CheckinSessionResponse,
)
def cancel_checkin_session(
    session_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> CheckinSessionResponse:
    """Cancel an active check-in session and stop any running Step Functions execution."""
    table = get_table(settings)
    return checkin_workflow_service.cancel_checkin_session(
        table, settings, current_user, session_id
    )


@router.post(
    "/checkins/callbacks/voice",
    response_model=CheckinSessionResponse,
)
def voice_provider_callback(
    payload: VoiceCallbackRequest,
    settings: Settings = Depends(get_settings),
) -> CheckinSessionResponse:
    """Receive asynchronous VoiceProvider call status and conversation outcome."""
    table = get_table(settings)
    return checkin_workflow_service.process_voice_callback(
        table, settings, payload.model_dump()
    )
