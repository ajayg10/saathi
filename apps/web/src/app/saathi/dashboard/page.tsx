"use client";

import * as React from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CalendarClock,
  CheckCircle2,
  Clock,
  MapPin,
  Mic,
  Phone,
  Plus,
  Radio,
  ShieldAlert,
  Sparkles,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { ProtectedRoute } from "@/components/protected-route";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  acknowledgeIncident,
  cancelIncident,
  escalateIncident,
  fetchDashboardSummary,
  resolveIncident,
  seedDemoData,
  type CheckinOutcome,
  type DashboardSummary,
} from "@/features/saathi/api";
import { formatIST, getDashboardWebSocketUrl } from "@/lib/http";
import { useAuth } from "@/lib/auth";

function outcomeVariant(outcome?: CheckinOutcome | string | null) {
  if (outcome === "SAFE") return "success" as const;
  if (
    outcome === "NEEDS_ASSISTANCE" ||
    outcome === "NO_RESPONSE" ||
    outcome === "EMERGENCY" ||
    outcome === "CONTACTING_PRIMARY" ||
    outcome === "CONTACTING_SECONDARY" ||
    outcome === "FAILED_REQUIRING_MANUAL_REVIEW"
  ) {
    return "warning" as const;
  }
  return "navy" as const;
}

