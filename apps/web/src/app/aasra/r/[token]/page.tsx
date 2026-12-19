"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { getReporterStatus, type ReporterStatus } from "@/features/aasra/api";
import { SimulatedTag, usePolling } from "@/features/aasra/ui";

const STEPS = [
  { stage: "RECEIVED", label: "Received" },
  { stage: "TEAM_ASSIGNED", label: "Team assigned" },
  { stage: "PICKED_UP", label: "Picked up" },
  { stage: "SAFE", label: "Safe at shelter" },
];
const OUTCOME_LABEL = { DECLINED: "Declined shelter", NOT_FOUND: "Person not found", CLOSED: "Closed", ESCALATED: "Escalated to a coordinator" };

export default function ReporterStatusPage() {
  const { token } = useParams<{ token: string }>();
  const [data, setData] = React.useState<ReporterStatus | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  usePolling(() => {
    getReporterStatus(token).then(setData).catch((err) => setError(err.message));
  }, 5000);

  const current = data ? STEPS.findIndex((s) => s.stage === data.stage) : -1;

  return (
    <main id="main-content" className="mx-auto max-w-lg space-y-5 px-4 py-6">
      <header className="flex items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">Your report</h1>
        {data?.simulated && <SimulatedTag />}
      </header>
      {error && <p role="alert" className="text-bad-text">{error}</p>}
      {data && (
        <>
          <ol className="space-y-2">
            {STEPS.map((step, i) => {
              const done = data.stage !== "CLOSED" && i <= current;
              return (
                <li
                  key={step.stage}
                  className={`flex items-center gap-3 rounded-lg border p-3 ${done ? "border-ok-line bg-ok-fill font-semibold text-ok-text" : "border-[var(--border)] bg-[var(--surface)] text-[var(--muted-foreground)]"}`}
                >
                  <span aria-hidden="true">{done ? "✓" : "○"}</span>
                  {step.label}
                  {i === current && data.stage !== "SAFE" && <span className="ml-auto text-xs">current</span>}
                </li>
              );
            })}
          </ol>
          {data.outcome && (
            <p className="rounded-lg border border-amber bg-warn-fill p-3 font-semibold text-warn-text">
              {OUTCOME_LABEL[data.outcome]}
            </p>
          )}
          <section className="space-y-1 rounded-2xl border-[1.6px] border-navy bg-white p-4 shadow-panel">
            <p>{data.message_en}</p>
            <p className="text-[var(--muted-foreground)]">{data.message_hi}</p>
            {data.shelter_name && <p className="font-semibold">Shelter: {data.shelter_name}</p>}
          </section>
          <p className="text-xs text-[var(--muted-foreground)]">
            Updates every 5 seconds. Last change {new Date(data.updated_at).toLocaleTimeString("en-IN")}. Keep this link to check later.
          </p>
        </>
      )}
    </main>
  );
}
