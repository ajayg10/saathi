"use client";

import * as React from "react";
import { Activity, CheckCircle2, RefreshCw, AlertCircle } from "lucide-react";
import {
  fetchApiStatus,
  fetchHealth,
  type ApiStatusResponse,
  type HealthResponse,
} from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";

type ConnectionState = "loading" | "connected" | "error";

export function SystemStatusCard() {
  const [state, setState] = React.useState<ConnectionState>("loading");
  const [health, setHealth] = React.useState<HealthResponse | null>(null);
  const [apiStatus, setApiStatus] = React.useState<ApiStatusResponse | null>(
    null
  );
  const [errorMessage, setErrorMessage] = React.useState<string | null>(null);

  const loadStatus = React.useCallback(async (signal?: AbortSignal) => {
    setState("loading");
    setErrorMessage(null);
    try {
      const [healthData, statusData] = await Promise.all([
        fetchHealth(signal),
        fetchApiStatus(signal),
      ]);
      setHealth(healthData);
      setApiStatus(statusData);
      setState("connected");
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      setState("error");
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Unable to reach the SAATHI API service."
      );
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    void loadStatus(controller.signal);
    return () => controller.abort();
  }, [loadStatus]);

  return (
    <Card aria-live="polite">
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2.5">
            <Activity
              className="h-5 w-5 text-[var(--accent)]"
              aria-hidden="true"
            />
            <CardTitle>Platform Telemetry</CardTitle>
          </div>
          <CardDescription>
            Live connectivity check against the FastAPI backend (
            <code className="rounded bg-[var(--surface-muted)] px-1.5 py-0.5 text-xs">
              /health
            </code>{" "}
            and{" "}
            <code className="rounded bg-[var(--surface-muted)] px-1.5 py-0.5 text-xs">
              /api/v1/status
            </code>
            ).
          </CardDescription>
        </div>
        <Button
          variant="outline"
          size="sm"
          onClick={() => void loadStatus()}
          disabled={state === "loading"}
          aria-label="Refresh backend status"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${
              state === "loading" ? "animate-spin" : ""
            }`}
            aria-hidden="true"
          />
          Refresh
        </Button>
      </CardHeader>

      <CardContent className="space-y-4">
        {state === "loading" && (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/60 p-4 text-sm text-[var(--muted-foreground)]">
            Checking API service health...
          </div>
        )}

        {state === "error" && (
          <div
            role="status"
            className="flex items-start gap-3 rounded-xl border border-[#E5C9A8] bg-[#FBF3E4] p-4 text-sm text-[#7A4B11]"
          >
            <AlertCircle
              className="mt-0.5 h-5 w-5 shrink-0"
              aria-hidden="true"
            />
            <div className="space-y-1">
              <p className="font-semibold">Backend service unreachable</p>
              <p className="text-xs leading-relaxed opacity-90">
                {errorMessage ||
                  "Start the FastAPI server on port 8000 to verify live API telemetry."}
              </p>
            </div>
          </div>
        )}

        {state === "connected" && health && apiStatus && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 px-4 py-3">
              <div className="flex items-center gap-2.5">
                <CheckCircle2
                  className="h-5 w-5 text-[var(--accent)]"
                  aria-hidden="true"
                />
                <span className="text-sm font-semibold">
                  API Service Operational
                </span>
              </div>
              <Badge>{apiStatus.phase}</Badge>
            </div>

            <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
              <div className="rounded-xl border border-[var(--border)] p-3.5">
                <dt className="text-xs font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
                  Service &amp; Version
                </dt>
                <dd className="mt-1 font-semibold">
                  {health.service} · v{health.version}
                </dd>
              </div>
              <div className="rounded-xl border border-[var(--border)] p-3.5">
                <dt className="text-xs font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
                  API &amp; Region
                </dt>
                <dd className="mt-1 font-semibold">
                  {apiStatus.api_version} · {apiStatus.region}
                </dd>
              </div>
              <div className="rounded-xl border border-[var(--border)] p-3.5">
                <dt className="text-xs font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
                  Environment
                </dt>
                <dd className="mt-1 font-semibold capitalize">
                  {health.environment}
                </dd>
              </div>
              <div className="rounded-xl border border-[var(--border)] p-3.5">
                <dt className="text-xs font-medium uppercase tracking-wider text-[var(--muted-foreground)]">
                  Last Checked
                </dt>
                <dd className="mt-1 font-mono text-xs text-[var(--muted-foreground)]">
                  {new Date(health.timestamp).toLocaleTimeString()}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
