export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ApiStatusResponse {
  status: string;
  api_version: string;
  service: string;
  region: string;
  phase: string;
  capabilities: {
    auth_configured: boolean;
    ai_enabled: boolean;
    telephony_enabled: boolean;
    emergency_workflows_enabled: boolean;
  };
  timestamp: string;
}

export type UserRole = "FAMILY" | "ADMIN";
export type PreferredLanguage = "en" | "hi";
export type ConsentStatus = "granted" | "pending" | "revoked";
export type ProfileStatus = "active" | "inactive";
export type ContactDesignation = "primary" | "secondary";
export type DayOfWeek = "mon" | "tue" | "wed" | "thu" | "fri" | "sat" | "sun";

export interface AuthConfigResponse {
  mode: "cognito" | "dev";
  region: string;
  cognito_user_pool_id?: string | null;
  cognito_app_client_id?: string | null;
}

export interface UserResponse {
  sub: string;
  email: string;
  name?: string | null;
  role: UserRole;
}

export interface ElderlyProfile {
  profile_id: string;
  owner_id: string;
  name: string;
  preferred_language: PreferredLanguage;
  timezone: string;
  location?: string | null;
  consent_status: ConsentStatus;
  consent_updated_at?: string | null;
  status: ProfileStatus;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface EmergencyContact {
  contact_id: string;
  profile_id: string;
  owner_id: string;
  name: string;
  phone_number: string;
  relationship: string;
  priority: number;
  designation: ContactDesignation;
  consent_status: ConsentStatus;
  is_active: boolean;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface CheckinSettings {
  profile_id: string;
  owner_id: string;
  preferred_times: string[];
  days_of_week: DayOfWeek[];
  language: PreferredLanguage;
  enabled: boolean;
  max_retries: number;
  retry_delay_seconds: number;
  schedule_sync_status: string;
  is_demo: boolean;
  updated_at: string;
}

export type CheckinOutcome =
  | "SAFE"
  | "NEEDS_ASSISTANCE"
  | "EMERGENCY"
  | "NO_RESPONSE"
  | "UNCERTAIN";

export type CheckinSessionStatus =
  | "PENDING"
  | "CALL_INITIATED"
  | "AWAITING_CALLBACK"
  | "RETRY_SCHEDULED"
  | "COMPLETED"
  | "CANCELLED"
  | "FAILED";

export type VoiceCallStatus =
  | "INITIATED"
  | "RINGING"
  | "ANSWERED"
  | "COMPLETED"
  | "NO_ANSWER"
  | "BUSY"
  | "FAILED";

export interface CheckinSession {
  session_id: string;
  profile_id: string;
  owner_id: string;
  profile_name: string;
  trigger_type: "SCHEDULED" | "MANUAL";
  status: CheckinSessionStatus;
  outcome?: CheckinOutcome | null;
  call_status?: VoiceCallStatus | null;
  provider_name: string;
  provider_call_id?: string | null;
  target_phone?: string | null;
  language: PreferredLanguage;
  attempt: number;
  max_retries: number;
  retry_delay_seconds: number;
  idempotency_key: string;
  execution_arn?: string | null;
  transcript_summary?: string | null;
  created_at: string;
  updated_at: string;
  completed_at?: string | null;
  cancelled_at?: string | null;
}

export interface WorkflowHistoryEvent {
  event_id: number;
  timestamp: string;
  event_type: string;
  state_name?: string | null;
  detail?: string | null;
}

export interface CheckinSessionDetail {
  session: CheckinSession;
  history: WorkflowHistoryEvent[];
}

export function formatIST(utcIso: string): string {
  return (
    new Date(utcIso).toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      dateStyle: "medium",
      timeStyle: "short",
    }) + " IST"
  );
}

export interface ActivityItem {
  activity_id: string;
  profile_id?: string | null;
  profile_name?: string | null;
  action: string;
  description: string;
  created_at: string;
  is_demo: boolean;
}

export interface UpcomingCheckinItem {
  profile_id: string;
  profile_name: string;
  scheduled_time: string;
  day_of_week: string;
  language: PreferredLanguage;
  timezone: string;
}

