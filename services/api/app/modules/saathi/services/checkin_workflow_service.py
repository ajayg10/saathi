"""Check-in session lifecycle, idempotency, Step Functions, and callback handling."""

import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.core.config import Settings
from app.core.security import AuthenticatedUser, UserRole
from app.db.dynamodb import query_paginated
from app.shared.providers.voice import (
    CheckinOutcome,
    ExotelVoiceProvider,
    VoiceCallCallbackPayload,
    VoiceCallStatus,
    get_voice_provider,
)
from app.modules.saathi.schemas.checkin_session import (
    CheckinSessionDetailResponse,
    CheckinSessionResponse,
    CheckinSessionStatus,
    SessionTriggerType,
    WorkflowHistoryEvent,
)
from app.modules.saathi.schemas.contact import ContactDesignation
from app.modules.saathi.schemas.profile import ConsentStatus, PreferredLanguage, ProfileStatus
from app.modules.saathi.services import saathi_service
from app.modules.saathi.services.metrics_service import emit_metric
from app.shared.realtime.realtime_service import publish_realtime_event

logger = logging.getLogger("saathi.checkin_workflow")

_ACTIVE_SESSION_STATUSES = {
    CheckinSessionStatus.PENDING.value,
    CheckinSessionStatus.CALL_INITIATED.value,
    CheckinSessionStatus.AWAITING_CALLBACK.value,
    CheckinSessionStatus.RETRY_SCHEDULED.value,
}
STALE_SESSION_AFTER = timedelta(minutes=10)


def expire_if_stale(table, item: Dict[str, Any], now: Optional[datetime] = None) -> bool:
    if item.get("status") not in _ACTIVE_SESSION_STATUSES:
        return False
    updated = datetime.fromisoformat(str(item.get("updated_at") or item["created_at"]).replace("Z", "+00:00"))
    if updated.tzinfo is None:
        updated = updated.replace(tzinfo=timezone.utc)
    if (now or _now_utc()) - updated < STALE_SESSION_AFTER:
        return False
    item["status"] = CheckinSessionStatus.EXPIRED.value
    item["task_token"] = None
    item["updated_at"] = _now_iso()
    _append_local_event(item, "ExecutionTimedOut", "ExpireStaleSession", "No callback for 10 minutes; session expired")
    _save_session_item(table, item)
    return True


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now_utc().isoformat()


def _item_to_session(item: Dict[str, Any]) -> CheckinSessionResponse:
    return CheckinSessionResponse(
        session_id=item["session_id"],
        profile_id=item["profile_id"],
        owner_id=item["owner_id"],
        profile_name=item["profile_name"],
        trigger_type=SessionTriggerType(item["trigger_type"]),
        status=CheckinSessionStatus(item["status"]),
        outcome=CheckinOutcome(item["outcome"]) if item.get("outcome") else None,
        call_status=(
            VoiceCallStatus(item["call_status"]) if item.get("call_status") else None
        ),
        provider_name=item.get("provider_name", "mock"),
        provider_call_id=item.get("provider_call_id"),
        target_phone=item.get("target_phone"),
        language=PreferredLanguage(item.get("language", "en")),
        attempt=int(item.get("attempt", 1)),
        max_retries=int(item.get("max_retries", 2)),
        retry_delay_seconds=int(item.get("retry_delay_seconds", 300)),
        idempotency_key=item["idempotency_key"],
        execution_arn=item.get("execution_arn"),
        transcript_summary=item.get("transcript_summary"),
        created_at=item["created_at"],
        updated_at=item["updated_at"],
        completed_at=item.get("completed_at"),
        cancelled_at=item.get("cancelled_at"),
    )


def _append_local_event(
    item: Dict[str, Any], event_type: str, state_name: str, detail: str
) -> None:
    events: List[Dict[str, Any]] = list(item.get("workflow_events") or [])
    events.append(
        {
            "event_id": len(events) + 1,
            "timestamp": _now_iso(),
            "event_type": event_type,
            "state_name": state_name,
            "detail": detail,
        }
    )
    item["workflow_events"] = events


