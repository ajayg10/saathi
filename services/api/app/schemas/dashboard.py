"""Dashboard summary Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.schemas.checkin_session import CheckinSessionResponse
from app.schemas.incident import IncidentResponse
from app.schemas.profile import ElderlyProfileResponse, PreferredLanguage


class DashboardMetrics(BaseModel):
    """Top-level KPI metrics derived from persisted data."""

    people_monitored: int
    todays_checkins: int
    active_emergency_incidents: int


class ActivityItem(BaseModel):
    """Persisted activity feed entry."""

    activity_id: str
    profile_id: Optional[str] = None
    profile_name: Optional[str] = None
    action: str
    description: str
    created_at: datetime
    is_demo: bool = False


class UpcomingCheckinItem(BaseModel):
    """Scheduled check-in item for today/upcoming window."""

    profile_id: str
    profile_name: str
    scheduled_time: str
    day_of_week: str
    language: PreferredLanguage
    timezone: str


class ProfileCardSummary(BaseModel):
    """Enriched elderly profile card for the dashboard."""

    profile: ElderlyProfileResponse
    primary_contact_name: Optional[str] = None
    primary_contact_phone: Optional[str] = None
    contacts_count: int = 0
    checkin_enabled: bool = False
    checkin_language: PreferredLanguage = PreferredLanguage.EN
    preferred_times: List[str] = []


class DashboardSummaryResponse(BaseModel):
    """Complete Phase 1 dashboard payload."""

    metrics: DashboardMetrics
    recent_activity: List[ActivityItem]
    upcoming_checkins: List[UpcomingCheckinItem]
    recent_checkins: List[CheckinSessionResponse] = []
    active_incidents: List[IncidentResponse] = []
    profile_cards: List[ProfileCardSummary]