export interface ProfileCardSummary {
  profile: ElderlyProfile;
  primary_contact_name?: string | null;
  primary_contact_phone?: string | null;
  contacts_count: number;
  checkin_enabled: boolean;
  checkin_language: PreferredLanguage;
  preferred_times: string[];
  last_checkin_at?: string | null;
  last_checkin_outcome?: string | null;
  current_safety_status: string;
  next_scheduled_checkin?: string | null;
}

export type IncidentState =
  | "CREATED"
  | "CONTACTING_PRIMARY"
  | "CONTACTING_SECONDARY"
  | "ACKNOWLEDGED"
  | "RESOLVED"
  | "CANCELLED"
  | "FAILED_REQUIRING_MANUAL_REVIEW";

export interface ContactAttemptRecord {
  attempt_number: number;
  contact_id: string;
  contact_name: string;
  contact_phone: string;
  priority: number;
  designation: string;
  voice_provider: string;
  voice_call_id?: string | null;
  call_status: string;
  messaging_channel: string;
  messaging_message_id?: string | null;
  messaging_delivered: boolean;
  error?: string | null;
  attempted_at: string;
}

export interface IncidentTimelineEvent {
  event_id: number;
  timestamp: string;
  state: IncidentState;
  action: string;
  detail: string;
}

export interface EmergencyIncident {
  incident_id: string;
  profile_id: string;
  owner_id: string;
  profile_name: string;
  trigger_type: string;
  severity: "HIGH" | "CRITICAL";
  reason: string;
  state: IncidentState;
  source_session_id?: string | null;
  current_contact_index: number;
  total_approved_contacts: number;
  escalation_timeout_seconds: number;
  contact_attempts: ContactAttemptRecord[];
  timeline: IncidentTimelineEvent[];
  acknowledged_by?: string | null;
  acknowledged_at?: string | null;
  acknowledgement_note?: string | null;
  resolved_by?: string | null;
  resolved_at?: string | null;
  resolution_note?: string | null;
  cancelled_at?: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface DashboardAnalytics {
  total_checkins: number;
  completed_checkins: number;
  completion_rate_percent: number;
  missed_checkins: number;
  average_acknowledgement_seconds?: number | null;
  total_emergency_incidents: number;
}

export interface DashboardSummary {
  metrics: {
    total_profiles: number;
    people_monitored: number;
    todays_checkins: number;
    active_emergency_incidents: number;
    successful_checkins: number;
    pending_acknowledgements: number;
  };
  analytics: DashboardAnalytics;
  recent_activity: ActivityItem[];
  upcoming_checkins: UpcomingCheckinItem[];
  recent_checkins: CheckinSession[];
  active_incidents: EmergencyIncident[];
  incident_history: EmergencyIncident[];
  profile_cards: ProfileCardSummary[];
}

export function getDashboardWebSocketUrl(token: string): string {
  const configuredWs = process.env.NEXT_PUBLIC_WS_URL?.replace(/\/$/, "");
  if (configuredWs) {
    return `${configuredWs}?token=${encodeURIComponent(token)}`;
  }
  const base = API_BASE_URL.replace(/^http/, "ws");
  return `${base}/api/v1/ws/dashboard?token=${encodeURIComponent(token)}`;
}

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        message = errBody.detail;
      } else if (Array.isArray(errBody?.detail) && errBody.detail[0]?.msg) {
        message = errBody.detail[0].msg;
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }

  return res.json();
}

export function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  return apiRequest<HealthResponse>("/health", { method: "GET", signal });
}

export function fetchApiStatus(signal?: AbortSignal): Promise<ApiStatusResponse> {
  return apiRequest<ApiStatusResponse>("/api/v1/status", { method: "GET", signal });
}

export function fetchAuthConfig(): Promise<AuthConfigResponse> {
  return apiRequest<AuthConfigResponse>("/api/v1/auth/config", { method: "GET" });
}

