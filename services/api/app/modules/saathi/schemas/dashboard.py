"""Dashboard summary Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel

from app.modules.saathi.schemas.checkin_session import CheckinSessionResponse
from app.modules.saathi.schemas.incident import IncidentResponse
from app.modules.saathi.schemas.profile import ElderlyProfileResponse, PreferredLanguage


class DashboardMetrics(BaseModel):
    """Top-level KPI metrics derived from persisted data."""

    total_profiles: int = 0
    people_monitored: int
    todays_checkins: int
    active_emergency_incidents: int
    successful_checkins: int = 0
    pending_acknowledgements: int = 0


class DashboardAnalytics(BaseModel):
    """Real analytics computed strictly from persisted check-ins and incidents."""

    total_checkins: int = 0
    completed_checkins: int = 0
    completion_rate_percent: float = 0.0
    missed_checkins: int = 0
    average_acknowledgement_seconds: Optional[float] = None
    total_emergency_incidents: int = 0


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
    last_checkin_at: Optional[datetime] = None
    last_checkin_outcome: Optional[str] = None
    current_safety_status: str = "NO_DATA"
    next_scheduled_checkin: Optional[str] = None


class DashboardSummaryResponse(BaseModel):
    """Complete Phase 5 real-time dashboard payload."""

    metrics: DashboardMetrics
    analytics: DashboardAnalytics = DashboardAnalytics()
    recent_activity: List[ActivityItem]
    upcoming_checkins: List[UpcomingCheckinItem]
    recent_checkins: List[CheckinSessionResponse] = []
    active_incidents: List[IncidentResponse] = []
    incident_history: List[IncidentResponse] = []
    profile_cards: List[ProfileCardSummary]
