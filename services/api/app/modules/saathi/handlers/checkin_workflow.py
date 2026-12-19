"""Lambda handlers for EventBridge Scheduler trigger and Step Functions tasks."""

import logging
from datetime import datetime, timezone
from typing import Any, Dict

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.dynamodb import get_table
from app.shared.providers.voice import CheckinOutcome, VoiceCallStatus
from app.modules.saathi.schemas.checkin_session import SessionTriggerType
from app.modules.saathi.services import checkin_workflow_service

logger = logging.getLogger("saathi.handlers.checkin")


def scheduler_trigger_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Invoked by EventBridge Scheduler to validate schedule and start a check-in session."""
    settings = get_settings()
    configure_logging(log_level=settings.log_level, log_format=settings.log_format)
    profile_id = event["profile_id"]
    scheduled_time = event.get("scheduled_time", "scheduled")
    # Minute-level UTC slot key ensures duplicate EventBridge deliveries are idempotent
    slot_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    idempotency_key = event.get("idempotency_key") or f"sched:{profile_id}:{scheduled_time}:{slot_utc}"

    table = get_table(settings)
    prof_resp = table.get_item(Key={"PK": f"PROFILE#{profile_id}", "SK": "METADATA"})
    profile = prof_resp.get("Item")
    if not profile:
        logger.warning("Scheduled profile not found", extra={"profile_id": profile_id})
        return {"status": "skipped", "reason": "profile_not_found"}

    session, is_duplicate = checkin_workflow_service.start_checkin_session(
        table,
        settings,
        profile_id=profile_id,
        owner_id=profile["owner_id"],
        trigger_type=SessionTriggerType.SCHEDULED,
        idempotency_key=idempotency_key,
        bypass_schedule_enabled_check=False,
    )
    return {
        "status": "duplicate_ignored" if is_duplicate else "started",
        "session_id": session.session_id,
        "execution_arn": session.execution_arn,
    }


def initiate_call_task_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Step Functions task (waitForTaskToken) that places the outbound VoiceProvider call."""
    settings = get_settings()
    session_id = event["session_id"]
    task_token = event["task_token"]
    attempt = int(event.get("attempt", 1))

    table = get_table(settings)
    item = checkin_workflow_service.initiate_call_for_session(
        table,
        settings,
        session_id=session_id,
        attempt=attempt,
        task_token=task_token,
    )
    return {
        "session_id": session_id,
        "attempt": attempt,
        "provider_call_id": item.get("provider_call_id"),
        "status": item.get("status"),
    }


def increment_attempt_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Increment attempt counter before Step Functions retries InitiateCallAndWait."""
    updated = dict(event)
    updated["attempt"] = int(event.get("attempt", 1)) + 1
    return updated


def record_outcome_task_handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Step Functions final task that persists SAFE/NEEDS_ASSISTANCE/EMERGENCY/NO_RESPONSE/UNCERTAIN."""
    settings = get_settings()
    session_id = event["session_id"]
    raw_outcome = event.get("outcome", CheckinOutcome.NO_RESPONSE.value)
    raw_call_status = event.get("call_status")

    outcome = CheckinOutcome(raw_outcome)
    call_status = VoiceCallStatus(raw_call_status) if raw_call_status else None

    table = get_table(settings)
    session = checkin_workflow_service.finalize_session_outcome(
        table,
        session_id=session_id,
        outcome=outcome,
        call_status=call_status,
        transcript_summary=event.get("transcript_summary"),
    )
    return {
        "session_id": session.session_id,
        "status": session.status.value,
        "outcome": session.outcome.value if session.outcome else None,
    }
