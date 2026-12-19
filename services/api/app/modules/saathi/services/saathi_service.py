"""DynamoDB-backed domain operations for profiles, contacts, check-ins, and dashboard."""

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from boto3.dynamodb.conditions import Attr, Key
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.security import AuthenticatedUser, UserRole
from app.db.dynamodb import decode_cursor, encode_cursor, query_paginated
from app.shared.providers.voice import CheckinOutcome
from app.modules.saathi.schemas.checkin import CheckinSettingsResponse, CheckinSettingsUpsert, DayOfWeek
from app.modules.saathi.schemas.checkin_session import CheckinSessionResponse
from app.modules.saathi.services.scheduler_service import sync_profile_schedules
from app.modules.saathi.schemas.contact import (
    ContactDesignation,
    EmergencyContactCreate,
    EmergencyContactResponse,
    EmergencyContactUpdate,
)
from app.modules.saathi.schemas.dashboard import (
    ActivityItem,
    DashboardAnalytics,
    DashboardMetrics,
    DashboardSummaryResponse,
    ProfileCardSummary,
    UpcomingCheckinItem,
)
from app.modules.saathi.schemas.profile import (
    ConsentStatus,
    ElderlyProfileCreate,
    ElderlyProfileResponse,
    ElderlyProfileUpdate,
    PreferredLanguage,
    ProfileStatus,
)

