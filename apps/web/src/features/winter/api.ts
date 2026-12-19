import { apiRequest } from "@/lib/http";

export type SafetyLevel = "SAFE" | "CAUTION" | "AVOID";
export type Scenario = "cold_night" | "dense_fog" | "severe_air";

export interface BilingualText {
  en: string;
  hi: string;
}

export interface WinterToday {
  lat: number;
  lon: number;
  weather: {
    local_time: string;
    temperature: number | null;
    apparent_temperature: number | null;
    wind_speed_kmh: number | null;
    visibility_m: number | null;
    humidity: number | null;
    tonight_low: number | null;
    today_min: number | null;
    today_max: number | null;
  } | null;
  air: { us_aqi: number | null; pm2_5: number | null } | null;
  level: SafetyLevel;
  reasons: (BilingualText & { code: string; level: "INFO" | "CAUTION" | "AVOID" })[];
  tip: BilingualText | null;
  cta: (BilingualText & { service: "saathi" | "aasra"; href: string })[];
  partial: boolean;
  source: string;
  updated_at: string;
  scenario: Scenario | null;
  demo_mode: boolean;
}

export function fetchWinterToday(lat: number, lon: number, scenario: Scenario | ""): Promise<WinterToday> {
  const qs = scenario ? `&scenario=${scenario}` : "";
  return apiRequest(`/api/v1/winter/today?lat=${lat}&lon=${lon}${qs}`, { method: "GET" });
}
