"""Emergency incident lifecycle, idempotent SOS, contact escalation, and audit timeline."""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import boto3
from boto3.dynamodb.conditions import Attr, Key
from botocore.exceptions import ClientError
from fastapi import HTTPException, status

from app.core.config import Settings, resolve_public_api_base_url
from app.core.security import AuthenticatedUser, UserRole
from app.db.dynamodb import query_paginated
from app.shared.providers.messaging import get_messaging_provider
from app.shared.providers.voice import MockVoiceProvider, TwilioVoiceProvider, get_voice_provider
from app.modules.saathi.schemas.incident import (
    ContactAttemptRecord,
    IncidentResponse,
    IncidentSeverity,
    IncidentState,
    IncidentTimelineEvent,
    IncidentTriggerType,
)
from app.modules.saathi.schemas.profile import ConsentStatus
from app.modules.saathi.services import saathi_service
from app.modules.saathi.services.metrics_service import emit_metric
from app.shared.realtime.realtime_service import publish_realtime_event

logger = logging.getLogger("saathi.incident")

MAX_CALLS_PER_INCIDENT = 3
MAX_CALLS_PER_HOUR = 10

_ACTIVE_INCIDENT_STATES = {
    IncidentState.CREATED.value,
    IncidentState.CONTACTING_PRIMARY.value,
    IncidentState.CONTACTING_SECONDARY.value,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _item_to_incident(item: Dict[str, Any]) -> IncidentResponse:
    return IncidentResponse(
        incident_id=item["incident_id"],
        profile_id=item["profile_id"],
        owner_id=item["owner_id"],
        profile_name=item["profile_name"],
        trigger_type=IncidentTriggerType(item["trigger_type"]),
        severity=IncidentSeverity(item["severity"]),
        reason=item["reason"],
        state=IncidentState(item["state"]),
        source_session_id=item.get("source_session_id"),
        current_contact_index=int(item.get("current_contact_index", 0)),
        total_approved_contacts=int(item.get("total_approved_contacts", 0)),
        escalation_timeout_seconds=int(item.get("escalation_timeout_seconds", 120)),
        contact_attempts=[
            ContactAttemptRecord(**a) for a in (item.get("contact_attempts") or [])
        ],
        timeline=[
            IncidentTimelineEvent(**t) for t in (item.get("timeline") or [])
        ],
        acknowledged_by=item.get("acknowledged_by"),
        acknowledged_at=item.get("acknowledged_at"),
        acknowledgement_note=item.get("acknowledgement_note"),
        resolved_by=item.get("resolved_by"),
        resolved_at=item.get("resolved_at"),
        resolution_note=item.get("resolution_note"),
        cancelled_at=item.get("cancelled_at"),
        execution_arn=item.get("execution_arn"),
        is_demo=bool(item.get("is_demo", False)),
        created_at=item["created_at"],
        updated_at=item["updated_at"],
    )


def _append_timeline(
    item: Dict[str, Any], *, state: IncidentState, action: str, detail: str
) -> None:
    timeline: List[Dict[str, Any]] = list(item.get("timeline") or [])
    timeline.append(
        {
            "event_id": len(timeline) + 1,
            "timestamp": _now_iso(),
            "state": state.value,
            "action": action,
            "detail": detail,
        }
    )
    item["timeline"] = timeline


def _save_incident(table, item: Dict[str, Any]) -> None:
    table.put_item(Item=item)
    table.put_item(
        Item={
            "PK": f"INCIDENT#{item['incident_id']}",
            "SK": "INDEX",
            "entity_type": "INCIDENT_INDEX",
            "incident_pk": item["PK"],
            "incident_sk": item["SK"],
            "profile_id": item["profile_id"],
            "owner_id": item["owner_id"],
        }
    )


def _get_incident_item(table, incident_id: str) -> Dict[str, Any]:
    idx = table.get_item(Key={"PK": f"INCIDENT#{incident_id}", "SK": "INDEX"}).get(
        "Item"
    )
    if not idx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency incident not found.",
        )
    item = table.get_item(
        Key={"PK": idx["incident_pk"], "SK": idx["incident_sk"]}
    ).get("Item")
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency incident record missing.",
        )
    return item