export function fetchMe(token: string): Promise<UserResponse> {
  return apiRequest<UserResponse>("/api/v1/auth/me", { method: "GET" }, token);
}

export function devRegister(payload: {
  email: string;
  password: string;
  name: string;
  role: UserRole;
}): Promise<{ access_token: string; user: UserResponse }> {
  return apiRequest("/api/v1/auth/dev/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function devLogin(payload: {
  email: string;
  password: string;
}): Promise<{ access_token: string; user: UserResponse }> {
  return apiRequest("/api/v1/auth/dev/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function devSeedDemoAccounts(): Promise<{
  accounts: { email: string; name: string; role: UserRole }[];
}> {
  return apiRequest("/api/v1/auth/dev/seed-demo-accounts", {
    method: "POST",
  });
}

export function fetchDashboardSummary(
  token: string,
  includeAll = false
): Promise<DashboardSummary> {
  const qs = includeAll ? "?include_all=true" : "";
  return apiRequest(`/api/v1/dashboard/summary${qs}`, { method: "GET" }, token);
}

export function seedDemoData(token: string): Promise<ElderlyProfile[]> {
  return apiRequest("/api/v1/dashboard/demo-seed", { method: "POST" }, token);
}

export function createElderlyProfile(
  token: string,
  payload: {
    name: string;
    preferred_language: PreferredLanguage;
    timezone: string;
    location?: string;
    consent_status: ConsentStatus;
  }
): Promise<ElderlyProfile> {
  return apiRequest(
    "/api/v1/profiles",
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function getElderlyProfile(
  token: string,
  profileId: string
): Promise<ElderlyProfile> {
  return apiRequest(`/api/v1/profiles/${profileId}`, { method: "GET" }, token);
}

export function updateElderlyProfile(
  token: string,
  profileId: string,
  payload: Partial<{
    name: string;
    preferred_language: PreferredLanguage;
    timezone: string;
    location: string;
    consent_status: ConsentStatus;
    status: ProfileStatus;
  }>
): Promise<ElderlyProfile> {
  return apiRequest(
    `/api/v1/profiles/${profileId}`,
    { method: "PATCH", body: JSON.stringify(payload) },
    token
  );
}

export function deactivateElderlyProfile(
  token: string,
  profileId: string
): Promise<ElderlyProfile> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/deactivate`,
    { method: "POST" },
    token
  );
}

export function listEmergencyContacts(
  token: string,
  profileId: string
): Promise<{ items: EmergencyContact[]; next_cursor?: string | null; count: number }> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/contacts`,
    { method: "GET" },
    token
  );
}

export function addEmergencyContact(
  token: string,
  profileId: string,
  payload: {
    name: string;
    phone_number: string;
    relationship: string;
    priority: number;
    designation: ContactDesignation;
    consent_status: ConsentStatus;
    is_active: boolean;
  }
): Promise<EmergencyContact> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/contacts`,
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function updateEmergencyContact(
  token: string,
  profileId: string,
  contactId: string,
  payload: Partial<{
    name: string;
    phone_number: string;
    relationship: string;
    priority: number;
    designation: ContactDesignation;
    consent_status: ConsentStatus;
    is_active: boolean;
  }>
): Promise<EmergencyContact> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/contacts/${contactId}`,
    { method: "PATCH", body: JSON.stringify(payload) },
    token
  );
}

export function reorderEmergencyContacts(
  token: string,
  profileId: string,
  contactIds: string[]
): Promise<EmergencyContact[]> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/contacts/reorder`,
    { method: "PUT", body: JSON.stringify({ contact_ids: contactIds }) },
    token
  );
}

export function getCheckinSettings(
  token: string,
  profileId: string
): Promise<CheckinSettings> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/checkin-settings`,
    { method: "GET" },
    token
  );
}