_WEEKDAY_MAP = {
    0: DayOfWeek.MON,
    1: DayOfWeek.TUE,
    2: DayOfWeek.WED,
    3: DayOfWeek.THU,
    4: DayOfWeek.FRI,
    5: DayOfWeek.SAT,
    6: DayOfWeek.SUN,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 for local dev auth."""
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), actual_salt.encode("utf-8"), 120_000
    ).hex()
    return f"{actual_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected)


def _record_activity(
    table,
    *,
    owner_id: str,
    action: str,
    description: str,
    profile_id: Optional[str] = None,
    profile_name: Optional[str] = None,
    is_demo: bool = False,
) -> None:
    activity_id = str(uuid.uuid4())
    now = _now_iso()
    table.put_item(
        Item={
            "PK": f"OWNER#{owner_id}",
            "SK": f"ACTIVITY#{now}#{activity_id}",
            "GSI1PK": f"OWNER#{owner_id}",
            "GSI1SK": f"ACTIVITY#{now}#{activity_id}",
            "entity_type": "ACTIVITY",
            "activity_id": activity_id,
            "owner_id": owner_id,
            "profile_id": profile_id,
            "profile_name": profile_name,
            "action": action,
            "description": description,
            "is_demo": is_demo,
            "created_at": now,
        }
    )


def _item_to_profile(item: Dict[str, Any]) -> ElderlyProfileResponse:
    return ElderlyProfileResponse(
        profile_id=item["profile_id"],
        owner_id=item["owner_id"],
        name=item["name"],
        preferred_language=PreferredLanguage(item["preferred_language"]),
        timezone=item["timezone"],
        location=item.get("location"),
        consent_status=ConsentStatus(item["consent_status"]),
        consent_updated_at=item.get("consent_updated_at"),
        status=ProfileStatus(item["status"]),
        is_demo=bool(item.get("is_demo", False)),
        created_at=item["created_at"],
        updated_at=item["updated_at"],
    )


def _item_to_contact(item: Dict[str, Any]) -> EmergencyContactResponse:
    return EmergencyContactResponse(
        contact_id=item["contact_id"],
        profile_id=item["profile_id"],
        owner_id=item["owner_id"],
        name=item["name"],
        phone_number=item["phone_number"],
        relationship=item["relationship"],
        priority=int(item["priority"]),
        designation=ContactDesignation(item["designation"]),
        consent_status=ConsentStatus(item["consent_status"]),
        is_active=bool(item.get("is_active", True)),
        is_demo=bool(item.get("is_demo", False)),
        created_at=item["created_at"],
        updated_at=item["updated_at"],
    )


def _get_authorized_profile_item(
    table, profile_id: str, user: AuthenticatedUser
) -> Dict[str, Any]:
    resp = table.get_item(Key={"PK": f"PROFILE#{profile_id}", "SK": "METADATA"})
    item = resp.get("Item")
    if not item or item.get("entity_type") != "PROFILE":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Elderly profile not found.",
        )
    if item["owner_id"] != user.sub and user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this elderly profile.",
        )
    return item


# ---------------------------------------------------------------------------
# Elderly Profiles
# ---------------------------------------------------------------------------


def create_profile(
    table,
    user: AuthenticatedUser,
    payload: ElderlyProfileCreate,
    *,
    is_demo: bool = False,
) -> ElderlyProfileResponse:
    profile_id = str(uuid.uuid4())
    now = _now_iso()
    item = {
        "PK": f"PROFILE#{profile_id}",
        "SK": "METADATA",
        "GSI1PK": f"OWNER#{user.sub}",
        "GSI1SK": f"PROFILE#{now}#{profile_id}",
        "entity_type": "PROFILE",
        "profile_id": profile_id,
        "owner_id": user.sub,
        "name": payload.name,
        "preferred_language": payload.preferred_language.value,
        "timezone": payload.timezone,
        "location": payload.location,
        "consent_status": payload.consent_status.value,
        "consent_updated_at": now,
        "status": ProfileStatus.ACTIVE.value,
        "is_demo": is_demo,
        "created_at": now,
        "updated_at": now,
    }
    table.put_item(Item=item)
    _record_activity(
        table,
        owner_id=user.sub,
        profile_id=profile_id,
        profile_name=payload.name,
        action="profile_created",
        description=f"Added elderly profile for {payload.name}",
        is_demo=is_demo,
    )
    return _item_to_profile(item)


def list_profiles(
    table,
    user: AuthenticatedUser,
    *,
    limit: int = 20,
    cursor: Optional[str] = None,
    include_all: bool = False,
) -> Tuple[List[ElderlyProfileResponse], Optional[str]]:
    if include_all:
        if user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only ADMIN users can list all family profiles.",
            )
        scan_kwargs: Dict[str, Any] = {
            "FilterExpression": Attr("entity_type").eq("PROFILE"),
            "Limit": limit,
        }
        exclusive_key = decode_cursor(cursor)
        if exclusive_key:
            scan_kwargs["ExclusiveStartKey"] = exclusive_key
        resp = table.scan(**scan_kwargs)
        items = resp.get("Items", [])
        next_cursor = encode_cursor(resp.get("LastEvaluatedKey"))
        return [_item_to_profile(i) for i in items], next_cursor

    items, next_cursor = query_paginated(
        table,
        limit=limit,
        cursor=cursor,
        IndexName="GSI1",
        KeyConditionExpression=Key("GSI1PK").eq(f"OWNER#{user.sub}")
        & Key("GSI1SK").begins_with("PROFILE#"),
        ScanIndexForward=False,
    )
    return [_item_to_profile(i) for i in items], next_cursor


def get_profile(
    table, user: AuthenticatedUser, profile_id: str
) -> ElderlyProfileResponse:
    item = _get_authorized_profile_item(table, profile_id, user)
    return _item_to_profile(item)


def update_profile(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    payload: ElderlyProfileUpdate,
) -> ElderlyProfileResponse:
    item = _get_authorized_profile_item(table, profile_id, user)
    now = _now_iso()

    updates: Dict[str, Any] = payload.model_dump(exclude_unset=True)
    if not updates:
        return _item_to_profile(item)

    if "preferred_language" in updates and updates["preferred_language"] is not None:
        updates["preferred_language"] = updates["preferred_language"].value
    if "consent_status" in updates and updates["consent_status"] is not None:
        updates["consent_status"] = updates["consent_status"].value
        updates["consent_updated_at"] = now
    if "status" in updates and updates["status"] is not None:
        updates["status"] = updates["status"].value

    item.update(updates)
    item["updated_at"] = now
    table.put_item(Item=item)

    action = "profile_deactivated" if updates.get("status") == "inactive" else "profile_updated"
    desc = (
        f"Deactivated profile for {item['name']}"
        if action == "profile_deactivated"
        else f"Updated profile details for {item['name']}"
    )
    _record_activity(
        table,
        owner_id=item["owner_id"],
        profile_id=profile_id,
        profile_name=item["name"],
        action=action,
        description=desc,
        is_demo=bool(item.get("is_demo", False)),
    )
    return _item_to_profile(item)


def deactivate_profile(
    table, user: AuthenticatedUser, profile_id: str
) -> ElderlyProfileResponse:
    return update_profile(
        table,
        user,
        profile_id,
        ElderlyProfileUpdate(status=ProfileStatus.INACTIVE),
    )


# ---------------------------------------------------------------------------
# Emergency Contacts
# ---------------------------------------------------------------------------


def list_contacts(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    *,
    limit: int = 20,
    cursor: Optional[str] = None,
) -> Tuple[List[EmergencyContactResponse], Optional[str]]:
    _get_authorized_profile_item(table, profile_id, user)
    items, next_cursor = query_paginated(
        table,
        limit=limit,
        cursor=cursor,
        KeyConditionExpression=Key("PK").eq(f"PROFILE#{profile_id}")
        & Key("SK").begins_with("CONTACT#"),
    )
    contacts = [_item_to_contact(i) for i in items]
    contacts.sort(key=lambda c: (c.priority, c.created_at))
    return contacts, next_cursor


def add_contact(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    payload: EmergencyContactCreate,
    *,
    is_demo: bool = False,
) -> EmergencyContactResponse:
    profile = _get_authorized_profile_item(table, profile_id, user)
    contact_id = str(uuid.uuid4())
    now = _now_iso()
    item = {
        "PK": f"PROFILE#{profile_id}",
        "SK": f"CONTACT#{contact_id}",
        "GSI1PK": f"OWNER#{profile['owner_id']}",
        "GSI1SK": f"CONTACT#{profile_id}#{contact_id}",
        "entity_type": "CONTACT",
        "contact_id": contact_id,
        "profile_id": profile_id,
        "owner_id": profile["owner_id"],
        "name": payload.name.strip(),
        "phone_number": payload.phone_number,
        "relationship": payload.relationship.strip(),
        "priority": payload.priority,
        "designation": payload.designation.value,
        "consent_status": payload.consent_status.value,
        "is_active": payload.is_active,
        "is_demo": is_demo,
        "created_at": now,
        "updated_at": now,
    }
    table.put_item(Item=item)
    _record_activity(
        table,
        owner_id=profile["owner_id"],
        profile_id=profile_id,
        profile_name=profile["name"],
        action="contact_added",
        description=f"Added {payload.designation.value} contact {payload.name} for {profile['name']}",
        is_demo=is_demo,
    )
    return _item_to_contact(item)


def update_contact(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    contact_id: str,
    payload: EmergencyContactUpdate,
) -> EmergencyContactResponse:
    profile = _get_authorized_profile_item(table, profile_id, user)
    resp = table.get_item(
        Key={"PK": f"PROFILE#{profile_id}", "SK": f"CONTACT#{contact_id}"}
    )
    item = resp.get("Item")
    if not item or item.get("entity_type") != "CONTACT":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Emergency contact not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return _item_to_contact(item)

    if "designation" in updates and updates["designation"] is not None:
        updates["designation"] = updates["designation"].value
    if "consent_status" in updates and updates["consent_status"] is not None:
        updates["consent_status"] = updates["consent_status"].value
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
    if "relationship" in updates and updates["relationship"] is not None:
        updates["relationship"] = updates["relationship"].strip()

    now = _now_iso()
    item.update(updates)
    item["updated_at"] = now
    table.put_item(Item=item)

    _record_activity(
        table,
        owner_id=profile["owner_id"],
        profile_id=profile_id,
        profile_name=profile["name"],
        action="contact_updated",
        description=f"Updated emergency contact {item['name']} for {profile['name']}",
        is_demo=bool(item.get("is_demo", False)),
    )
    return _item_to_contact(item)


def reorder_contacts(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    contact_ids: List[str],
) -> List[EmergencyContactResponse]:
    profile = _get_authorized_profile_item(table, profile_id, user)
    existing, _ = list_contacts(table, user, profile_id, limit=50)
    by_id = {c.contact_id: c for c in existing}

    missing = [cid for cid in contact_ids if cid not in by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown contact IDs: {', '.join(missing)}",
        )

    now = _now_iso()
    ordered_ids = list(dict.fromkeys(contact_ids))
    # Append any remaining contacts not explicitly listed
    for c in existing:
        if c.contact_id not in ordered_ids:
            ordered_ids.append(c.contact_id)

    updated: List[EmergencyContactResponse] = []
    for idx, cid in enumerate(ordered_ids, start=1):
        resp = table.get_item(Key={"PK": f"PROFILE#{profile_id}", "SK": f"CONTACT#{cid}"})
        item = resp["Item"]
        item["priority"] = idx
        item["designation"] = (
            ContactDesignation.PRIMARY.value
            if idx == 1
            else ContactDesignation.SECONDARY.value
        )
        item["updated_at"] = now
        table.put_item(Item=item)
        updated.append(_item_to_contact(item))

    _record_activity(
        table,
        owner_id=profile["owner_id"],
        profile_id=profile_id,
        profile_name=profile["name"],
        action="contacts_reordered",
        description=f"Reordered emergency contacts for {profile['name']}",
        is_demo=bool(profile.get("is_demo", False)),
    )
    return updated


# ---------------------------------------------------------------------------
# Check-in Settings
# ---------------------------------------------------------------------------


def get_checkin_settings(
    table, user: AuthenticatedUser, profile_id: str
) -> CheckinSettingsResponse:
    profile = _get_authorized_profile_item(table, profile_id, user)
    resp = table.get_item(
        Key={"PK": f"PROFILE#{profile_id}", "SK": "CHECKIN#SETTINGS"}
    )
    item = resp.get("Item")
    if not item:
        return CheckinSettingsResponse(
            profile_id=profile_id,
            owner_id=profile["owner_id"],
            preferred_times=["09:00", "20:00"],
            days_of_week=list(DayOfWeek),
            language=PreferredLanguage(profile["preferred_language"]),
            enabled=False,
            is_demo=bool(profile.get("is_demo", False)),
            updated_at=profile["updated_at"],
        )

    return CheckinSettingsResponse(
        profile_id=profile_id,
        owner_id=item["owner_id"],
        preferred_times=list(item.get("preferred_times", [])),
        days_of_week=[DayOfWeek(d) for d in item.get("days_of_week", [])],
        language=PreferredLanguage(item["language"]),
        enabled=bool(item.get("enabled", False)),
        max_retries=int(item.get("max_retries", 2)),
        retry_delay_seconds=int(item.get("retry_delay_seconds", 300)),
        schedule_sync_status=str(item.get("schedule_sync_status", "not_synced")),
        is_demo=bool(item.get("is_demo", False)),
        updated_at=item["updated_at"],
    )


def upsert_checkin_settings(
    table,
    user: AuthenticatedUser,
    profile_id: str,
    payload: CheckinSettingsUpsert,
    *,
    is_demo: bool = False,
) -> CheckinSettingsResponse:
    profile = _get_authorized_profile_item(table, profile_id, user)
    now = _now_iso()
    settings = get_settings()
    sync_status = sync_profile_schedules(
        settings,
        profile_id=profile_id,
        timezone=profile["timezone"],
        preferred_times=payload.preferred_times,
        days_of_week=payload.days_of_week,
        enabled=payload.enabled,
        profile_active=profile["status"] == ProfileStatus.ACTIVE.value,
        consent_granted=profile["consent_status"] == ConsentStatus.GRANTED.value,
    )
    item = {
        "PK": f"PROFILE#{profile_id}",
        "SK": "CHECKIN#SETTINGS",
        "GSI1PK": f"OWNER#{profile['owner_id']}",
        "GSI1SK": f"CHECKIN#{profile_id}",
        "entity_type": "CHECKIN_SETTINGS",
        "profile_id": profile_id,
        "owner_id": profile["owner_id"],
        "preferred_times": payload.preferred_times,
        "days_of_week": [d.value for d in payload.days_of_week],
        "language": payload.language.value,
        "enabled": payload.enabled,
        "max_retries": payload.max_retries,
        "retry_delay_seconds": payload.retry_delay_seconds,
        "schedule_sync_status": sync_status,
        "is_demo": is_demo,
        "updated_at": now,
    }
    table.put_item(Item=item)

    state_label = "Enabled" if payload.enabled else "Disabled"
    _record_activity(
        table,
        owner_id=profile["owner_id"],
        profile_id=profile_id,
        profile_name=profile["name"],
        action="checkin_updated",
        description=f"{state_label} scheduled check-ins ({payload.language.value.upper()}) for {profile['name']}",
        is_demo=is_demo,
    )
    return CheckinSettingsResponse(
        profile_id=profile_id,
        owner_id=profile["owner_id"],
        preferred_times=payload.preferred_times,
        days_of_week=payload.days_of_week,
        language=payload.language,
        enabled=payload.enabled,
        max_retries=payload.max_retries,
        retry_delay_seconds=payload.retry_delay_seconds,
        schedule_sync_status=sync_status,
        is_demo=is_demo,
        updated_at=now,
    )


# ---------------------------------------------------------------------------
# Dashboard Summary & Demo Seeding
# ---------------------------------------------------------------------------


def get_dashboard_summary(
    table, user: AuthenticatedUser, *, include_all: bool = False
) -> DashboardSummaryResponse:
    profiles, _ = list_profiles(table, user, limit=50, include_all=include_all)

    active_profiles = [p for p in profiles if p.status == ProfileStatus.ACTIVE]
    upcoming_checkins: List[UpcomingCheckinItem] = []
    profile_cards: List[ProfileCardSummary] = []

    for p in profiles:
        contacts, _ = list_contacts(table, user, p.profile_id, limit=20)
        active_contacts = [c for c in contacts if c.is_active]
        primary = next(
            (c for c in active_contacts if c.designation == ContactDesignation.PRIMARY),
            active_contacts[0] if active_contacts else None,
        )
        checkin = get_checkin_settings(table, user, p.profile_id)

        profile_cards.append(
            ProfileCardSummary(
                profile=p,
                primary_contact_name=primary.name if primary else None,
                primary_contact_phone=primary.phone_number if primary else None,
                contacts_count=len(active_contacts),
                checkin_enabled=checkin.enabled,
                checkin_language=checkin.language,
                preferred_times=checkin.preferred_times,
            )
        )

        if p.status == ProfileStatus.ACTIVE and checkin.enabled:
            tz = ZoneInfo(p.timezone)
            today_day = _WEEKDAY_MAP[datetime.now(tz).weekday()]
            if today_day in checkin.days_of_week:
                for t in checkin.preferred_times:
                    upcoming_checkins.append(
                        UpcomingCheckinItem(
                            profile_id=p.profile_id,
                            profile_name=p.name,
                            scheduled_time=t,
                            day_of_week=today_day.value,
                            language=checkin.language,
                            timezone=p.timezone,
                        )
                    )

    upcoming_checkins.sort(key=lambda item: item.scheduled_time)

    # Fetch persisted recent activity for the caller
    activity_items_raw, _ = query_paginated(
        table,
        limit=10,
        KeyConditionExpression=Key("PK").eq(f"OWNER#{user.sub}")
        & Key("SK").begins_with("ACTIVITY#"),
        ScanIndexForward=False,
    )
    recent_activity = [
        ActivityItem(
            activity_id=a["activity_id"],
            profile_id=a.get("profile_id"),
            profile_name=a.get("profile_name"),
            action=a["action"],
            description=a["description"],
            created_at=a["created_at"],
            is_demo=bool(a.get("is_demo", False)),
        )
        for a in activity_items_raw
    ]

    # Fetch recent check-in sessions and emergency incidents for the caller
    from app.modules.saathi.services.checkin_workflow_service import _item_to_session
    from app.modules.saathi.schemas.incident import IncidentState
    from app.modules.saathi.services.incident_service import _item_to_incident

    owners = {p.owner_id for p in profiles} if include_all and user.role == UserRole.ADMIN else {user.sub}

    def _recent(prefix: str) -> list:
        items = [
            item
            for owner in owners
            for item in query_paginated(
                table,
                limit=25,
                IndexName="GSI1",
                KeyConditionExpression=Key("GSI1PK").eq(f"OWNER#{owner}") & Key("GSI1SK").begins_with(prefix),
                ScanIndexForward=False,
            )[0]
        ]
        return sorted(items, key=lambda item: item["GSI1SK"], reverse=True)[:25]

    sessions_raw = _recent("SESSION#")
    recent_checkins: List[CheckinSessionResponse] = [
        _item_to_session(s) for s in sessions_raw
    ]

    incidents_raw = _recent("INCIDENT#")
    all_incidents = [_item_to_incident(inc) for inc in incidents_raw]
    active_incidents = [
        inc
        for inc in all_incidents
        if inc.state not in (IncidentState.RESOLVED, IncidentState.CANCELLED)
    ]

    # Enrich profile cards with last check-in, safety status, and next scheduled check-in
    for card in profile_cards:
        pid = card.profile.profile_id
        latest_sess = next((s for s in recent_checkins if s.profile_id == pid), None)
        active_inc = next((i for i in active_incidents if i.profile_id == pid), None)
        if latest_sess:
            card.last_checkin_at = latest_sess.created_at
            card.last_checkin_outcome = (
                latest_sess.outcome.value
                if latest_sess.outcome
                else latest_sess.status.value
            )
        if active_inc:
            card.current_safety_status = active_inc.state.value
        elif latest_sess and latest_sess.outcome:
            card.current_safety_status = latest_sess.outcome.value
        else:
            card.current_safety_status = "NO_DATA"

        next_item = next((u for u in upcoming_checkins if u.profile_id == pid), None)
        if next_item:
            card.next_scheduled_checkin = f"Today {next_item.scheduled_time} ({next_item.timezone})"
        elif card.checkin_enabled and card.preferred_times:
            card.next_scheduled_checkin = f"Scheduled {card.preferred_times[0]}"

    successful_checkins = sum(
        1 for s in recent_checkins if s.outcome == CheckinOutcome.SAFE
    )
    missed_checkins = sum(
        1 for s in recent_checkins if s.outcome == CheckinOutcome.NO_RESPONSE
    )
    completed_checkins = sum(1 for s in recent_checkins if s.outcome is not None)
    total_checkins = len(recent_checkins)
    completion_rate = (
        round((successful_checkins / total_checkins) * 100, 1)
        if total_checkins > 0
        else 0.0
    )

    pending_acks = sum(
        1
        for inc in active_incidents
        if inc.state
        in (
            IncidentState.CREATED,
            IncidentState.CONTACTING_PRIMARY,
            IncidentState.CONTACTING_SECONDARY,
        )
    )

    ack_durations = [
        (inc.acknowledged_at - inc.created_at).total_seconds()
        for inc in all_incidents
        if inc.acknowledged_at is not None
    ]
    avg_ack_seconds = (
        round(sum(ack_durations) / len(ack_durations), 1)
        if ack_durations
        else None
    )

    return DashboardSummaryResponse(
        metrics=DashboardMetrics(
            total_profiles=len(profiles),
            people_monitored=len(active_profiles),
            todays_checkins=len(upcoming_checkins),
            active_emergency_incidents=len(active_incidents),
            successful_checkins=successful_checkins,
            pending_acknowledgements=pending_acks,
        ),
        analytics=DashboardAnalytics(
            total_checkins=total_checkins,
            completed_checkins=completed_checkins,
            completion_rate_percent=completion_rate,
            missed_checkins=missed_checkins,
            average_acknowledgement_seconds=avg_ack_seconds,
            total_emergency_incidents=len(all_incidents),
        ),
        recent_activity=recent_activity,
        upcoming_checkins=upcoming_checkins,
        recent_checkins=recent_checkins,
        active_incidents=active_incidents,
        incident_history=all_incidents,
        profile_cards=profile_cards,
    )


def seed_demo_data(table, user: AuthenticatedUser) -> List[ElderlyProfileResponse]:
    """Create explicitly marked demo seed records for previewing the dashboard."""
    p1 = create_profile(
        table,
        user,
        ElderlyProfileCreate(
            name="Kamla Devi (Demo)",
            preferred_language=PreferredLanguage.HI,
            timezone="Asia/Kolkata",
            location="Indiranagar, Bengaluru",
            consent_status=ConsentStatus.GRANTED,
        ),
        is_demo=True,
    )
    add_contact(
        table,
        user,
        p1.profile_id,
        EmergencyContactCreate(
            name="Rohan Sharma",
            phone_number=get_settings().demo_family_phone or "+919876543210",
            relationship="Son",
            priority=1,
            designation=ContactDesignation.PRIMARY,
            consent_status=ConsentStatus.GRANTED,
            is_active=True,
        ),
        is_demo=True,
    )
    add_contact(
        table,
        user,
        p1.profile_id,
        EmergencyContactCreate(
            name="Meera Nair",
            phone_number="+919811223344",
            relationship="Neighbor",
            priority=2,
            designation=ContactDesignation.SECONDARY,
            consent_status=ConsentStatus.GRANTED,
            is_active=True,
        ),
        is_demo=True,
    )
    upsert_checkin_settings(
        table,
        user,
        p1.profile_id,
        CheckinSettingsUpsert(
            preferred_times=["08:30", "20:00"],
            days_of_week=list(DayOfWeek),
            language=PreferredLanguage.HI,
            enabled=True,
        ),
        is_demo=True,
    )

    p2 = create_profile(
        table,
        user,
        ElderlyProfileCreate(
            name="Suresh Iyer (Demo)",
            preferred_language=PreferredLanguage.EN,
            timezone="Asia/Kolkata",
            location="Adyar, Chennai",
            consent_status=ConsentStatus.GRANTED,
        ),
        is_demo=True,
    )
    add_contact(
        table,
        user,
        p2.profile_id,
        EmergencyContactCreate(
            name="Ananya Iyer",
            phone_number="+919840012345",
            relationship="Daughter",
            priority=1,
            designation=ContactDesignation.PRIMARY,
            consent_status=ConsentStatus.GRANTED,
            is_active=True,
        ),
        is_demo=True,
    )
    upsert_checkin_settings(
        table,
        user,
        p2.profile_id,
        CheckinSettingsUpsert(
            preferred_times=["09:00"],
            days_of_week=[
                DayOfWeek.MON,
                DayOfWeek.WED,
                DayOfWeek.FRI,
                DayOfWeek.SUN,
            ],
            language=PreferredLanguage.EN,
            enabled=True,
        ),
        is_demo=True,
    )

    return [p1, p2]
