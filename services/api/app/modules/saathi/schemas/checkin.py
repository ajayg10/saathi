"""Check-in schedule configuration Pydantic schemas."""

import re
from datetime import datetime
from enum import Enum
from typing import List

from pydantic import BaseModel, Field, field_validator

from app.modules.saathi.schemas.profile import PreferredLanguage

_TIME_24H_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


class DayOfWeek(str, Enum):
    MON = "mon"
    TUE = "tue"
    WED = "wed"
    THU = "thu"
    FRI = "fri"
    SAT = "sat"
    SUN = "sun"


class CheckinSettingsUpsert(BaseModel):
    """Payload to configure check-in schedule preferences for an elderly profile."""

    preferred_times: List[str] = Field(default_factory=lambda: ["09:00", "20:00"], max_length=6)
    days_of_week: List[DayOfWeek] = Field(
        default_factory=lambda: [
            DayOfWeek.MON,
            DayOfWeek.TUE,
            DayOfWeek.WED,
            DayOfWeek.THU,
            DayOfWeek.FRI,
            DayOfWeek.SAT,
            DayOfWeek.SUN,
        ]
    )
    language: PreferredLanguage = PreferredLanguage.EN
    enabled: bool = True
    max_retries: int = Field(default=2, ge=0, le=5)
    retry_delay_seconds: int = Field(default=300, ge=30, le=3600)

    @field_validator("preferred_times")
    @classmethod
    def validate_times(cls, v: List[str]) -> List[str]:
        cleaned: List[str] = []
        for item in v:
            t = item.strip()
            if not _TIME_24H_RE.match(t):
                raise ValueError(f"Invalid time '{item}'. Expected 24-hour HH:MM format.")
            if t not in cleaned:
                cleaned.append(t)
        return sorted(cleaned)

    @field_validator("days_of_week")
    @classmethod
    def deduplicate_days(cls, v: List[DayOfWeek]) -> List[DayOfWeek]:
        seen: List[DayOfWeek] = []
        for d in v:
            if d not in seen:
                seen.append(d)
        return seen


class CheckinSettingsResponse(BaseModel):
    """Persisted check-in settings representation."""

    profile_id: str
    owner_id: str
    preferred_times: List[str]
    days_of_week: List[DayOfWeek]
    language: PreferredLanguage
    enabled: bool
    max_retries: int = 2
    retry_delay_seconds: int = 300
    schedule_sync_status: str = "not_synced"
    is_demo: bool = False
    updated_at: datetime
