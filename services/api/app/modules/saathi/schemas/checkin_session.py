"""Pydantic schemas for check-in sessions, callbacks, and workflow execution history."""

from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field

from app.shared.providers.voice import CheckinOutcome, VoiceCallStatus
from app.modules.saathi.schemas.profile import PreferredLanguage


class SessionTriggerType(str, Enum):
    SCHEDULED = "SCHEDULED"
    MANUAL = "MANUAL"


class CheckinSessionStatus(str, Enum):
    PENDING = "PENDING"
    CALL_INITIATED = "CALL_INITIATED"
    AWAITING_CALLBACK = "AWAITING_CALLBACK"
    RETRY_SCHEDULED = "RETRY_SCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class ManualCheckinStartRequest(BaseModel):
    """Payload for manually triggering a check-in workflow."""

    target_phone: Optional[str] = Field(
        default=None,
        description="Optional override phone for testing; defaults to primary active contact",
    )
    idempotency_key: Optional[str] = Field(default=None, max_length=128)


class CheckinSessionResponse(BaseModel):
    """Persisted check-in session record (all timestamps in UTC)."""

    session_id: str
    profile_id: str
    owner_id: str
    profile_name: str
    trigger_type: SessionTriggerType
    status: CheckinSessionStatus
    outcome: Optional[CheckinOutcome] = None
    call_status: Optional[VoiceCallStatus] = None
    provider_name: str = "mock"
    provider_call_id: Optional[str] = None
    target_phone: Optional[str] = None
    language: PreferredLanguage = PreferredLanguage.EN
    attempt: int = 1
    max_retries: int = 2
    retry_delay_seconds: int = 300
    idempotency_key: str
    execution_arn: Optional[str] = None
    transcript_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None


class PaginatedCheckinSessionsResponse(BaseModel):
    """Paginated list of check-in sessions."""

    items: List[CheckinSessionResponse]
    next_cursor: Optional[str] = None
    count: int


class WorkflowHistoryEvent(BaseModel):
    """Normalized Step Functions or local workflow execution event."""

    event_id: int
    timestamp: datetime
    event_type: str
    state_name: Optional[str] = None
    detail: Optional[str] = None


class CheckinSessionDetailResponse(BaseModel):
    """Session detail paired with workflow execution history."""

    session: CheckinSessionResponse
    history: List[WorkflowHistoryEvent]


class VoiceCallbackRequest(BaseModel):
    """Provider callback payload for completing or advancing a check-in session."""

    session_id: str
    provider_call_id: str
    call_status: VoiceCallStatus
    outcome: Optional[CheckinOutcome] = None
    transcript_summary: Optional[str] = None
    duration_seconds: Optional[int] = None