export function upsertCheckinSettings(
  token: string,
  profileId: string,
  payload: {
    preferred_times: string[];
    days_of_week: DayOfWeek[];
    language: PreferredLanguage;
    enabled: boolean;
    max_retries?: number;
    retry_delay_seconds?: number;
  }
): Promise<CheckinSettings> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/checkin-settings`,
    { method: "PUT", body: JSON.stringify(payload) },
    token
  );
}

export function startManualCheckin(
  token: string,
  profileId: string
): Promise<CheckinSession> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/checkins/start`,
    { method: "POST", body: JSON.stringify({}) },
    token
  );
}

export function listProfileCheckinSessions(
  token: string,
  profileId: string
): Promise<{ items: CheckinSession[]; next_cursor?: string | null; count: number }> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/checkins/sessions`,
    { method: "GET" },
    token
  );
}

export function getCheckinSessionDetail(
  token: string,
  sessionId: string
): Promise<CheckinSessionDetail> {
  return apiRequest(
    `/api/v1/checkins/sessions/${sessionId}`,
    { method: "GET" },
    token
  );
}

export function cancelCheckinSession(
  token: string,
  sessionId: string
): Promise<CheckinSession> {
  return apiRequest(
    `/api/v1/checkins/sessions/${sessionId}/cancel`,
    { method: "POST" },
    token
  );
}

export function sendMockVoiceCallback(payload: {
  session_id: string;
  provider_call_id: string;
  call_status: VoiceCallStatus;
  outcome?: CheckinOutcome;
  transcript_summary?: string;
}): Promise<CheckinSession> {
  return apiRequest("/api/v1/checkins/callbacks/voice", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export interface ConversationTurn {
  speaker: "assistant" | "elder";
  text: string;
  dtmf?: string | null;
  timestamp?: string | null;
}

export interface CheckinAnalysisResult {
  intent: CheckinOutcome;
  confidence: number;
  distress_indicators: string[];
  user_requested_help: boolean;
  conversation_summary: string;
  recommended_next_step: string;
}

export interface ConversationStepResponse {
  assistant_reply: string;
  language: PreferredLanguage;
  sos_triggered: boolean;
  should_end_call: boolean;
  turns: ConversationTurn[];
  analysis?: CheckinAnalysisResult | null;
  final_outcome?: CheckinOutcome | null;
  analysis_source?: "bedrock_nova" | "deterministic_fallback" | null;
  raw_audio_stored: boolean;
}

export function simulateProfileConversation(
  token: string,
  profileId: string,
  payload: {
    language: PreferredLanguage;
    turns: ConversationTurn[];
    latest_user_utterance?: string;
    dtmf_digit?: string;
    finalize?: boolean;
  }
): Promise<ConversationStepResponse> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/checkins/simulate-conversation`,
    { method: "POST", body: JSON.stringify(payload) },
    token
  );
}

export function triggerManualSos(
  token: string,
  profileId: string,
  reason = "Explicit SOS triggered by caregiver"
): Promise<EmergencyIncident> {
  return apiRequest(
    `/api/v1/profiles/${profileId}/incidents/sos`,
    { method: "POST", body: JSON.stringify({ reason }) },
    token
  );
}

export function escalateIncident(
  token: string,
  incidentId: string
): Promise<EmergencyIncident> {
  return apiRequest(
    `/api/v1/incidents/${incidentId}/escalate`,
    { method: "POST" },
    token
  );
}

export function acknowledgeIncident(
  token: string,
  incidentId: string,
  note?: string
): Promise<EmergencyIncident> {
  return apiRequest(
    `/api/v1/incidents/${incidentId}/acknowledge`,
    { method: "POST", body: JSON.stringify({ note }) },
    token
  );
}

export function resolveIncident(
  token: string,
  incidentId: string,
  resolutionNote = "Caregiver confirmed elder is safe."
): Promise<EmergencyIncident> {
  return apiRequest(
    `/api/v1/incidents/${incidentId}/resolve`,
    { method: "POST", body: JSON.stringify({ resolution_note: resolutionNote }) },
    token
  );
}

export function cancelIncident(
  token: string,
  incidentId: string
): Promise<EmergencyIncident> {
  return apiRequest(
    `/api/v1/incidents/${incidentId}/cancel`,
    { method: "POST" },
    token
  );
}