def _acquire_idempotency_lock(
    table, *, idempotency_key: str, session_id: str, profile_id: str
) -> Optional[str]:
    """Atomically claim an idempotency key. Returns existing session_id if duplicate."""
    try:
        table.put_item(
            Item={
                "PK": f"IDEMPOTENCY#{idempotency_key}",
                "SK": "LOCK",
                "entity_type": "IDEMPOTENCY_LOCK",
                "idempotency_key": idempotency_key,
                "session_id": session_id,
                "profile_id": profile_id,
                "created_at": _now_iso(),
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
        return None
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            existing = table.get_item(
                Key={"PK": f"IDEMPOTENCY#{idempotency_key}", "SK": "LOCK"}
            ).get("Item")
            return existing.get("session_id") if existing else "duplicate"
        raise


def _get_session_item_by_id(table, session_id: str) -> Dict[str, Any]:
    resp = table.get_item(Key={"PK": f"SESSION#{session_id}", "SK": "INDEX"})
    idx = resp.get("Item")
    if not idx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check-in session not found.",
        )
    sess_resp = table.get_item(
        Key={"PK": idx["session_pk"], "SK": idx["session_sk"]}
    )
    item = sess_resp.get("Item")
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Check-in session record missing.",
        )
    return item


def _save_session_item(table, item: Dict[str, Any]) -> None:
    table.put_item(Item=item)
    table.put_item(
        Item={
            "PK": f"SESSION#{item['session_id']}",
            "SK": "INDEX",
            "entity_type": "SESSION_INDEX",
            "session_pk": item["PK"],
            "session_sk": item["SK"],
            "profile_id": item["profile_id"],
            "owner_id": item["owner_id"],
        }
    )
    if item.get("provider_call_id"):
        table.put_item(
            Item={
                "PK": f"PROVIDER_CALL#{item['provider_call_id']}",
                "SK": "INDEX",
                "entity_type": "PROVIDER_CALL_INDEX",
                "session_id": item["session_id"],
            }
        )


def resolve_session_id_by_provider_call(table, provider_call_id: str) -> Optional[str]:
    resp = table.get_item(
        Key={"PK": f"PROVIDER_CALL#{provider_call_id}", "SK": "INDEX"}
    )
    item = resp.get("Item")
    return item.get("session_id") if item else None


