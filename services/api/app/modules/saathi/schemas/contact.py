"""Emergency contact Pydantic schemas with Indian phone number validation."""

import re
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator

from app.modules.saathi.schemas.profile import ConsentStatus

_INDIAN_PHONE_RE = re.compile(r"^(?:\+91|91|0)?([6-9]\d{9})$")


class ContactDesignation(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"


def normalize_indian_phone(raw: str) -> str:
    """Validate and normalize an Indian mobile number to +91XXXXXXXXXX."""
    compact = re.sub(r"[\s\-()]+", "", raw.strip())
    match = _INDIAN_PHONE_RE.match(compact)
    if not match:
        raise ValueError(
            "Invalid Indian mobile number. Expected 10 digits starting with 6-9 (e.g. +919876543210)."
        )
    return f"+91{match.group(1)}"


class EmergencyContactCreate(BaseModel):
    """Payload for adding an emergency contact."""

    name: str = Field(min_length=2, max_length=120)
    phone_number: str = Field(min_length=10, max_length=20)
    relationship: str = Field(min_length=2, max_length=60)
    priority: int = Field(default=1, ge=1, le=20)
    designation: ContactDesignation = ContactDesignation.PRIMARY
    consent_status: ConsentStatus = ConsentStatus.PENDING
    is_active: bool = True

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_indian_phone(v)


class EmergencyContactUpdate(BaseModel):
    """Payload for updating an emergency contact."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone_number: Optional[str] = Field(default=None, min_length=10, max_length=20)
    relationship: Optional[str] = Field(default=None, min_length=2, max_length=60)
    priority: Optional[int] = Field(default=None, ge=1, le=20)
    designation: Optional[ContactDesignation] = None
    consent_status: Optional[ConsentStatus] = None
    is_active: Optional[bool] = None

    @field_validator("phone_number")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_indian_phone(v)


class EmergencyContactReorderRequest(BaseModel):
    """Ordered list of contact IDs to assign priorities 1..N."""

    contact_ids: List[str] = Field(min_length=1)


class EmergencyContactResponse(BaseModel):
    """Persisted emergency contact representation."""

    contact_id: str
    profile_id: str
    owner_id: str
    name: str
    phone_number: str
    relationship: str
    priority: int
    designation: ContactDesignation
    consent_status: ConsentStatus
    is_active: bool
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime


class PaginatedContactsResponse(BaseModel):
    """Paginated list of emergency contacts."""

    items: List[EmergencyContactResponse]
    next_cursor: Optional[str] = None
    count: int
