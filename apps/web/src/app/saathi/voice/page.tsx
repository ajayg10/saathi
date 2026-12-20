"use client";

import * as React from "react";
import Link from "next/link";
import { Mic, ArrowRight } from "lucide-react";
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
  fetchDashboardSummary,
  seedDemoData,
  type ElderlyProfile,
  type PreferredLanguage,
} from "@/features/saathi/api";
import { VoiceCheckin } from "@/features/saathi/voice-checkin";
import { useAuth } from "@/lib/auth";

function VoiceAgentContent({ token }: { token: string }) {
  const [profiles, setProfiles] = React.useState<ElderlyProfile[]>([]);
  const [selectedId, setSelectedId] = React.useState<string>("");
  const [language, setLanguage] = React.useState<PreferredLanguage>("hi");
  const [loading, setLoading] = React.useState(true);
  const [seeding, setSeeding] = React.useState(false);
  const [completedMsg, setCompletedMsg] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  const loadProfiles = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const dash = await fetchDashboardSummary(token);
      const list = dash.profile_cards.map((c) => c.profile);
      setProfiles(list);

      const urlPid =
        typeof window !== "undefined"
          ? new URLSearchParams(window.location.search).get("profileId")
          : null;
      const chosen =
        (urlPid && list.find((p) => p.profile_id === urlPid)) ||
        list.find((p) => p.status === "active") ||
        list[0];
      if (chosen) {
        setSelectedId(chosen.profile_id);
        setLanguage(chosen.preferred_language);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load profiles.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  React.useEffect(() => {
    void loadProfiles();
  }, [loadProfiles]);

  const handleSeedDemo = async () => {
    setSeeding(true);
    setError(null);
    try {
      await seedDemoData(token);
      await loadProfiles();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to seed demo profile.");
    } finally {
      setSeeding(false);
    }
  };

  const selectedProfile = profiles.find((p) => p.profile_id === selectedId);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-[var(--foreground)] sm:text-3xl">
              Saathi Voice Agent
            </h1>
            <Badge>Hindi &amp; English AI</Badge>
          </div>
          <p className="mt-1 text-sm text-[var(--muted-foreground)]">
            Speak or type directly with Saathi. Outcomes are analyzed by Amazon Bedrock Nova and saved to the Caregiver Dashboard.
          </p>
        </div>
        <Link href="/saathi/dashboard">
          <Button variant="outline" size="sm">
            View Dashboard
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </Link>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-bad-line bg-bad-fill px-4 py-3 text-sm text-bad-text"
        >
          {error}
        </div>
      )}

      {completedMsg && (
        <div
          role="status"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--accent-soft)] px-4 py-3 text-sm font-medium text-[var(--accent-strong)]"
        >
          <span>{completedMsg}</span>
          <Link href="/saathi/dashboard" className="underline">
            See outcome on Dashboard →
          </Link>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Mic className="h-5 w-5 text-[var(--accent)]" aria-hidden="true" />
            Interactive Voice Check-in
          </CardTitle>
          <CardDescription>
            Choose an elderly profile and language, then click &ldquo;Simulate check-in&rdquo; to talk with Saathi.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {loading ? (
            <p className="text-sm text-[var(--muted-foreground)]">
              Loading elderly profiles...
            </p>
          ) : profiles.length === 0 ? (
            <div className="space-y-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-5 text-center">
              <p className="text-sm text-[var(--muted-foreground)]">
                No elderly profiles found yet. Load a demo profile to try the Voice Agent right away.
              </p>
              <Button type="button" onClick={handleSeedDemo} disabled={seeding}>
                {seeding ? "Creating Demo Profile..." : "Load Demo Elder Profile"}
              </Button>
            </div>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor="voice-profile"
                    className="block text-xs font-semibold uppercase tracking-wider text-[var(--muted-foreground)]"
                  >
                    Elderly Profile
                  </label>
                  <select
                    id="voice-profile"
                    value={selectedId}
                    onChange={(e) => {
                      const next = profiles.find((p) => p.profile_id === e.target.value);
                      setSelectedId(e.target.value);
                      if (next) setLanguage(next.preferred_language);
                    }}
                    className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm font-medium"
                  >
                    {profiles.map((p) => (
                      <option key={p.profile_id} value={p.profile_id}>
                        {p.name} ({p.status})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="voice-lang"
                    className="block text-xs font-semibold uppercase tracking-wider text-[var(--muted-foreground)]"
                  >
                    Conversation Language
                  </label>
                  <select
                    id="voice-lang"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as PreferredLanguage)}
                    className="h-10 w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm font-medium"
                  >
                    <option value="hi">Hindi (हिन्दी)</option>
                    <option value="en">English</option>
                  </select>
                </div>
              </div>

              {selectedProfile && (
                <VoiceCheckin
                  key={`${selectedProfile.profile_id}-${language}`}
                  token={token}
                  profileId={selectedProfile.profile_id}
                  language={language}
                  coldNight={false}
                  onFinished={() =>
                    setCompletedMsg(
                      `Check-in completed for ${selectedProfile.name} and persisted to DynamoDB.`
                    )
                  }
                />
              )}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function VoiceAgentPage() {
  const { token, user, loading, login } = useAuth();
  const [autoLoggingIn, setAutoLoggingIn] = React.useState(false);
  const attemptedRef = React.useRef(false);

  React.useEffect(() => {
    if (!loading && !user && !attemptedRef.current) {
      attemptedRef.current = true;
      setAutoLoggingIn(true);
      void login("demo-family@saathi.demo", "SaathiDemo@123")
        .catch(() => {})
        .finally(() => setAutoLoggingIn(false));
    }
  }, [loading, user, login]);

  if (loading || autoLoggingIn || (!user && !attemptedRef.current)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--background)] px-4">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-6 py-5 text-sm font-medium text-[var(--muted-foreground)] shadow-sm">
          Starting Saathi Voice Agent (Family Demo)...
        </div>
      </div>
    );
  }

  return (
    <ProtectedRoute>
      <AppShell>{token && <VoiceAgentContent token={token} />}</AppShell>
    </ProtectedRoute>
  );
}