export default function DashboardPage() {
  const { token, user, loading: authLoading, login } = useAuth();
  const [autoLoggingIn, setAutoLoggingIn] = React.useState(false);
  const demoAttemptedRef = React.useRef(false);
  const [summary, setSummary] = React.useState<DashboardSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [seeding, setSeeding] = React.useState(false);
  const [includeAll, setIncludeAll] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [wsState, setWsState] = React.useState<"connected" | "reconnecting" | "offline">(
    "offline"
  );

  React.useEffect(() => {
    if (!authLoading && !user && !demoAttemptedRef.current) {
      demoAttemptedRef.current = true;
      setAutoLoggingIn(true);
      void login("demo-family@saathi.demo", "SaathiDemo@123")
        .catch(() => {})
        .finally(() => setAutoLoggingIn(false));
    }
  }, [authLoading, user, login]);

  const loadDashboard = React.useCallback(async () => {
    if (!token) return;
    setError(null);
    try {
      const data = await fetchDashboardSummary(token, includeAll);
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, [token, includeAll]);

  React.useEffect(() => {
    setLoading(true);
    void loadDashboard();
  }, [loadDashboard]);

  // Real-time WebSocket connection for instant dashboard & control room updates
  React.useEffect(() => {
    if (!token) return;
    let closedByUser = false;
    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    const connect = () => {
      try {
        ws = new WebSocket(getDashboardWebSocketUrl(token));
        ws.onopen = () => {
          setWsState("connected");
        };
        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            if (
              msg.event_type === "CHECKIN_UPDATED" ||
              msg.event_type === "INCIDENT_UPDATED" ||
              msg.event_type === "DASHBOARD_REFRESH"
            ) {
              void loadDashboard();
            }
          } catch {
            // ignore non-json keepalive
          }
        };
        ws.onclose = () => {
          if (closedByUser) return;
          setWsState("reconnecting");
          reconnectTimer = setTimeout(connect, 4000);
        };
        ws.onerror = () => {
          ws?.close();
        };
      } catch {
        setWsState("offline");
      }
    };

    connect();
    return () => {
      closedByUser = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [token, loadDashboard]);

  const handleSeedDemo = async () => {
    if (!token) return;
    setSeeding(true);
    setError(null);
    try {
      await seedDemoData(token);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to seed demo data.");
    } finally {
      setSeeding(false);
    }
  };

  const handleIncidentAction = async (
    action: "ack" | "resolve" | "escalate" | "cancel",
    incidentId: string
  ) => {
    if (!token) return;
    setError(null);
    try {
      if (action === "ack") await acknowledgeIncident(token, incidentId);
      else if (action === "resolve") await resolveIncident(token, incidentId);
      else if (action === "escalate") await escalateIncident(token, incidentId);
      else await cancelIncident(token, incidentId);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Incident action failed.");
    }
  };

  if (authLoading || autoLoggingIn || (!user && !demoAttemptedRef.current)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--background)] px-4">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-6 py-5 text-sm font-medium text-[var(--muted-foreground)] shadow-sm">
          Starting Family Caregiver Demo (FAMILY)...
        </div>
      </div>
    );
  }

  return (
    <ProtectedRoute>
      <AppShell>
        <div className="space-y-10">
          {/* Header Row */}
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-3">
                <h1 className="text-2xl font-bold tracking-tight text-[var(--foreground)] sm:text-3xl">
                  Real-Time Caregiver Dashboard
                </h1>
                <Badge variant={wsState === "connected" ? "success" : "outline"}>
                  <Radio className="h-3 w-3" aria-hidden="true" />
                  {wsState === "connected"
                    ? "Live Connected"
                    : wsState === "reconnecting"
                    ? "Reconnecting..."
                    : "Offline"}
                </Badge>
              </div>
              <p className="mt-1 text-sm text-[var(--muted-foreground)]">
                Live monitoring, check-in history, emergency control room, and safety analytics (Asia/Kolkata).
                {user && (
                  <span className="ml-2 font-semibold text-[var(--foreground)]">
                    · Account Role: {user.role === "ADMIN" ? "Coordinator (ADMIN)" : "Family Caregiver (FAMILY)"}
                  </span>
                )}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              {user?.role === "ADMIN" && (
                <Button
                  variant={includeAll ? "default" : "outline"}
                  size="sm"
                  onClick={() => setIncludeAll((prev) => !prev)}
                >
                  {includeAll ? "Showing All Families" : "Show All Families"}
                </Button>
              )}
              <Button
                variant="outline"
                size="sm"
                onClick={handleSeedDemo}
                disabled={seeding}
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                {seeding ? "Seeding..." : "Seed Demo Records"}
              </Button>
              <Link href="/saathi/voice">
                <Button variant="outline" size="sm">
                  <Mic className="h-4 w-4" aria-hidden="true" />
                  Voice Agent
                </Button>
              </Link>
              <Link href="/saathi/profiles/new">
                <Button size="sm">
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  Add Elderly Profile
                </Button>
              </Link>
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-xl border border-bad-line bg-bad-fill px-4 py-3 text-sm text-bad-text"
            >
              {error}
            </div>
          )}

          {/* 1. OVERVIEW */}
          <section aria-labelledby="overview-heading" className="space-y-4">
            <h2
              id="overview-heading"
              className="text-lg font-bold text-[var(--foreground)]"
            >
              1. Overview
            </h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Total Elderly Profiles
                  </CardDescription>
                  <Users className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {loading ? "—" : summary?.metrics.total_profiles ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    {summary?.metrics.people_monitored ?? 0} active
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Today&apos;s Check-ins
                  </CardDescription>
                  <CalendarClock className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {loading ? "—" : summary?.metrics.todays_checkins ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Scheduled today
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Active SOS Incidents
                  </CardDescription>
                  <AlertTriangle className="h-4 w-4 text-warn-text" aria-hidden="true" />
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {loading ? "—" : summary?.metrics.active_emergency_incidents ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Unresolved alerts
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Successful Check-ins
                  </CardDescription>
                  <CheckCircle2 className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {loading ? "—" : summary?.metrics.successful_checkins ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Recorded as SAFE
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Pending Acknowledgements
                  </CardDescription>
                  <ShieldAlert className="h-4 w-4 text-bad-text" aria-hidden="true" />
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {loading ? "—" : summary?.metrics.pending_acknowledgements ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Awaiting caregiver ack
                  </p>
                </CardContent>
              </Card>
            </div>
          </section>

          {/* 4. EMERGENCY CONTROL ROOM (Elevated when active, always visible) */}
          <section aria-labelledby="control-room-heading" className="space-y-4">
            <div className="flex items-center justify-between">
              <h2
                id="control-room-heading"
                className="text-lg font-bold text-[var(--foreground)]"
              >
                2. Emergency Control Room
              </h2>
              <Badge variant={summary && summary.active_incidents.length > 0 ? "warning" : "default"}>
                {summary?.active_incidents.length ?? 0} live incidents
              </Badge>
            </div>

            {loading ? (
              <Card>
                <CardContent className="py-8 text-center text-sm text-[var(--muted-foreground)]">
                  Loading emergency control room...
                </CardContent>
              </Card>
            ) : !summary || summary.active_incidents.length === 0 ? (
              <Card>
                <CardContent className="py-8 text-center text-sm text-[var(--muted-foreground)]">
                  No active emergency incidents. All monitored elders are clear.
                </CardContent>
              </Card>
            ) : (
              <div className="space-y-4">
                {summary.active_incidents.map((inc) => (
                  <Card
                    key={inc.incident_id}
                    className="bg-warn-fill"
                  >
                    <CardHeader className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <CardTitle>{inc.profile_name}</CardTitle>
                          <Badge variant="warning">{inc.severity}</Badge>
                          <Badge variant="navy">{inc.state}</Badge>
                          <Badge variant="outline">{inc.trigger_type}</Badge>
                        </div>
                        <CardDescription>
                          ID: <code className="text-xs">{inc.incident_id}</code> · Reason:{" "}
                          {inc.reason} · Triggered {formatIST(inc.created_at)}
                        </CardDescription>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        {inc.state !== "ACKNOWLEDGED" && (
                          <>
                            <Button
                              size="sm"
                              onClick={() =>
                                void handleIncidentAction("ack", inc.incident_id)
                              }
                            >
                              Acknowledge
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                void handleIncidentAction("escalate", inc.incident_id)
                              }
                            >
                              Escalate Next
                            </Button>
                          </>
                        )}
                        {inc.state === "ACKNOWLEDGED" && (
                          <Button
                            size="sm"
                            onClick={() =>
                              void handleIncidentAction("resolve", inc.incident_id)
                            }
                          >
                            Resolve
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            void handleIncidentAction("cancel", inc.incident_id)
                          }
                        >
                          Cancel
                        </Button>
                      </div>
                    </CardHeader>

                    <CardContent className="grid gap-4 md:grid-cols-3">
                      <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                        <p className="font-bold text-[var(--foreground)]">
                          Contact Attempts ({inc.contact_attempts.length})
                        </p>
                        {inc.contact_attempts.length === 0 ? (
                          <p className="text-[var(--muted-foreground)]">
                            No attempts recorded.
                          </p>
                        ) : (
                          <ul className="space-y-1.5">
                            {inc.contact_attempts.map((att) => (
                              <li key={att.attempt_number}>
                                #{att.attempt_number} P{att.priority}:{" "}
                                <strong>{att.contact_name}</strong> ({att.contact_phone}) —{" "}
                                {att.call_status} · {att.messaging_channel}{" "}
                                {att.messaging_delivered ? "✓" : "✗"}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>

                      <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                        <p className="font-bold text-[var(--foreground)]">
                          Acknowledgement &amp; Resolution
                        </p>
                        <p>
                          Escalation step:{" "}
                          <strong>
                            {inc.current_contact_index + 1} /{" "}
                            {Math.max(inc.total_approved_contacts, 1)}
                          </strong>
                        </p>
                        <p>
                          Acknowledged:{" "}
                          {inc.acknowledged_at
                            ? `${inc.acknowledged_by} (${formatIST(inc.acknowledged_at)})`
                            : "Pending"}
                        </p>
                        <p>
                          Resolved:{" "}
                          {inc.resolved_at
                            ? `${inc.resolved_by} (${formatIST(inc.resolved_at)})`
                            : "Not resolved"}
                        </p>
                      </div>

                      <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                        <p className="font-bold text-[var(--foreground)]">
                          Incident Timeline
                        </p>
                        <ul className="space-y-1.5">
                          {inc.timeline.map((ev) => (
                            <li key={ev.event_id}>
                              <span className="font-semibold">{ev.state}</span>:{" "}
                              {ev.detail}{" "}
                              <span className="text-[var(--muted-foreground)]">
                                ({formatIST(ev.timestamp)})
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </section>

          {/* 3. PEOPLE */}
          <section aria-labelledby="profiles-heading" className="space-y-4">
            <div className="flex items-center justify-between">
              <h2
                id="profiles-heading"
                className="text-lg font-bold text-[var(--foreground)]"
              >
                3. People
              </h2>
              <span className="text-xs font-medium text-[var(--muted-foreground)]">
                {summary?.profile_cards.length ?? 0} profiles
              </span>
            </div>

            {loading ? (
              <Card>
                <CardContent className="py-8 text-center text-sm text-[var(--muted-foreground)]">
                  Loading persisted profiles...
                </CardContent>
              </Card>
            ) : summary && summary.profile_cards.length === 0 ? (
              <Card>
                <CardContent className="flex flex-col items-center justify-center gap-4 py-10 text-center">
                  <p className="max-w-md text-sm text-[var(--muted-foreground)]">
                    No elderly profiles yet. Add your first family member or load demo records.
                  </p>
                  <div className="flex flex-wrap gap-3">
                    <Link href="/saathi/profiles/new">
                      <Button>Add Elderly Profile</Button>
                    </Link>
                    <Button variant="outline" onClick={handleSeedDemo} disabled={seeding}>
                      Seed Demo Records
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <div className="grid gap-5 md:grid-cols-2">
                {summary?.profile_cards.map((card) => {
                  const p = card.profile;
                  return (
                    <Card key={p.profile_id} className="flex flex-col justify-between">
                      <CardHeader className="space-y-2">
                        <div className="flex flex-wrap items-start justify-between gap-2">
                          <div>
                            <CardTitle className="flex items-center gap-2">
                              {p.name}
                              {p.is_demo && (
                                <Badge variant="warning">Demo Seed</Badge>
                              )}
                            </CardTitle>
                            <CardDescription className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                              <span>{p.preferred_language === "hi" ? "Hindi" : "English"}</span>
                              <span>·</span>
                              <span>{p.timezone}</span>
                              {p.location && (
                                <>
                                  <span>·</span>
                                  <span className="inline-flex items-center gap-1">
                                    <MapPin className="h-3 w-3" aria-hidden="true" />
                                    {p.location}
                                  </span>
                                </>
                              )}
                            </CardDescription>
                          </div>

                          <div className="flex flex-wrap gap-1.5">
                            <Badge variant={outcomeVariant(card.current_safety_status)}>
                              Status: {card.current_safety_status}
                            </Badge>
                            <Badge variant={p.status === "active" ? "navy" : "outline"}>
                              {p.status}
                            </Badge>
                          </div>
                        </div>
                      </CardHeader>

                      <CardContent className="space-y-4">
                        <div className="grid gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3.5 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[var(--muted-foreground)]">
                              Last Check-in
                            </span>
                            <span className="font-semibold">
                              {card.last_checkin_at
                                ? `${card.last_checkin_outcome} · ${formatIST(
                                    card.last_checkin_at
                                  )}`
                                : "No check-ins yet"}
                            </span>
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[var(--muted-foreground)]">
                              Next Scheduled Check-in
                            </span>
                            <span className="font-semibold">
                              {card.next_scheduled_checkin || "Disabled"}
                            </span>
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[var(--muted-foreground)]">
                              Primary Contact
                            </span>
                            <span className="inline-flex items-center gap-1 font-semibold">
                              <Phone className="h-3 w-3 text-[var(--accent)]" aria-hidden="true" />
                              {card.primary_contact_name
                                ? `${card.primary_contact_name} (${card.primary_contact_phone})`
                                : "Not configured"}
                            </span>
                          </div>
                        </div>

                        <div className="flex flex-wrap justify-end gap-2">
                          <Link href={`/saathi/voice?profileId=${p.profile_id}`}>
                            <Button variant="outline" size="sm">
                              <Mic className="h-3.5 w-3.5" aria-hidden="true" />
                              Talk to Saathi
                            </Button>
                          </Link>
                          <Link href={`/saathi/profiles/${p.profile_id}`}>
                            <Button variant="outline" size="sm">
                              Manage Profile &amp; Check-ins
                            </Button>
                          </Link>
                        </div>
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </section>

          {/* 4. CHECK-IN HISTORY */}
          <section aria-labelledby="history-heading" className="space-y-4">
            <h2
              id="history-heading"
              className="text-lg font-bold text-[var(--foreground)]"
            >
              4. Check-in History
            </h2>
            <Card>
              <CardContent className="pt-6">
                {loading ? (
                  <p className="text-sm text-[var(--muted-foreground)]">
                    Loading check-in history...
                  </p>
                ) : !summary || summary.recent_checkins.length === 0 ? (
                  <p className="text-sm text-[var(--muted-foreground)]">
                    No check-in sessions recorded yet.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs sm:text-sm">
                      <thead className="border-b border-[var(--border)] text-xs uppercase text-[var(--muted-foreground)]">
                        <tr>
                          <th className="py-2.5 pr-4">Date &amp; Time (IST)</th>
                          <th className="py-2.5 pr-4">Elder</th>
                          <th className="py-2.5 pr-4">Call Result</th>
                          <th className="py-2.5 pr-4">Intent</th>
                          <th className="py-2.5 pr-4">Summary</th>
                          <th className="py-2.5">Provider Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--border)]">
                        {summary.recent_checkins.map((sess) => (
                          <tr key={sess.session_id}>
                            <td className="whitespace-nowrap py-3 pr-4 text-xs text-[var(--muted-foreground)]">
                              {formatIST(sess.created_at)}
                            </td>
                            <td className="py-3 pr-4 font-semibold">
                              <Link
                                href={`/saathi/profiles/${sess.profile_id}`}
                                className="hover:underline"
                              >
                                {sess.profile_name}
                              </Link>
                            </td>
                            <td className="py-3 pr-4">
                              {sess.call_status || sess.status}
                            </td>
                            <td className="py-3 pr-4">
                              <Badge variant={outcomeVariant(sess.outcome)}>
                                {sess.outcome || "PENDING"}
                              </Badge>
                            </td>
                            <td className="max-w-xs py-3 pr-4 text-xs text-[var(--muted-foreground)]">
                              {sess.transcript_summary || "—"}
                            </td>
                            <td className="py-3 text-xs">
                              {sess.provider_name} · {sess.status}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </section>

          {/* 5. ANALYTICS */}
          <section aria-labelledby="analytics-heading" className="space-y-4">
            <h2
              id="analytics-heading"
              className="flex items-center gap-2 text-lg font-bold text-[var(--foreground)]"
            >
              <BarChart3 className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
              5. Analytics &amp; Incident History
            </h2>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Check-in Completion Rate
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {summary ? `${summary.analytics.completion_rate_percent}%` : "—"}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    {summary?.analytics.completed_checkins ?? 0} of{" "}
                    {summary?.analytics.total_checkins ?? 0} check-ins
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Missed Check-ins
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {summary?.analytics.missed_checkins ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    NO_RESPONSE outcomes
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Avg Acknowledgement Time
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {summary?.analytics.average_acknowledgement_seconds != null
                      ? `${summary.analytics.average_acknowledgement_seconds}s`
                      : "N/A"}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Across acknowledged incidents
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardDescription className="text-xs font-semibold">
                    Total Emergency Incidents
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <p className="font-heading text-2xl font-bold">
                    {summary?.analytics.total_emergency_incidents ?? 0}
                  </p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Persisted incident records
                  </p>
                </CardContent>
              </Card>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Clock className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                    Emergency Incident History
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {!summary || summary.incident_history.length === 0 ? (
                    <p className="text-sm text-[var(--muted-foreground)]">
                      No emergency incidents recorded.
                    </p>
                  ) : (
                    <ul className="space-y-2.5 text-xs">
                      {summary.incident_history.map((inc) => (
                        <li
                          key={inc.incident_id}
                          className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border)] px-3.5 py-2.5"
                        >
                          <div>
                            <p className="font-semibold text-[var(--foreground)]">
                              {inc.profile_name} · {inc.trigger_type}
                            </p>
                            <p className="text-[var(--muted-foreground)]">
                              {formatIST(inc.created_at)} · {inc.reason}
                            </p>
                          </div>
                          <Badge variant={outcomeVariant(inc.state)}>
                            {inc.state}
                          </Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Activity className="h-4 w-4 text-[var(--accent)]" aria-hidden="true" />
                    Recent Audit Activity
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {!summary || summary.recent_activity.length === 0 ? (
                    <p className="text-sm text-[var(--muted-foreground)]">
                      No audit activity recorded yet.
                    </p>
                  ) : (
                    <ul className="space-y-2 text-xs">
                      {summary.recent_activity.map((act) => (
                        <li
                          key={act.activity_id}
                          className="flex items-start justify-between gap-2 rounded-xl border border-[var(--border)] px-3.5 py-2.5"
                        >
                          <div>
                            <p className="font-medium text-[var(--foreground)]">
                              {act.description}
                            </p>
                            <p className="text-[var(--muted-foreground)]">
                              {formatIST(act.created_at)}
                            </p>
                          </div>
                          {act.is_demo && <Badge variant="warning">Demo</Badge>}
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>
          </section>
        </div>
      </AppShell>
    </ProtectedRoute>
  );
}