def start_checkin_session(
    table,
    settings: Settings,
    *,
    profile_id: str,
    owner_id: str,
    trigger_type: SessionTriggerType,
    idempotency_key: str,
    target_phone_override: Optional[str] = None,
    bypass_schedule_enabled_check: bool = False,
    simulated: bool = False,
) -> Tuple[CheckinSessionResponse, bool]:
    """Validate safety preconditions, claim idempotency lock, and start workflow.

    Returns (session, is_duplicate).
    """
    # 1. Load profile & enforce consent + active status
    prof_resp = table.get_item(
        Key={"PK": f"PROFILE#{profile_id}", "SK": "METADATA"}
    )
    profile = prof_resp.get("Item")
    if not profile or profile.get("entity_type") != "PROFILE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Elderly profile not found.",
        )
    if profile["status"] != ProfileStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot start check-in for an inactive elderly profile.",
        )
    if profile["consent_status"] != ConsentStatus.GRANTED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit elderly consent is required before initiating check-in calls.",
        )

    # 2. Load check-in settings
    chk_resp = table.get_item(
        Key={"PK": f"PROFILE#{profile_id}", "SK": "CHECKIN#SETTINGS"}
    )
    chk_item = chk_resp.get("Item") or {}
    if not bypass_schedule_enabled_check and not chk_item.get("enabled", False):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Scheduled check-ins are disabled for this profile.",
        )

    max_retries = int(chk_item.get("max_retries", 2))
    retry_delay_seconds = int(chk_item.get("retry_delay_seconds", 300))
    language = chk_item.get("language", profile.get("preferred_language", "en"))

    # 3. Resolve target phone (primary active contact or override)
    target_phone = target_phone_override
    if not target_phone:
        contacts_raw, _ = query_paginated(
            table,
            limit=20,
            KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
            & Key("SK").begins_with("CONTACT#"),
        )
        active_contacts = [c for c in contacts_raw if c.get("is_active", True)]
        active_contacts.sort(key=lambda c: int(c.get("priority", 99)))
        primary = next(
            (
                c
                for c in active_contacts
                if c.get("designation") == ContactDesignation.PRIMARY.value
            ),
            active_contacts[0] if active_contacts else None,
        )
        if not primary and not simulated:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No active emergency contact or target phone configured for this profile.",
            )
        target_phone = primary["phone_number"] if primary else None

    # 4. Idempotency lock (prevents duplicate EventBridge events or double clicks)
    session_id = str(uuid.uuid4())
    existing_session_id = _acquire_idempotency_lock(
        table,
        idempotency_key=idempotency_key,
        session_id=session_id,
        profile_id=profile_id,
    )
    if existing_session_id:
        existing_item = _get_session_item_by_id(table, existing_session_id)
        return _item_to_session(existing_item), True

    # 5. Prevent duplicate concurrent active calls on the same profile
    recent_raw, _ = query_paginated(
        table,
        limit=5,
        KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
        & Key("SK").begins_with("SESSION#"),
        ScanIndexForward=False,
    )
    for recent in recent_raw:
        if simulated or expire_if_stale(table, recent):
            continue
        if recent.get("status") in _ACTIVE_SESSION_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active check-in session is already in progress for this profile.",
            )

    now = _now_iso()
    item: Dict[str, Any] = {
        "PK": f"PROFILE#{profile_id}",
        "SK": f"SESSION#{now}#{session_id}",
        "GSI1PK": f"OWNER#{owner_id}",
        "GSI1SK": f"SESSION#{now}#{session_id}",
        "entity_type": "CHECKIN_SESSION",
        "session_id": session_id,
        "profile_id": profile_id,
        "owner_id": owner_id,
        "profile_name": profile["name"],
        "trigger_type": trigger_type.value,
        "status": CheckinSessionStatus.PENDING.value,
        "outcome": None,
        "call_status": None,
        "provider_name": "browser_simulation" if simulated else settings.voice_provider,
        "provider_call_id": None,
        "target_phone": target_phone,
        "language": language,
        "attempt": 1,
        "max_retries": max_retries,
        "retry_delay_seconds": retry_delay_seconds,
        "idempotency_key": idempotency_key,
        "execution_arn": None,
        "task_token": None,
        "transcript_summary": None,
        "workflow_events": [],
        "created_at": now,
        "updated_at": now,
        "completed_at": None,
        "cancelled_at": None,
    }
    _append_local_event(
        item,
        "ExecutionStarted",
        "ValidateScheduleAndCreateSession",
        f"Created {trigger_type.value} check-in session (idempotency={idempotency_key})",
    )
    _save_session_item(table, item)

    # 6. Start Step Functions in AWS if configured, otherwise initiate call locally
    if simulated:
        pass
    elif settings.checkin_state_machine_arn:
        sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
        sfn_input = {
            "session_id": session_id,
            "profile_id": profile_id,
            "owner_id": owner_id,
            "profile_name": profile["name"],
            "target_phone": target_phone,
            "language": language,
            "attempt": 1,
            "max_retries": max_retries,
            "retry_delay_seconds": retry_delay_seconds,
        }
        exec_resp = sfn.start_execution(
            stateMachineArn=settings.checkin_state_machine_arn,
            name=session_id,
            input=json.dumps(sfn_input),
        )
        item["execution_arn"] = exec_resp["executionArn"]
        item["updated_at"] = _now_iso()
        _save_session_item(table, item)
    else:
        item = initiate_call_for_session(table, settings, session_id, attempt=1)

    saathi_service._record_activity(
        table,
        owner_id=owner_id,
        profile_id=profile_id,
        profile_name=profile["name"],
        action="checkin_started",
        description=f"Started {trigger_type.value.lower()} check-in for {profile['name']}",
    )
    publish_realtime_event(
        settings,
        owner_id=owner_id,
        event_type="CHECKIN_UPDATED",
        entity_id=session_id,
        detail={"profile_id": profile_id, "status": item["status"]},
    )
    return _item_to_session(item), False


