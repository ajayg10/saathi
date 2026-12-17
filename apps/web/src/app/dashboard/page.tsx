"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Clock,
  MapPin,
  Phone,
  Plus,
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
  formatIST,
  resolveIncident,
  seedDemoData,
  type CheckinOutcome,
  type DashboardSummary,
} from "@/lib/api";

function outcomeVariant(outcome?: CheckinOutcome | null) {
  if (outcome === "SAFE") return "default" as const;
  if (outcome === "NEEDS_ASSISTANCE" || outcome === "NO_RESPONSE" || outcome === "EMERGENCY") {
    return "warning" as const;
  }
  return "navy" as const;
}
import { useAuth } from "@/lib/auth";

export default function DashboardPage() {
  const { token, user } = useAuth();
  const [summary, setSummary] = React.useState<DashboardSummary | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [seeding, setSeeding] = React.useState(false);
  const [includeAll, setIncludeAll] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const loadDashboard = React.useCallback(async () => {
    if (!token) return;
    setLoading(true);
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
    void loadDashboard();
  }, [loadDashboard]);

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

  return (
    <ProtectedRoute>
      <AppShell>
        <div className="space-y-8">
          {/* Header Row */}
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-[var(--foreground)] sm:text-3xl">
                Caregiver Dashboard
              </h1>
              <p className="mt-1 text-sm text-[var(--muted-foreground)]">
                Monitor elderly profiles, emergency contacts, and scheduled daily check-ins.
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
              <Link href="/profiles/new">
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
              className="rounded-xl border border-[#E5B8B0] bg-[#FDF2F0] px-4 py-3 text-sm text-[#8B2618]"
            >
              {error}
            </div>
          )}

          {/* KPI Metrics */}
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="font-semibold">
                  People Monitored
                </CardDescription>
                <Users className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold text-[var(--foreground)]">
                  {loading ? "—" : summary?.metrics.people_monitored ?? 0}
                </p>
                <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                  Active elderly profiles
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="font-semibold">
                  Today&apos;s Check-ins
                </CardDescription>
                <CalendarClock
                  className="h-5 w-5 text-[var(--accent)]"
                  aria-hidden="true"
                />
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold text-[var(--foreground)]">
                  {loading ? "—" : summary?.metrics.todays_checkins ?? 0}
                </p>
                <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                  Scheduled for today across active profiles
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription className="font-semibold">
                  Active Emergency Incidents
                </CardDescription>
                <AlertTriangle
                  className="h-5 w-5 text-[#8A5A14]"
                  aria-hidden="true"
                />
              </CardHeader>
              <CardContent>
                <p className="text-3xl font-bold text-[var(--foreground)]">
                  {loading ? "—" : summary?.metrics.active_emergency_incidents ?? 0}
                </p>
                <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                  {(summary?.metrics.active_emergency_incidents ?? 0) > 0
                    ? "Immediate caregiver attention required"
                    : "All monitored elders currently clear"}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Active Emergency Incidents */}
          {summary && summary.active_incidents.length > 0 && (
            <section aria-labelledby="incidents-heading" className="space-y-4">
              <h2
                id="incidents-heading"
                className="text-xl font-bold text-[#8B2618]"
              >
                Active Emergency Incidents
              </h2>
              <div className="space-y-4">
                {summary.active_incidents.map((inc) => (
                  <Card
                    key={inc.incident_id}
                    className="border-[#E5B8B0] bg-[#FDF8F7]"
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
                          Reason: {inc.reason} · Triggered {formatIST(inc.created_at)}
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
                                void handleIncidentAction(
                                  "escalate",
                                  inc.incident_id
                                )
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
                              void handleIncidentAction(
                                "resolve",
                                inc.incident_id
                              )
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

                    <CardContent className="grid gap-4 md:grid-cols-2">
                      <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5 text-xs">
                        <p className="font-bold text-[var(--foreground)]">
                          Contact Attempts ({inc.contact_attempts.length})
                        </p>
                        {inc.contact_attempts.length === 0 ? (
                          <p className="text-[var(--muted-foreground)]">
                            No contact attempts recorded.
                          </p>
                        ) : (
                          <ul className="space-y-1.5">
                            {inc.contact_attempts.map((att) => (
                              <li key={att.attempt_number}>
                                #{att.attempt_number} Priority {att.priority}:{" "}
                                <strong>{att.contact_name}</strong> ({att.contact_phone}) —{" "}
                                Call: {att.call_status} · Msg: {att.messaging_channel}{" "}
                                {att.messaging_delivered ? "✓" : "✗"}
                                {att.error ? ` (${att.error})` : ""}
                              </li>
                            ))}
                          </ul>
                        )}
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
            </section>
          )}

          {/* Elderly Profile Cards */}
          <section aria-labelledby="profiles-heading" className="space-y-4">
            <div className="flex items-center justify-between">
              <h2
                id="profiles-heading"
                className="text-xl font-bold text-[var(--foreground)]"
              >
                Elderly Profiles
              </h2>
              <span className="text-xs font-medium text-[var(--muted-foreground)]">
                {summary?.profile_cards.length ?? 0} total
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
                <CardContent className="flex flex-col items-center justify-center gap-4 py-12 text-center">
                  <p className="max-w-md text-sm text-[var(--muted-foreground)]">
                    No elderly profiles yet. Add your first family member or load clearly-marked demo records to explore the dashboard.
                  </p>
                  <div className="flex flex-wrap gap-3">
                    <Link href="/profiles/new">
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
                            <CardDescription className="mt-1 flex flex-wrap items-center gap-3 text-xs">
                              <span>
                                Language:{" "}
                                <strong>
                                  {p.preferred_language === "hi" ? "Hindi" : "English"}
                                </strong>
                              </span>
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
                            <Badge
                              variant={
                                p.status === "active" ? "default" : "outline"
                              }
                            >
                              {p.status === "active" ? "Active" : "Inactive"}
                            </Badge>
                            <Badge
                              variant={
                                p.consent_status === "granted"
                                  ? "navy"
                                  : "warning"
                              }
                            >
                              Consent: {p.consent_status}
                            </Badge>
                          </div>
                        </div>
                      </CardHeader>

                      <CardContent className="space-y-4">
                        <div className="grid gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3.5 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-[var(--muted-foreground)]">
                              Primary Contact
                            </span>
                            {card.primary_contact_name ? (
                              <span className="inline-flex items-center gap-1.5 font-semibold text-[var(--foreground)]">
                                <Phone className="h-3 w-3 text-[var(--accent)]" aria-hidden="true" />
                                {card.primary_contact_name} ({card.primary_contact_phone})
                              </span>
                            ) : (
                              <span className="text-[var(--muted-foreground)]">
                                Not configured ({card.contacts_count} total)
                              </span>
                            )}
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-medium text-[var(--muted-foreground)]">
                              Scheduled Check-ins
                            </span>
                            <span className="font-semibold text-[var(--foreground)]">
                              {card.checkin_enabled
                                ? `${card.preferred_times.join(", ")} (${
                                    card.checkin_language === "hi" ? "Hindi" : "English"
                                  })`
                                : "Disabled"}
                            </span>
                          </div>
                        </div>

                        <div className="flex justify-end">
                          <Link href={`/profiles/${p.profile_id}`}>
                            <Button variant="outline" size="sm">
                              Manage Profile &amp; Contacts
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

          {/* Upcoming Check-ins & Recent Activity */}
          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Clock className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
                  Upcoming Check-ins (Today)
                </CardTitle>
                <CardDescription>
                  Derived from enabled check-in schedules matching today.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {!summary || summary.upcoming_checkins.length === 0 ? (
                  <p className="text-sm text-[var(--muted-foreground)]">
                    No check-ins scheduled for today.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {summary.upcoming_checkins.map((item, idx) => (
                      <li
                        key={`${item.profile_id}-${item.scheduled_time}-${idx}`}
                        className="flex items-center justify-between rounded-xl border border-[var(--border)] px-4 py-3 text-sm"
                      >
                        <div>
                          <p className="font-semibold text-[var(--foreground)]">
                            {item.profile_name}
                          </p>
                          <p className="text-xs text-[var(--muted-foreground)]">
                            {item.language === "hi" ? "Hindi" : "English"} ·{" "}
                            {item.timezone}
                          </p>
                        </div>
                        <Badge>{item.scheduled_time}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <CheckCircle2
                    className="h-5 w-5 text-[var(--accent)]"
                    aria-hidden="true"
                  />
                  Recent Activity
                </CardTitle>
                <CardDescription>
                  Persisted updates to profiles, contacts, and check-in preferences.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {!summary || summary.recent_activity.length === 0 ? (
                  <p className="text-sm text-[var(--muted-foreground)]">
                    No recent activity recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {summary.recent_activity.map((act) => (
                      <li
                        key={act.activity_id}
                        className="flex items-start justify-between gap-3 rounded-xl border border-[var(--border)] px-4 py-3 text-sm"
                      >
                        <div className="space-y-0.5">
                          <p className="font-medium text-[var(--foreground)]">
                            {act.description}
                          </p>
                          <p className="text-xs text-[var(--muted-foreground)]">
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

          {/* Recent Check-in Outcomes */}
          <Card>
            <CardHeader>
              <CardTitle>Recent Check-in Outcomes</CardTitle>
              <CardDescription>
                Live results from scheduled EventBridge and manual check-in workflows (times shown in Asia/Kolkata).
              </CardDescription>
            </CardHeader>
            <CardContent>
              {!summary || summary.recent_checkins.length === 0 ? (
                <p className="text-sm text-[var(--muted-foreground)]">
                  No check-in sessions executed yet. Open a profile to start a manual check-in or enable a schedule.
                </p>
              ) : (
                <ul className="space-y-2.5">
                  {summary.recent_checkins.map((sess) => (
                    <li
                      key={sess.session_id}
                      className="flex flex-col justify-between gap-2 rounded-xl border border-[var(--border)] px-4 py-3 text-sm sm:flex-row sm:items-center"
                    >
                      <div className="space-y-0.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <Link
                            href={`/profiles/${sess.profile_id}`}
                            className="font-semibold text-[var(--foreground)] hover:underline"
                          >
                            {sess.profile_name}
                          </Link>
                          <Badge variant="outline">{sess.trigger_type}</Badge>
                          <Badge variant={outcomeVariant(sess.outcome)}>
                            {sess.outcome || sess.status}
                          </Badge>
                        </div>
                        <p className="text-xs text-[var(--muted-foreground)]">
                          {formatIST(sess.created_at)} · Attempt {sess.attempt}/{sess.max_retries + 1}
                          {sess.transcript_summary ? ` · ${sess.transcript_summary}` : ""}
                        </p>
                      </div>
                      <Link href={`/profiles/${sess.profile_id}`}>
                        <Button variant="outline" size="sm">
                          Inspect
                        </Button>
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </div>
      </AppShell>
    </ProtectedRoute>
  );
}
