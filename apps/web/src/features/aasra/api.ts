import { apiRequest } from "@/lib/http";

export type CaseStatus =
  | "RECEIVED" | "TRIAGED" | "ASSIGNED" | "ACCEPTED" | "PICKED_UP" | "SHELTERED" | "NOT_FOUND"
  | "DECLINED" | "RECHECK_DUE" | "NO_CAPACITY" | "NO_VAN" | "ESCALATED" | "CLOSED";
export type CrewAction = "ACCEPT" | "PICKED_UP" | "NOT_FOUND" | "DECLINED" | "SHELTERED";
export type Need = "elderly" | "child" | "woman" | "injured";

export interface AasraCase {
  case_id: string;
  status: CaseStatus;
  priority: number;
  reasons: string[];
  cues: string[];
  lat: number;
  lon: number;
  note?: string;
  summary_en?: string;
  triage_source?: "ai" | "rules";
  shelter_id?: string | null;
  van_id?: string | null;
  attempt: number;
  deadline_at?: number | null;
  escalation_reason?: string | null;
  simulated: boolean;
  created_at: string;
}

export interface CaseDetail extends AasraCase {
  image_url: string | null;
  shelter: Shelter | null;
  van: { van_id: string; name: string; status: string } | null;
  events: { type: string; message: string; at: string }[];
}

export interface Shelter {
  shelter_id: string;
  name: string;
  type: "MEN" | "WOMEN" | "FAMILY";
  capacity: number;
  occupied: number;
  held: number;
  available: number;
  lat: number;
  lon: number;
}

export interface Van {
  van_id: string;
  name: string;
  status: "FREE" | "ASSIGNED" | "OFFLINE";
  lat: number;
  lon: number;
  crew_token: string;
  current_case_id: string | null;
}

export interface ReporterStatus {
  stage: "RECEIVED" | "TEAM_ASSIGNED" | "PICKED_UP" | "SAFE" | "CLOSED";
  outcome: "DECLINED" | "NOT_FOUND" | "CLOSED" | "ESCALATED" | null;
  message_en: string;
  message_hi: string;
  shelter_name: string | null;
  updated_at: string;
  simulated: boolean;
}

export interface CrewJob {
  van: { van_id: string; name: string; status: string; simulated: boolean };
  job: {
    case_id: string;
    status: CaseStatus;
    priority: number;
    reasons: string[];
    summary_en?: string;
    note?: string;
    maps_url: string;
    image_url: string | null;
    deadline_at: number | null;
    attempt: number;
    shelter: { name: string; maps_url: string } | null;
    simulated: boolean;
  } | null;
}

export function createReport(form: FormData, idempotencyKey: string): Promise<{ case_id: string; reporter_token: string }> {
  return apiRequest("/api/v1/aasra/reports", { method: "POST", body: form, headers: { "Idempotency-Key": idempotencyKey } });
}

export const getReporterStatus = (token: string): Promise<ReporterStatus> =>
  apiRequest(`/api/v1/aasra/r/${token}`, { method: "GET" });

export const getCrewJob = (token: string): Promise<CrewJob> => apiRequest(`/api/v1/aasra/crew/${token}/job`, { method: "GET" });

export const crewRespond = (token: string, action: CrewAction) =>
  apiRequest(`/api/v1/aasra/crew/${token}/respond`, { method: "POST", body: JSON.stringify({ action }) });

export const listCases = (auth: string): Promise<AasraCase[]> => apiRequest("/api/v1/aasra/cases", { method: "GET" }, auth);

export const getCase = (auth: string, id: string): Promise<CaseDetail> => apiRequest(`/api/v1/aasra/cases/${id}`, { method: "GET" }, auth);

export const caseAction = (auth: string, id: string, body: { action: "reassign" | "override_shelter" | "close"; shelter_id?: string; note?: string }) =>
  apiRequest(`/api/v1/aasra/cases/${id}/actions`, { method: "POST", body: JSON.stringify(body) }, auth);

export const listShelters = (auth: string): Promise<Shelter[]> => apiRequest("/api/v1/aasra/shelters", { method: "GET" }, auth);

export const listVans = (auth: string): Promise<{ vans: Van[]; demo_mode: boolean }> =>
  apiRequest("/api/v1/aasra/vans", { method: "GET" }, auth);

export const demoSeed = (auth: string) => apiRequest("/api/v1/aasra/demo/seed", { method: "POST" }, auth);

export const demoReset = (auth: string) => apiRequest("/api/v1/aasra/demo/reset", { method: "POST" }, auth);