def initiate_call_for_session(
    table,
    settings: Settings,
    session_id: str,
    *,
    attempt: int = 1,
    task_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Invoke VoiceProvider.initiate_call and keep session awaiting callback."""
    item = _get_session_item_by_id(table, session_id)
    if item["status"] == CheckinSessionStatus.CANCELLED.value:
        return item

    provider = get_voice_provider(
        settings.voice_provider,
        subdomain=settings.exotel_subdomain,
        caller_id=settings.exotel_caller_id,
        account_sid=settings.exotel_account_sid,
        api_key=settings.exotel_api_key,
        api_token=settings.exotel_api_token,
        voice_bridge_ws_url=settings.voice_bridge_ws_url,
    )
    init_res = provider.initiate_call(
        session_id=session_id,
        phone_number=item["target_phone"],
        language=item["language"],
        elderly_name=item["profile_name"],
        metadata={"attempt": attempt},
    )

    now = _now_iso()
    item["attempt"] = attempt
    item["provider_name"] = init_res.provider_name
    item["provider_call_id"] = init_res.provider_call_id
    item["call_status"] = init_res.raw_status.value
    item["status"] = CheckinSessionStatus.AWAITING_CALLBACK.value
    if task_token:
        item["task_token"] = task_token
    item["updated_at"] = now
    _append_local_event(
        item,
        "TaskStateEntered",
        "InitiateCallAndWait",
        f"Attempt {attempt}: placed outbound call ({init_res.provider_call_id}); awaiting provider callback",
    )
    _save_session_item(table, item)
    return item


def _derive_outcome_from_callback(cb: VoiceCallCallbackPayload) -> CheckinOutcome:
    if cb.outcome:
        return cb.outcome
    if cb.call_status in (VoiceCallStatus.NO_ANSWER, VoiceCallStatus.BUSY):
        return CheckinOutcome.NO_RESPONSE
    if cb.call_status == VoiceCallStatus.FAILED:
        return CheckinOutcome.UNCERTAIN
    return CheckinOutcome.UNCERTAIN


def process_voice_callback(
    table,
    settings: Settings,
    payload: Dict[str, Any],
) -> CheckinSessionResponse:
    """Handle async VoiceProvider callback, advancing Step Functions or local state."""
    if "CallSid" in payload or "Status" in payload:
        provider = ExotelVoiceProvider(
            subdomain=settings.exotel_subdomain,
            caller_id=settings.exotel_caller_id,
            account_sid=settings.exotel_account_sid,
            api_key=settings.exotel_api_key,
            api_token=settings.exotel_api_token,
        )
    else:
        provider = get_voice_provider(
            settings.voice_provider,
            subdomain=settings.exotel_subdomain,
            caller_id=settings.exotel_caller_id,
            account_sid=settings.exotel_account_sid,
            api_key=settings.exotel_api_key,
            api_token=settings.exotel_api_token,
        )
    cb = provider.parse_callback(payload)
    session_id = cb.session_id
    if not session_id and cb.provider_call_id:
        resolved = resolve_session_id_by_provider_call(table, cb.provider_call_id)
        if resolved:
            session_id = resolved
            cb = cb.model_copy(update={"session_id": resolved})
    item = _get_session_item_by_id(table, session_id)

    if item["status"] in (
        CheckinSessionStatus.COMPLETED.value,
        CheckinSessionStatus.CANCELLED.value,
    ):
        return _item_to_session(item)

    # If Step Functions waitForTaskToken is active, resume the state machine
    if item.get("task_token") and settings.checkin_state_machine_arn:
        sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
        sfn_output = {
            "session_id": cb.session_id,
            "call_status": cb.call_status.value,
            "outcome": _derive_outcome_from_callback(cb).value,
            "transcript_summary": cb.transcript_summary,
            "attempt": int(item.get("attempt", 1)),
            "max_retries": int(item.get("max_retries", 2)),
            "retry_delay_seconds": int(item.get("retry_delay_seconds", 300)),
        }
        sfn.send_task_success(
            taskToken=item["task_token"],
            output=json.dumps(sfn_output),
        )
        item["task_token"] = None
        item["call_status"] = cb.call_status.value
        item["updated_at"] = _now_iso()
        _save_session_item(table, item)
        return _item_to_session(item)

    # Local workflow transition (mirrors Step Functions EvaluateResult & Retry logic)
    attempt = int(item.get("attempt", 1))
    max_retries = int(item.get("max_retries", 2))
    item["call_status"] = cb.call_status.value
    if cb.transcript_summary:
        item["transcript_summary"] = cb.transcript_summary

    if (
        cb.call_status in (VoiceCallStatus.NO_ANSWER, VoiceCallStatus.BUSY)
        and attempt <= max_retries
    ):
        next_attempt = attempt + 1
        item["status"] = CheckinSessionStatus.RETRY_SCHEDULED.value
        item["attempt"] = next_attempt
        item["updated_at"] = _now_iso()
        _append_local_event(
            item,
            "WaitStateEntered",
            "WaitBeforeRetry",
            f"Call {cb.call_status.value} on attempt {attempt}; scheduled retry {next_attempt}/{max_retries + 1}",
        )
        _save_session_item(table, item)
        return _item_to_session(item)

    outcome = _derive_outcome_from_callback(cb)
    return finalize_session_outcome(
        table,
        session_id=cb.session_id,
        outcome=outcome,
        call_status=cb.call_status,
        transcript_summary=cb.transcript_summary,
    )


def finalize_session_outcome(
    table,
    *,
    session_id: str,
    outcome: CheckinOutcome,
    call_status: Optional[VoiceCallStatus] = None,
    transcript_summary: Optional[str] = None,
) -> CheckinSessionResponse:
    """Record final check-in outcome in DynamoDB and log activity."""
    item = _get_session_item_by_id(table, session_id)
    if item["status"] == CheckinSessionStatus.CANCELLED.value:
        return _item_to_session(item)

    now = _now_iso()
    item["status"] = CheckinSessionStatus.COMPLETED.value
    item["outcome"] = outcome.value
    if call_status:
        item["call_status"] = call_status.value
    if transcript_summary:
        item["transcript_summary"] = transcript_summary
    item["task_token"] = None
    item["completed_at"] = now
    item["updated_at"] = now
    _append_local_event(
        item,
        "ExecutionSucceeded",
        "RecordFinalOutcome",
        f"Check-in completed with outcome {outcome.value}",
    )
    _save_session_item(table, item)

    saathi_service._record_activity(
        table,
        owner_id=item["owner_id"],
        profile_id=item["profile_id"],
        profile_name=item["profile_name"],
        action="checkin_completed",
        description=f"Check-in for {item['profile_name']} recorded outcome: {outcome.value}",
    )

    from app.core.config import get_settings
    from app.modules.saathi.schemas.incident import IncidentSeverity, IncidentTriggerType
    from app.modules.saathi.services import incident_service

    cfg = get_settings()
    emit_metric(
        cfg,
        metric_name="CheckinCompleted",
        session_id=session_id,
    )
    publish_realtime_event(
        cfg,
        owner_id=item["owner_id"],
        event_type="CHECKIN_UPDATED",
        entity_id=session_id,
        detail={"profile_id": item["profile_id"], "outcome": outcome.value},
    )
    triggers = {
        CheckinOutcome.EMERGENCY: (IncidentTriggerType.DETERMINISTIC_CHECKIN_EMERGENCY, "Emergency detected during check-in"),
        CheckinOutcome.NEEDS_ASSISTANCE: (IncidentTriggerType.CHECKIN_NEEDS_ASSISTANCE, "Elder asked for help during check-in"),
    }
    if cfg.escalate_on_no_response:
        triggers[CheckinOutcome.NO_RESPONSE] = (
            IncidentTriggerType.NO_RESPONSE_ESCALATION,
            "No response after configured check-in retry attempts",
        )
    if outcome in triggers:
        trigger, default_reason = triggers[outcome]
        reason = transcript_summary or default_reason
        try:
            incident_service.create_and_start_incident(
                table,
                cfg,
                profile_id=item["profile_id"],
                trigger_type=trigger,
                reason=reason,
                idempotency_key=f"session:{session_id}",
                severity=(
                    IncidentSeverity.CRITICAL
                    if outcome == CheckinOutcome.EMERGENCY
                    else IncidentSeverity.HIGH
                ),
                source_session_id=session_id,
            )
        except Exception as exc:
            logger.warning(
                "Auto-escalation skipped or failed for session %s: %s",
                session_id,
                exc,
            )

    return _item_to_session(item)


def cancel_checkin_session(
    table,
    settings: Settings,
    user: AuthenticatedUser,
    session_id: str,
) -> CheckinSessionResponse:
    """Cancel an in-progress check-in session and stop Step Functions if running."""
    item = _get_session_item_by_id(table, session_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this check-in session.",
        )
    if item["status"] in (
        CheckinSessionStatus.COMPLETED.value,
        CheckinSessionStatus.CANCELLED.value,
    ):
        return _item_to_session(item)

    if item.get("execution_arn") and settings.checkin_state_machine_arn:
        try:
            sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
            sfn.stop_execution(
                executionArn=item["execution_arn"],
                cause="Cancelled by caregiver",
            )
        except ClientError as exc:
            logger.warning(
                "Failed to stop Step Functions execution: %s",
                exc,
                extra={"session_id": session_id},
            )

    now = _now_iso()
    item["status"] = CheckinSessionStatus.CANCELLED.value
    item["cancelled_at"] = now
    item["updated_at"] = now
    item["task_token"] = None
    _append_local_event(
        item,
        "ExecutionAborted",
        "CancelCheckin",
        f"Check-in cancelled by {user.email}",
    )
    _save_session_item(table, item)

    saathi_service._record_activity(
        table,
        owner_id=item["owner_id"],
        profile_id=item["profile_id"],
        profile_name=item["profile_name"],
        action="checkin_cancelled",
        description=f"Cancelled check-in for {item['profile_name']}",
    )
    return _item_to_session(item)


def list_profile_sessions(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    *,
    limit: int = 20,
    cursor: Optional[str] = None,
) -> Tuple[List[CheckinSessionResponse], Optional[str]]:
    saathi_service._get_authorized_profile_item(table, profile_id, user)
    items, next_cursor = query_paginated(
        table,
        limit=limit,
        cursor=cursor,
        KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
        & Key("SK").begins_with("SESSION#"),
        ScanIndexForward=False,
    )
    return [_item_to_session(i) for i in items], next_cursor


def get_session_detail(
    table,
    settings: Settings,
    user: AuthenticatedUser,
    session_id: str,
) -> CheckinSessionDetailResponse:
    item = _get_session_item_by_id(table, session_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this check-in session.",
        )

    history: List[WorkflowHistoryEvent] = []
    if item.get("execution_arn") and settings.checkin_state_machine_arn:
        try:
            sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
            resp = sfn.get_execution_history(
                executionArn=item["execution_arn"],
                maxResults=50,
                reverseOrder=False,
            )
            for ev in resp.get("events", []):
                state_name = None
                detail = None
                if "stateEnteredEventDetails" in ev:
                    state_name = ev["stateEnteredEventDetails"].get("name")
                elif "stateExitedEventDetails" in ev:
                    state_name = ev["stateExitedEventDetails"].get("name")
                elif "executionFailedEventDetails" in ev:
                    detail = ev["executionFailedEventDetails"].get("cause")
                history.append(
                    WorkflowHistoryEvent(
                        event_id=ev["id"],
                        timestamp=ev["timestamp"],
                        event_type=ev["type"],
                        state_name=state_name,
                        detail=detail,
                    )
                )
        except ClientError as exc:
            logger.warning("Unable to fetch Step Functions history: %s", exc)

    if not history:
        for ev in item.get("workflow_events") or []:
            history.append(
                WorkflowHistoryEvent(
                    event_id=int(ev["event_id"]),
                    timestamp=ev["timestamp"],
                    event_type=ev["event_type"],
                    state_name=ev.get("state_name"),
                    detail=ev.get("detail"),
                )
            )

    return CheckinSessionDetailResponse(
        session=_item_to_session(item),
        history=history,
    )