def _claim_idempotency(table, key: str, incident_id: str) -> Optional[str]:
    try:
        table.put_item(
            Item={
                "PK": f"INCIDENT_IDEM#{key}",
                "SK": "LOCK",
                "entity_type": "INCIDENT_IDEMPOTENCY",
                "incident_id": incident_id,
                "created_at": _now_iso(),
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
        return None
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            existing = table.get_item(
                Key={"PK": f"INCIDENT_IDEM#{key}", "SK": "LOCK"}
            ).get("Item")
            return existing.get("incident_id") if existing else None
        raise


def _claim_notification_dedup(table, incident_id: str, contact_id: str) -> bool:
    """Return True if this contact has not yet been notified for this incident."""
    try:
        table.put_item(
            Item={
                "PK": f"NOTIF_DEDUP#{incident_id}#{contact_id}",
                "SK": "LOCK",
                "entity_type": "NOTIFICATION_DEDUP",
                "created_at": _now_iso(),
            },
            ConditionExpression="attribute_not_exists(PK)",
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def _send_to_dlq(settings: Settings, payload: Dict[str, Any]) -> None:
    if not settings.emergency_dlq_url:
        return
    try:
        sqs = boto3.client("sqs", region_name=settings.aws_region)
        sqs.send_message(
            QueueUrl=settings.emergency_dlq_url,
            MessageBody=json.dumps(payload, default=str),
        )
    except Exception as exc:
        logger.error("Failed to publish to emergency DLQ: %s", exc)


def _load_approved_contacts(table, profile_id: str) -> List[Dict[str, Any]]:
    contacts_raw, _ = query_paginated(
        table,
        limit=20,
        KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
        & Key("SK").begins_with("CONTACT#"),
    )
    approved = [
        c
        for c in contacts_raw
        if c.get("is_active", True)
        and c.get("consent_status") == ConsentStatus.GRANTED.value
    ]
    approved.sort(key=lambda c: int(c.get("priority", 99)))
    return approved


def create_and_start_incident(
    table,
    settings: Settings,
    *,
    profile_id: str,
    trigger_type: IncidentTriggerType,
    reason: str,
    idempotency_key: str,
    severity: IncidentSeverity = IncidentSeverity.CRITICAL,
    source_session_id: Optional[str] = None,
    escalation_timeout_seconds: Optional[int] = None,
) -> Tuple[IncidentResponse, bool]:
    """Create an idempotent emergency incident and contact Priority 1."""
    prof = table.get_item(Key={"PK": f"PROFILE#{profile_id}", "SK": "METADATA"}).get(
        "Item"
    )
    if not prof or prof.get("entity_type") != "PROFILE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Elderly profile not found.",
        )
    if prof.get("consent_status") != ConsentStatus.GRANTED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Explicit elderly consent is required before initiating emergency outreach.",
        )

    # Return existing active incident if one is already open for this profile
    recent_raw, _ = query_paginated(
        table,
        limit=5,
        KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
        & Key("SK").begins_with("INCIDENT#"),
        ScanIndexForward=False,
    )
    for existing in recent_raw:
        if existing.get("state") in _ACTIVE_INCIDENT_STATES:
            return _item_to_incident(existing), True

    incident_id = str(uuid.uuid4())
    existing_idem_id = _claim_idempotency(table, idempotency_key, incident_id)
    if existing_idem_id:
        existing_item = _get_incident_item(table, existing_idem_id)
        return _item_to_incident(existing_item), True

    approved_contacts = _load_approved_contacts(table, profile_id)
    timeout_sec = escalation_timeout_seconds or settings.escalation_timeout_seconds
    now = _now_iso()
    is_demo = bool(prof.get("is_demo", False))

    item: Dict[str, Any] = {
        "PK": f"PROFILE#{profile_id}",
        "SK": f"INCIDENT#{now}#{incident_id}",
        "GSI1PK": f"OWNER#{prof['owner_id']}",
        "GSI1SK": f"INCIDENT#{now}#{incident_id}",
        "entity_type": "EMERGENCY_INCIDENT",
        "incident_id": incident_id,
        "profile_id": profile_id,
        "owner_id": prof["owner_id"],
        "profile_name": prof["name"],
        "trigger_type": trigger_type.value,
        "severity": severity.value,
        "reason": reason,
        "state": IncidentState.CREATED.value,
        "source_session_id": source_session_id,
        "current_contact_index": 0,
        "total_approved_contacts": len(approved_contacts),
        "approved_contacts_snapshot": [
            {
                "contact_id": c["contact_id"],
                "name": c["name"],
                "phone_number": c["phone_number"],
                "priority": int(c["priority"]),
                "designation": c["designation"],
            }
            for c in approved_contacts
        ],
        "escalation_timeout_seconds": timeout_sec,
        "contact_attempts": [],
        "timeline": [],
        "acknowledged_by": None,
        "acknowledged_at": None,
        "acknowledgement_note": None,
        "resolved_by": None,
        "resolved_at": None,
        "resolution_note": None,
        "cancelled_at": None,
        "execution_arn": None,
        "task_token": None,
        "is_demo": is_demo,
        "created_at": now,
        "updated_at": now,
    }
    _append_timeline(
        item,
        state=IncidentState.CREATED,
        action="INCIDENT_CREATED",
        detail=f"Incident created ({trigger_type.value}): {reason}",
    )

    if not approved_contacts:
        item["state"] = IncidentState.FAILED_REQUIRING_MANUAL_REVIEW.value
        _append_timeline(
            item,
            state=IncidentState.FAILED_REQUIRING_MANUAL_REVIEW,
            action="NO_APPROVED_CONTACTS",
            detail="No active, consented emergency contacts found; manual review required.",
        )
        _save_incident(table, item)
        _send_to_dlq(
            settings,
            {"incident_id": incident_id, "reason": "no_approved_contacts"},
        )
        publish_realtime_event(
            settings,
            owner_id=prof["owner_id"],
            event_type="INCIDENT_UPDATED",
            entity_id=incident_id,
            detail={"state": item["state"], "profile_id": profile_id},
        )
        return _item_to_incident(item), False

    _save_incident(table, item)

    if settings.emergency_state_machine_arn:
        sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
        exec_resp = sfn.start_execution(
            stateMachineArn=settings.emergency_state_machine_arn,
            name=incident_id,
            input=json.dumps(
                {
                    "incident_id": incident_id,
                    "profile_id": profile_id,
                    "contact_index": 0,
                    "total_contacts": len(approved_contacts),
                    "escalation_timeout_seconds": timeout_sec,
                }
            ),
        )
        item["execution_arn"] = exec_resp["executionArn"]
        item["updated_at"] = _now_iso()
        _save_incident(table, item)
    else:
        item = contact_emergency_recipient(
            table, settings, incident_id=incident_id, contact_index=0
        )

    saathi_service._record_activity(
        table,
        owner_id=prof["owner_id"],
        profile_id=profile_id,
        profile_name=prof["name"],
        action="emergency_incident_created",
        description=f"Emergency incident triggered for {prof['name']}: {reason}",
        is_demo=is_demo,
    )
    logger.info(
        "Emergency incident created",
        extra={"incident_id": incident_id, "profile_id": profile_id, "owner_id": prof["owner_id"]},
    )
    emit_metric(settings, metric_name="IncidentCreated", incident_id=incident_id)
    if settings.emergency_state_machine_arn:
        publish_realtime_event(
            settings,
            owner_id=prof["owner_id"],
            event_type="INCIDENT_UPDATED",
            entity_id=incident_id,
            detail={"state": item["state"], "profile_id": profile_id},
        )
    return _item_to_incident(item), False


def contact_emergency_recipient(
    table,
    settings: Settings,
    *,
    incident_id: str,
    contact_index: int,
    task_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Contact the approved emergency contact at contact_index via Voice + Messaging."""
    item = _get_incident_item(table, incident_id)
    if item["state"] in (
        IncidentState.ACKNOWLEDGED.value,
        IncidentState.RESOLVED.value,
        IncidentState.CANCELLED.value,
    ):
        return item

    contacts = item.get("approved_contacts_snapshot") or []
    if contact_index >= len(contacts):
        item["state"] = IncidentState.FAILED_REQUIRING_MANUAL_REVIEW.value
        item["task_token"] = None
        item["updated_at"] = _now_iso()
        _append_timeline(
            item,
            state=IncidentState.FAILED_REQUIRING_MANUAL_REVIEW,
            action="ESCALATION_EXHAUSTED",
            detail="All approved emergency contacts exhausted without acknowledgement.",
        )
        _save_incident(table, item)
        _send_to_dlq(
            settings,
            {"incident_id": incident_id, "reason": "escalation_exhausted"},
        )
        return item

    contact = contacts[contact_index]
    new_state = (
        IncidentState.CONTACTING_PRIMARY
        if contact_index == 0
        else IncidentState.CONTACTING_SECONDARY
    )
    item["state"] = new_state.value
    item["current_contact_index"] = contact_index
    if task_token:
        item["task_token"] = task_token

    is_demo = bool(item.get("is_demo", False))
    twilio = TwilioVoiceProvider(
        settings.twilio_account_sid,
        settings.twilio_auth_token,
        settings.twilio_from_number,
        resolve_public_api_base_url(settings),
    )
    live_call = (
        settings.voice_provider == "twilio"
        and twilio.is_configured
        and (not is_demo or contact["phone_number"] == settings.demo_family_phone)
        and _phone_call_allowed(table, item)
    )
    # Safety: never use real external providers in demo mode
    voice_provider = (
        twilio
        if live_call
        else MockVoiceProvider()
        if is_demo or settings.voice_provider == "twilio"
        else get_voice_provider(
            settings.voice_provider,
            subdomain=settings.exotel_subdomain,
            caller_id=settings.exotel_caller_id,
            account_sid=settings.exotel_account_sid,
            api_key=settings.exotel_api_key,
            api_token=settings.exotel_api_token,
            voice_bridge_ws_url=settings.voice_bridge_ws_url,
        )
    )
    messaging_provider = get_messaging_provider(
        settings.messaging_provider,
        is_demo=is_demo,
        phone_number_id=settings.whatsapp_phone_number_id,
        access_token=settings.whatsapp_access_token,
    )

    voice_call_id: Optional[str] = None
    call_status = "FAILED"
    msg_id: Optional[str] = None
    msg_channel = messaging_provider.name
    msg_delivered = False
    errors: List[str] = []

    try:
        v_res = voice_provider.initiate_call(
            session_id=incident_id,
            phone_number=contact["phone_number"],
            language="en",
            elderly_name=item["profile_name"],
            metadata={
                "incident_id": incident_id,
                "priority": contact["priority"],
                "contact_id": contact["contact_id"],
                "trigger_type": item["trigger_type"],
            },
        )
        voice_call_id = v_res.provider_call_id
        call_status = v_res.raw_status.value
    except Exception as exc:
        errors.append(f"voice_error: {exc}")

    # Duplicate notification prevention per incident + contact
    if _claim_notification_dedup(table, incident_id, contact["contact_id"]):
        try:
            m_res = messaging_provider.send_emergency_alert(
                incident_id=incident_id,
                recipient_phone=contact["phone_number"],
                recipient_name=contact["name"],
                elderly_name=item["profile_name"],
                reason=item["reason"],
            )
            msg_id = m_res.message_id
            msg_channel = m_res.channel.value
            msg_delivered = m_res.delivered
        except Exception as exc:
            errors.append(f"messaging_error: {exc}")
    else:
        msg_channel = "deduplicated"

    attempt_num = len(item.get("contact_attempts") or []) + 1
    attempt_record = {
        "attempt_number": attempt_num,
        "contact_id": contact["contact_id"],
        "contact_name": contact["name"],
        "contact_phone": contact["phone_number"],
        "priority": contact["priority"],
        "designation": contact["designation"],
        "voice_provider": voice_provider.name,
        "voice_call_id": voice_call_id,
        "call_status": call_status,
        "messaging_channel": msg_channel,
        "messaging_message_id": msg_id,
        "messaging_delivered": msg_delivered,
        "error": "; ".join(errors) if errors else None,
        "attempted_at": _now_iso(),
    }
    attempts = list(item.get("contact_attempts") or [])
    attempts.append(attempt_record)
    item["contact_attempts"] = attempts
    item["updated_at"] = _now_iso()

    if not voice_call_id and not msg_delivered:
        item["state"] = IncidentState.FAILED_REQUIRING_MANUAL_REVIEW.value
        _append_timeline(
            item,
            state=IncidentState.FAILED_REQUIRING_MANUAL_REVIEW,
            action="PROVIDER_FAILURE",
            detail=f"Failed to contact {contact['name']} (priority {contact['priority']}): {attempt_record['error']}",
        )
        emit_metric(settings, metric_name="ProviderError", incident_id=incident_id)
        _send_to_dlq(
            settings,
            {
                "incident_id": incident_id,
                "contact_id": contact["contact_id"],
                "error": attempt_record["error"],
            },
        )
    else:
        _append_timeline(
            item,
            state=new_state,
            action="CONTACT_ATTEMPTED",
            detail=(
                f"Contacted priority {contact['priority']} ({contact['name']}, {contact['designation']}) "
                f"via {voice_provider.name} ({call_status}) & {msg_channel}"
            ),
        )

    if live_call and voice_call_id:
        _append_timeline(
            item,
            state=new_state,
            action="CALL_PLACED",
            detail=f"Phone call placed to {contact['name']} via Twilio.",
        )

    _save_incident(table, item)
    publish_realtime_event(
        settings,
        owner_id=item["owner_id"],
        event_type="INCIDENT_UPDATED",
        entity_id=incident_id,
        detail={"state": item["state"]},
    )
    return item


def _phone_call_allowed(table, item: Dict[str, Any]) -> bool:
    placed = sum(1 for a in item.get("contact_attempts") or [] if a.get("voice_provider") == "twilio")
    if placed >= MAX_CALLS_PER_INCIDENT:
        return False
    hour = datetime.now(timezone.utc).strftime("%Y%m%d%H")
    try:
        table.update_item(
            Key={"PK": "TWILIO_CALLS", "SK": hour},
            UpdateExpression="ADD calls :one SET #ttl = :ttl",
            ConditionExpression="attribute_not_exists(calls) OR calls < :max",
            ExpressionAttributeNames={"#ttl": "ttl"},
            ExpressionAttributeValues={":one": 1, ":max": MAX_CALLS_PER_HOUR, ":ttl": int(datetime.now(timezone.utc).timestamp()) + 7200},
        )
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            logger.warning("Twilio hourly call limit reached")
            return False
        raise


def record_phone_event(table, settings: Settings, incident_id: str, action: str, detail: str) -> Dict[str, Any]:
    item = _get_incident_item(table, incident_id)
    _append_timeline(item, state=IncidentState(item["state"]), action=action, detail=detail)
    item["updated_at"] = _now_iso()
    _save_incident(table, item)
    publish_realtime_event(
        settings, owner_id=item["owner_id"], event_type="INCIDENT_UPDATED", entity_id=incident_id, detail={"state": item["state"]}
    )
    return item


def escalate_next_contact(
    table,
    settings: Settings,
    user: AuthenticatedUser,
    incident_id: str,
) -> IncidentResponse:
    """Advance escalation to the next approved contact (e.g., on ack timeout)."""
    item = _get_incident_item(table, incident_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this incident.",
        )
    return _item_to_incident(advance_to_next_contact(table, settings, item))


def advance_to_next_contact(table, settings: Settings, item: Dict[str, Any]) -> Dict[str, Any]:
    incident_id = item["incident_id"]
    if item["state"] in (
        IncidentState.ACKNOWLEDGED.value,
        IncidentState.RESOLVED.value,
        IncidentState.CANCELLED.value,
    ):
        return item

    next_index = int(item.get("current_contact_index", 0)) + 1
    _append_timeline(
        item,
        state=IncidentState(item["state"]),
        action="ACK_TIMEOUT",
        detail="No acknowledgement received within timeout; escalating to next priority contact.",
    )
    _save_incident(table, item)
    return contact_emergency_recipient(
        table, settings, incident_id=incident_id, contact_index=next_index
    )


def tick_escalations(table, settings: Settings) -> None:
    if settings.emergency_state_machine_arn:
        return
    waiting = Attr("entity_type").eq("EMERGENCY_INCIDENT") & Attr("state").is_in(
        [IncidentState.CONTACTING_PRIMARY.value, IncidentState.CONTACTING_SECONDARY.value]
    )
    kwargs: Dict[str, Any] = {"FilterExpression": waiting}
    now = datetime.now(timezone.utc)
    while True:
        resp = table.scan(**kwargs)
        for item in resp["Items"]:
            attempts = item.get("contact_attempts") or []
            last = datetime.fromisoformat(attempts[-1]["attempted_at"]) if attempts else now
            if (now - last).total_seconds() >= int(item.get("escalation_timeout_seconds", settings.escalation_timeout_seconds)):
                advance_to_next_contact(table, settings, item)
        if "LastEvaluatedKey" not in resp:
            return
        kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]


def acknowledge_incident(
    table,
    settings: Settings,
    user: AuthenticatedUser,
    incident_id: str,
    note: Optional[str] = None,
) -> IncidentResponse:
    """Acknowledge an active incident and halt all further escalation."""
    item = _get_incident_item(table, incident_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this incident.",
        )
    if item["state"] in (IncidentState.RESOLVED.value, IncidentState.CANCELLED.value):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot acknowledge incident in {item['state']} state.",
        )

    if item.get("task_token") and settings.emergency_state_machine_arn:
        try:
            sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
            sfn.send_task_success(
                taskToken=item["task_token"],
                output=json.dumps({"acknowledged": True, "acknowledged_by": user.email}),
            )
        except ClientError as exc:
            logger.warning("send_task_success failed during acknowledge: %s", exc)
    elif item.get("execution_arn") and settings.emergency_state_machine_arn:
        try:
            sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
            sfn.stop_execution(
                executionArn=item["execution_arn"],
                cause=f"Acknowledged by {user.email}",
            )
        except ClientError as exc:
            logger.warning("stop_execution failed during acknowledge: %s", exc)

    now = _now_iso()
    item["state"] = IncidentState.ACKNOWLEDGED.value
    item["acknowledged_by"] = user.email
    item["acknowledged_at"] = now
    item["acknowledgement_note"] = note
    item["task_token"] = None
    item["updated_at"] = now
    _append_timeline(
        item,
        state=IncidentState.ACKNOWLEDGED,
        action="INCIDENT_ACKNOWLEDGED",
        detail=f"Acknowledged by {user.email}" + (f" ({note})" if note else ""),
    )

    # Conditional DynamoDB update ensuring we don't overwrite a RESOLVED/CANCELLED state
    try:
        table.put_item(
            Item=item,
            ConditionExpression="attribute_not_exists(PK) OR (#st <> :res AND #st <> :can)",
            ExpressionAttributeNames={"#st": "state"},
            ExpressionAttributeValues={
                ":res": IncidentState.RESOLVED.value,
                ":can": IncidentState.CANCELLED.value,
            },
        )
        _save_incident(table, item)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Incident state changed concurrently.",
            ) from exc
        raise

    saathi_service._record_activity(
        table,
        owner_id=item["owner_id"],
        profile_id=item["profile_id"],
        profile_name=item["profile_name"],
        action="emergency_acknowledged",
        description=f"Emergency alert for {item['profile_name']} acknowledged by {user.email}",
        is_demo=bool(item.get("is_demo", False)),
    )
    logger.info(
        "Emergency incident acknowledged",
        extra={"incident_id": incident_id, "owner_id": item["owner_id"]},
    )
    emit_metric(settings, metric_name="IncidentAcknowledged", incident_id=incident_id)
    publish_realtime_event(
        settings,
        owner_id=item["owner_id"],
        event_type="INCIDENT_UPDATED",
        entity_id=incident_id,
        detail={"state": IncidentState.ACKNOWLEDGED.value},
    )
    return _item_to_incident(item)


def resolve_incident(
    table,
    user: AuthenticatedUser,
    incident_id: str,
    resolution_note: str,
) -> IncidentResponse:
    """Resolve an incident; safety rule forbids resolving unacknowledged incidents."""
    item = _get_incident_item(table, incident_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this incident.",
        )
    if item["state"] != IncidentState.ACKNOWLEDGED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An unacknowledged emergency incident cannot be marked resolved. Acknowledge it first.",
        )

    now = _now_iso()
    item["state"] = IncidentState.RESOLVED.value
    item["resolved_by"] = user.email
    item["resolved_at"] = now
    item["resolution_note"] = resolution_note
    item["updated_at"] = now
    _append_timeline(
        item,
        state=IncidentState.RESOLVED,
        action="INCIDENT_RESOLVED",
        detail=f"Resolved by {user.email}: {resolution_note}",
    )

    try:
        table.put_item(
            Item=item,
            ConditionExpression="#st = :ack",
            ExpressionAttributeNames={"#st": "state"},
            ExpressionAttributeValues={":ack": IncidentState.ACKNOWLEDGED.value},
        )
        _save_incident(table, item)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Incident must be ACKNOWLEDGED before resolving.",
            ) from exc
        raise

    from app.core.config import get_settings

    publish_realtime_event(
        get_settings(),
        owner_id=item["owner_id"],
        event_type="INCIDENT_UPDATED",
        entity_id=incident_id,
        detail={"state": IncidentState.RESOLVED.value},
    )
    return _item_to_incident(item)


def cancel_incident(
    table,
    settings: Settings,
    user: AuthenticatedUser,
    incident_id: str,
) -> IncidentResponse:
    """Cancel an active emergency incident and stop Step Functions."""
    item = _get_incident_item(table, incident_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this incident.",
        )
    if item["state"] in (IncidentState.RESOLVED.value, IncidentState.CANCELLED.value):
        return _item_to_incident(item)

    if item.get("execution_arn") and settings.emergency_state_machine_arn:
        try:
            sfn = boto3.client("stepfunctions", region_name=settings.aws_region)
            sfn.stop_execution(
                executionArn=item["execution_arn"],
                cause=f"Cancelled by {user.email}",
            )
        except ClientError as exc:
            logger.warning("stop_execution failed during cancel: %s", exc)

    now = _now_iso()
    item["state"] = IncidentState.CANCELLED.value
    item["cancelled_at"] = now
    item["task_token"] = None
    item["updated_at"] = now
    _append_timeline(
        item,
        state=IncidentState.CANCELLED,
        action="INCIDENT_CANCELLED",
        detail=f"Cancelled by {user.email}",
    )
    _save_incident(table, item)
    publish_realtime_event(
        settings,
        owner_id=item["owner_id"],
        event_type="INCIDENT_UPDATED",
        entity_id=incident_id,
        detail={"state": IncidentState.CANCELLED.value},
    )
    return _item_to_incident(item)


def list_incidents_for_user(
    table,
    user: AuthenticatedUser,
    *,
    limit: int = 20,
    cursor: Optional[str] = None,
) -> Tuple[List[IncidentResponse], Optional[str]]:
    items, next_cursor = query_paginated(
        table,
        limit=limit,
        cursor=cursor,
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq(f"OWNER#{user.sub}")
        & Key("GSI1SK").begins_with("INCIDENT#"),
        ScanIndexForward=False,
    )
    return [_item_to_incident(i) for i in items], next_cursor


def get_incident(
    table, user: AuthenticatedUser, incident_id: str
) -> IncidentResponse:
    item = _get_incident_item(table, incident_id)
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this incident.",
        )
    return _item_to_incident(item)
