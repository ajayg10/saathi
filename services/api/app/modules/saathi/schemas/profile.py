"""Elderly profile Pydantic schemas."""

from datetime import datetime
from enum import Enum
from typing import List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator


class PreferredLanguage(str, Enum):
    EN = "en"
    HI = "hi"


class ConsentStatus(str, Enum):
    GRANTED = "granted"
    PENDING = "pending"
    REVOKED = "revoked"


class ProfileStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid IANA timezone: '{value}'") from exc
    return value


class ElderlyProfileCreate(BaseModel):
    """Payload for creating an elderly profile."""

    name: str = Field(min_length=2, max_length=120)
    preferred_language: PreferredLanguage = PreferredLanguage.EN
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    location: Optional[str] = Field(default=None, max_length=160)
    consent_status: ConsentStatus = ConsentStatus.PENDING

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, v: str) -> str:
        return _validate_timezone(v.strip())


class ElderlyProfileUpdate(BaseModel):
    """Payload for updating an elderly profile."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    preferred_language: Optional[PreferredLanguage] = None
    timezone: Optional[str] = Field(default=None, max_length=64)
    location: Optional[str] = Field(default=None, max_length=160)
    consent_status: Optional[ConsentStatus] = None
    status: Optional[ProfileStatus] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_timezone(v.strip())


class ElderlyProfileResponse(BaseModel):
    """Persisted elderly profile representation."""

    profile_id: str
    owner_id: str
    name: str
    preferred_language: PreferredLanguage
    timezone: str
    location: Optional[str] = None
    consent_status: ConsentStatus
    consent_updated_at: Optional[datetime] = None
    status: ProfileStatus
    is_demo: bool = False
    created_at: datetime
    updated_at: datetime


class PaginatedProfilesResponse(BaseModel):
    """Paginated list of elderly profiles."""

    items: List[ElderlyProfileResponse]
    next_cursor: Optional[str] = None
    count: int
