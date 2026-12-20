"""Pydantic schemas for emergency incidents, contact attempts, and timelines."""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class IncidentState(str, Enum):
    CREATED = "CREATED"
    CONTACTING_PRIMARY = "CONTACTING_PRIMARY"
    CONTACTING_SECONDARY = "CONTACTING_SECONDARY"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"
    FAILED_REQUIRING_MANUAL_REVIEW = "FAILED_REQUIRING_MANUAL_REVIEW"


class IncidentTriggerType(str, Enum):
    EXPLICIT_SOS = "EXPLICIT_SOS"
    NO_RESPONSE_ESCALATION = "NO_RESPONSE_ESCALATION"
    DETERMINISTIC_CHECKIN_EMERGENCY = "DETERMINISTIC_CHECKIN_EMERGENCY"
    CHECKIN_NEEDS_ASSISTANCE = "CHECKIN_NEEDS_ASSISTANCE"


class IncidentSeverity(str, Enum):
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SosTriggerRequest(BaseModel):
    """Payload to trigger an explicit manual SOS incident."""

    reason: str = Field(
        default="Explicit SOS triggered by elder or caregiver",
        min_length=3,
        max_length=300,
    )
    escalation_timeout_seconds: Optional[int] = Field(default=None, ge=15, le=1800)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class IncidentAcknowledgeRequest(BaseModel):
    """Payload to acknowledge an active emergency incident."""

    note: Optional[str] = Field(default=None, max_length=300)


class IncidentResolveRequest(BaseModel):
    """Payload to resolve an acknowledged emergency incident."""

    resolution_note: str = Field(
        default="Caregiver confirmed elder is safe and situation is resolved.",
        min_length=3,
        max_length=400,
    )


class ContactAttemptRecord(BaseModel):
    """Record of an outbound call + messaging attempt to an emergency contact."""

    attempt_number: int
    contact_id: str
    contact_name: str
    contact_phone: str
    priority: int
    designation: str
    voice_provider: str
    voice_call_id: Optional[str] = None
    call_status: str
    messaging_channel: str
    messaging_message_id: Optional[str] = None
    messaging_delivered: bool = False
    error: Optional[str] = None
    attempted_at: datetime


class IncidentTimelineEvent(BaseModel):
    """Audit timeline entry for an emergency incident."""

    event_id: int
    timestamp: datetime
    state: IncidentState
    action: str
    detail: str


class IncidentResponse(BaseModel):
    """Persisted emergency incident representation."""

    incident_id: str
    profile_id: str
    owner_id: str
    profile_name: str
    trigger_type: IncidentTriggerType
    severity: IncidentSeverity
    reason: str
    state: IncidentState
    source_session_id: Optional[str] = None
    current_contact_index: int = 0
    total_approved_contacts: int = 0
    escalation_timeout_seconds: int = 120
    contact_attempts: List[ContactAttemptRecord] = Field(default_factory=list)
    timeline: List[IncidentTimelineEvent] = Field(default_factory=list)
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    acknowledgement_note: Optional[str] = None
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolution_note: Optional[str] = None
    cancelled_at: Optional[datetime] = None
    execution_arn: Optional[str] = None
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime


class PaginatedIncidentsResponse(BaseModel):
    """Paginated list of emergency incidents."""

    items: List[IncidentResponse]
    next_cursor: Optional[str] = None
    count: int
