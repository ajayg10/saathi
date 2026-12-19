const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export type UserRole = "FAMILY" | "ADMIN";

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

export function formatIST(utcIso: string): string {
  return (
    new Date(utcIso).toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      dateStyle: "medium",
      timeStyle: "short",
    }) + " IST"
  );
}

export function getDashboardWebSocketUrl(token: string): string {
  const configuredWs = process.env.NEXT_PUBLIC_WS_URL?.replace(/\/$/, "");
  if (configuredWs) {
    return `${configuredWs}?token=${encodeURIComponent(token)}`;
  }
  const base = API_BASE_URL.replace(/^http/, "ws");
  return `${base}/api/v1/ws/dashboard?token=${encodeURIComponent(token)}`;
}

export async function apiFetch(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<Response> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(typeof options.body === "string" ? { "Content-Type": "application/json" } : {}),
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

  return res;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  return (await apiFetch(path, options, token)).json();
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
