"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { ProtectedRoute } from "@/components/protected-route";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";
import { getDashboardWebSocketUrl } from "@/lib/http";
import {
  caseAction, demoReset, demoSeed, getCase, listCases, listShelters, listVans,
  type AasraCase, type CaseDetail, type Shelter, type Van,
} from "@/features/aasra/api";
import { Countdown, STATUS_LABEL, SimulatedTag, usePolling } from "@/features/aasra/ui";

const AasraMap = dynamic(() => import("@/features/aasra/map"), { ssr: false });

function ControlRoom({ token }: { token: string }) {
  const [cases, setCases] = React.useState<AasraCase[]>([]);
  const [shelters, setShelters] = React.useState<Shelter[]>([]);
  const [vans, setVans] = React.useState<Van[]>([]);
  const [demoMode, setDemoMode] = React.useState(false);
  const [selected, setSelected] = React.useState<string | null>(null);
  const [detail, setDetail] = React.useState<CaseDetail | null>(null);
  const [wsLive, setWsLive] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [overrideShelter, setOverrideShelter] = React.useState("");
  const [closeNote, setCloseNote] = React.useState("");

  const refresh = React.useCallback(async () => {
    try {
      const [c, s, v] = await Promise.all([listCases(token), listShelters(token), listVans(token)]);
      setCases(c);
      setShelters(s);
      setVans(v.vans);
      setDemoMode(v.demo_mode);
      if (selected) setDetail(await getCase(token, selected));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load the control room.");
    }
  }, [token, selected]);

  const refreshRef = React.useRef(refresh);
  refreshRef.current = refresh;

  React.useEffect(() => {
    void refreshRef.current();
  }, [selected]);

  React.useEffect(() => {
    const ws = new WebSocket(getDashboardWebSocketUrl(token));
    ws.onopen = () => setWsLive(true);
    ws.onclose = () => setWsLive(false);
    ws.onmessage = (msg) => {
      if (JSON.parse(msg.data).event_type === "AASRA_CASE_UPDATED") void refreshRef.current();
    };
    return () => ws.close();
  }, [token]);

  usePolling(() => void refreshRef.current(), 5000, !wsLive);

  const act = async (body: Parameters<typeof caseAction>[2]) => {
    if (!selected) return;
    setError(null);
    try {
      await caseAction(token, selected, body);
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    }
  };

  const demo = async (fn: (t: string) => Promise<unknown>) => {
    setSelected(null);
    setDetail(null);
    await fn(token);
    await refresh();
  };

  const points = [
    ...shelters.map((s) => ({ id: `s-${s.shelter_id}`, kind: "shelter" as const, lat: s.lat, lon: s.lon, label: `${s.name}: ${s.available} free` })),
    ...vans.map((v) => ({ id: `v-${v.van_id}`, kind: "van" as const, lat: v.lat, lon: v.lon, label: `${v.name} (${v.status})` })),
    ...cases.map((c) => ({ id: c.case_id, kind: "case" as const, lat: c.lat, lon: c.lon, label: `P${c.priority} ${STATUS_LABEL[c.status]}`, selected: c.case_id === selected })),
  ];

  return (
    <main id="main-content" className="mx-auto max-w-7xl space-y-4 px-4 py-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Aasra control room</h1>
          <p className="text-sm text-[var(--muted-foreground)]">
            Demo Account: <strong>Coordinator (ADMIN)</strong> — auto-signed in (no login required).{" "}
            <Link href="/saathi/dashboard" className="underline">
              Open Family Demo (FAMILY)
            </Link>
          </p>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <span>{wsLive ? "Live updates" : "Polling every 5 s"}</span>
          <Link href="/aasra/shelters" className="font-semibold text-blue underline">Shelter capacity</Link>
        </div>
      </header>
      {error && <p role="alert" className="font-semibold text-bad-text">{error}</p>}

      <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
        <section aria-label="Case queue" className="space-y-2">
          <h2 className="font-semibold">Queue ({cases.length})</h2>
          {cases.length === 0 && <p className="text-sm text-[var(--muted-foreground)]">No active cases.</p>}
          {cases.map((c) => (
            <button
              key={c.case_id}
              type="button"
              onClick={() => setSelected(c.case_id)}
              className={`block w-full rounded-lg border p-3 text-left text-sm focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky ${c.case_id === selected ? "border-[var(--accent)] bg-[var(--accent-soft)]" : "border-[var(--border)] bg-[var(--surface)]"}`}
            >
              <span className="flex items-center justify-between gap-2">
                <span className="font-bold">P{c.priority} · {STATUS_LABEL[c.status]}</span>
                <Countdown deadline={c.deadline_at} />
              </span>
              <span className="block text-[var(--muted-foreground)]">{c.summary_en ?? "Awaiting triage"}</span>
              <span className="block text-xs">Attempt {c.attempt}{c.van_id ? ` · Van ${c.van_id}` : ""}{c.simulated ? " · simulated" : ""}</span>
            </button>
          ))}
        </section>

        <section className="space-y-4">
          <AasraMap points={points} onSelect={(id) => cases.some((c) => c.case_id === id) && setSelected(id)} className="h-64 sm:h-80 lg:h-96" />
          <p className="text-xs text-[var(--muted-foreground)]">Red: cases · Blue: shelters (simulated) · Navy: vans (simulated)</p>

          {detail && (
            <section aria-label="Case details" className="space-y-3 rounded-2xl border-[1.6px] border-navy bg-white p-4 shadow-panel">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-bold">P{detail.priority} · {STATUS_LABEL[detail.status]}</h2>
                <span className="flex items-center gap-2 text-sm">
                  Triage: {detail.triage_source === "ai" ? "AI (Bedrock)" : "Rules"}
                  {detail.simulated && <SimulatedTag />}
                </span>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2 text-sm">
                  {detail.image_url && <img src={detail.image_url} alt="Blurred report photo" className="w-full rounded-lg" />}
                  {detail.note && <p>Note: {detail.note}</p>}
                  <ul className="list-disc pl-5">{detail.reasons.map((r) => <li key={r}>{r}</li>)}</ul>
                  <p>Van: {detail.van?.name ?? "none"}</p>
                  <p>Bed: {detail.shelter?.name ?? "none"}</p>
                  {detail.escalation_reason && <p className="font-semibold">Escalated: {detail.escalation_reason}</p>}
                </div>
                <ol className="max-h-72 space-y-1 overflow-y-auto text-xs">
                  {detail.events.map((e) => (
                    <li key={`${e.at}-${e.type}`}>
                      <span className="font-semibold">{new Date(e.at).toLocaleTimeString("en-IN")}</span> {e.message}
                    </li>
                  ))}
                </ol>
              </div>
              {!["SHELTERED", "NOT_FOUND", "CLOSED"].includes(detail.status) && (
              <div className="flex flex-wrap items-end gap-2 border-t border-[var(--border)] pt-3">
                <Button type="button" size="sm" onClick={() => void act({ action: "reassign" })}>Reassign</Button>
                <select
                  aria-label="Shelter to hold a bed at"
                  value={overrideShelter}
                  onChange={(e) => setOverrideShelter(e.target.value)}
                  className="h-9 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
                >
                  <option value="">Choose shelter…</option>
                  {shelters.filter((s) => s.available > 0).map((s) => (
                    <option key={s.shelter_id} value={s.shelter_id}>{s.name} ({s.type}, {s.available} free)</option>
                  ))}
                </select>
                <Button type="button" size="sm" variant="outline" disabled={!overrideShelter} onClick={() => void act({ action: "override_shelter", shelter_id: overrideShelter })}>
                  Override shelter
                </Button>
                <input
                  aria-label="Close note"
                  value={closeNote}
                  onChange={(e) => setCloseNote(e.target.value)}
                  placeholder="Close note"
                  className="h-9 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2 text-sm"
                />
                <Button type="button" size="sm" variant="outline" onClick={() => void act({ action: "close", note: closeNote || undefined })}>Close case</Button>
              </div>
              )}
            </section>
          )}
        </section>
      </div>

      {demoMode && (
        <section aria-label="Demo helper" className="space-y-2 rounded-xl border border-dashed border-[var(--accent)] p-4">
          <h2 className="font-semibold">Demo helper (simulated data)</h2>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="outline" onClick={() => void demo(demoSeed)}>Seed demo data</Button>
            <Button type="button" size="sm" variant="outline" onClick={() => void demo(demoReset)}>Reset demo</Button>
          </div>
          <ul className="grid gap-1 text-sm sm:grid-cols-2 lg:grid-cols-3">
            {vans.map((v) => (
              <li key={v.van_id}>
                <a href={`/aasra/crew/${v.crew_token}`} target="_blank" rel="noreferrer" className="text-blue underline">{v.name}</a> · {v.status}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}

export default function ControlRoomPage() {
  const { user, token, loading, login } = useAuth();
  const [autoLoggingIn, setAutoLoggingIn] = React.useState(false);
  const attemptedRef = React.useRef(false);

  React.useEffect(() => {
    if (!loading && !user && !attemptedRef.current) {
      attemptedRef.current = true;
      setAutoLoggingIn(true);
      void login("demo-admin@saathi.demo", "SaathiDemo@123")
        .catch(() => {
          // Fall back to standard ProtectedRoute login redirect if demo login is unavailable
        })
        .finally(() => {
          setAutoLoggingIn(false);
        });
    }
  }, [loading, user, login]);

  if (loading || autoLoggingIn || (!user && !attemptedRef.current)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--background)] px-4">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] px-6 py-5 text-sm font-medium text-[var(--muted-foreground)] shadow-sm">
          Starting demo session...
        </div>
      </div>
    );
  }

  return (
    <ProtectedRoute>
      {user?.role === "ADMIN" && token ? (
        <ControlRoom token={token} />
      ) : (
        <div className="mx-auto max-w-lg space-y-4 p-8">
          <p className="text-sm text-[var(--muted-foreground)]">
            You are currently signed in as <strong>{user?.role || "FAMILY"}</strong> ({user?.email}). The Aasra Control Room requires <strong>ADMIN (Coordinator)</strong> access.
          </p>
          <Button
            type="button"
            onClick={() => void login("demo-admin@saathi.demo", "SaathiDemo@123")}
          >
            Switch to Coordinator Demo (ADMIN)
          </Button>
        </div>
      )}
    </ProtectedRoute>
  );
}
