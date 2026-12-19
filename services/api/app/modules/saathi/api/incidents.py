"""Phase 4 REST endpoints for emergency incidents, SOS, escalation, and acknowledgement."""

import uuid
from typing import Optional

from fastapi import APIRouter, Body, Depends, Header, Query, status

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedUser, UserRole, require_roles
from app.db.dynamodb import get_table
from app.modules.saathi.schemas.incident import (
    IncidentAcknowledgeRequest,
    IncidentResolveRequest,
    IncidentResponse,
    IncidentSeverity,
    IncidentTriggerType,
    PaginatedIncidentsResponse,
    SosTriggerRequest,
)
from app.modules.saathi.services import incident_service, saathi_service

router = APIRouter(tags=["Emergency Incidents"])

_require_family_or_admin = require_roles(UserRole.FAMILY, UserRole.ADMIN)


@router.post(
    "/profiles/{profile_id}/incidents/sos",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def trigger_manual_sos(
    profile_id: str,
    payload: Optional[SosTriggerRequest] = Body(default=None),
    x_idempotency_key: Optional[str] = Header(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Trigger an explicit, idempotent SOS emergency incident for an elderly profile."""
    table = get_table(settings)
    saathi_service._get_authorized_profile_item(table, profile_id, current_user)
    req = payload or SosTriggerRequest()
    idem_key = (
        req.idempotency_key
        or x_idempotency_key
        or f"sos:{profile_id}:{uuid.uuid4()}"
    )
    incident, _ = incident_service.create_and_start_incident(
        table,
        settings,
        profile_id=profile_id,
        trigger_type=IncidentTriggerType.EXPLICIT_SOS,
        reason=req.reason,
        idempotency_key=idem_key,
        severity=IncidentSeverity.CRITICAL,
        escalation_timeout_seconds=req.escalation_timeout_seconds,
    )
    return incident


@router.get("/incidents", response_model=PaginatedIncidentsResponse)
def list_incidents(
    limit: int = Query(default=20, ge=1, le=50),
    cursor: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> PaginatedIncidentsResponse:
    """List emergency incidents owned by the authenticated family/admin."""
    table = get_table(settings)
    items, next_cursor = incident_service.list_incidents_for_user(
        table, current_user, limit=limit, cursor=cursor
    )
    return PaginatedIncidentsResponse(
        items=items, next_cursor=next_cursor, count=len(items)
    )


@router.get("/incidents/{incident_id}", response_model=IncidentResponse)
def get_incident_detail(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Retrieve an emergency incident with all contact attempts and timeline."""
    table = get_table(settings)
    return incident_service.get_incident(table, current_user, incident_id)


@router.post("/incidents/{incident_id}/escalate", response_model=IncidentResponse)
def escalate_incident_next(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Advance escalation to the next approved emergency contact on ack timeout."""
    table = get_table(settings)
    return incident_service.escalate_next_contact(
        table, settings, current_user, incident_id
    )


@router.post("/incidents/{incident_id}/acknowledge", response_model=IncidentResponse)
def acknowledge_incident(
    incident_id: str,
    payload: Optional[IncidentAcknowledgeRequest] = Body(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Acknowledge an active emergency incident and stop further escalation."""
    table = get_table(settings)
    return incident_service.acknowledge_incident(
        table,
        settings,
        current_user,
        incident_id,
        note=payload.note if payload else None,
    )


@router.post("/incidents/{incident_id}/resolve", response_model=IncidentResponse)
def resolve_incident(
    incident_id: str,
    payload: Optional[IncidentResolveRequest] = Body(default=None),
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Resolve an acknowledged emergency incident."""
    table = get_table(settings)
    req = payload or IncidentResolveRequest()
    return incident_service.resolve_incident(
        table, current_user, incident_id, req.resolution_note
    )


@router.post("/incidents/{incident_id}/cancel", response_model=IncidentResponse)
def cancel_incident(
    incident_id: str,
    current_user: AuthenticatedUser = Depends(_require_family_or_admin),
    settings: Settings = Depends(get_settings),
) -> IncidentResponse:
    """Cancel an active emergency incident."""
    table = get_table(settings)
    return incident_service.cancel_incident(
        table, settings, current_user, incident_id
    )
