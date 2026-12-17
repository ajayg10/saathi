"""Phase 3 endpoints: Hindi/English voice conversation, simulator, and Exotel webhook."""

import json
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.providers.voice import VoiceCallStatus, verify_webhook_signature
from app.schemas.checkin_session import (
    CheckinSessionResponse,
    SessionTriggerType,
)
from app.schemas.voice_ai import (
    ConversationStepRequest,
    ConversationStepResponse,
)
from app.services import checkin_workflow_service, saathi_service
from app.services.conversation_engine import advance_conversation

router = APIRouter(tags=["Voice AI & Exotel"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.post("/voice/conversation/step", response_model=ConversationStepResponse)
def conversation_step(
    payload: ConversationStepRequest,
    settings: Settings = Depends(get_settings),
) -> ConversationStepResponse:
    """Advance a Hindi/English voice check-in turn and run safety-guarded AI analysis."""
    return advance_conversation(settings, payload)


@router.post(
    "/profiles/{profile_id}/checkins/simulate-conversation",
    response_model=ConversationStepResponse,
)
def simulate_profile_conversation(
    profile_id: str,
    payload: ConversationStepRequest,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> ConversationStepResponse:
    """Run a local Hindi/English voice conversation and persist final outcome to DynamoDB."""
    table = get_table(settings)
    profile = saathi_service._get_authorized_profile_item(table, profile_id, current_user)

    step_result = advance_conversation(settings, payload)
    if step_result.should_end_call and step_result.final_outcome:
        session, _ = checkin_workflow_service.start_checkin_session(
            table,
            settings,
            profile_id=profile_id,
            owner_id=profile["owner_id"],
            trigger_type=SessionTriggerType.MANUAL,
            idempotency_key=f"sim:{profile_id}:{uuid.uuid4()}",
            target_phone_override="+919999999999",
            bypass_schedule_enabled_check=True,
        )
        checkin_workflow_service.finalize_session_outcome(
            table,
            session_id=session.session_id,
            outcome=step_result.final_outcome,
            call_status=VoiceCallStatus.COMPLETED,
            transcript_summary=(
                step_result.analysis.conversation_summary
                if step_result.analysis
                else None
            ),
        )
    return step_result


@router.post("/voice/exotel/webhook", response_model=CheckinSessionResponse)
async def exotel_webhook(
    request: Request,
    x_exotel_signature: Optional[str] = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> CheckinSessionResponse:
    """Securely handle Exotel Connect Voice AI status & outcome webhooks."""
    raw_body = await request.body()
    if not verify_webhook_signature(
        raw_body, x_exotel_signature, settings.exotel_webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Exotel webhook signature.",
        )

    content_type = request.headers.get("content-type", "")
    payload: Dict[str, Any]
    if "application/json" in content_type:
        payload = json.loads(raw_body.decode("utf-8"))
    else:
        form = await request.form()
        payload = dict(form)

    table = get_table(settings)
    return checkin_workflow_service.process_voice_callback(table, settings, payload)
