"""Phase 3 endpoints: Hindi/English voice conversation, simulator, and Exotel webhook."""

import json
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.shared.providers.voice import VoiceCallStatus, verify_webhook_signature
from app.modules.saathi.schemas.checkin_session import (
    CheckinSessionResponse,
    SessionTriggerType,
)
from app.modules.saathi.schemas.voice_ai import (
    ConversationStepRequest,
    ConversationStepResponse,
)
from app.modules.saathi.services import checkin_workflow_service, saathi_service
from app.modules.saathi.services.conversation_engine import advance_conversation
from app.modules.winter.services.today import get_tonight_low

router = APIRouter(tags=["Voice AI & Exotel"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)

CITY_COORDS = {
    "delhi": (28.61, 77.21), "lucknow": (26.85, 80.95), "chandigarh": (30.73, 76.78),
    "jaipur": (26.91, 75.79), "patna": (25.59, 85.14),
}


def _cold_night(settings: Settings, profile: dict, scenario: Optional[str]) -> bool:
    if scenario == "cold_night" and settings.demo_enabled:
        return True
    location = (profile.get("location") or "").lower()
    lat, lon = next((c for city, c in CITY_COORDS.items() if city in location), CITY_COORDS["delhi"])
    low = get_tonight_low(lat, lon)
    return low is not None and low <= 4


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

    cold = not payload.turns and _cold_night(settings, profile, payload.scenario)
    step_result = advance_conversation(settings, payload, cold_night=cold)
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
