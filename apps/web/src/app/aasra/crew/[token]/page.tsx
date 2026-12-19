"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { crewRespond, getCrewJob, type CrewAction, type CrewJob } from "@/features/aasra/api";
import { Countdown, STATUS_LABEL, SimulatedTag, usePolling } from "@/features/aasra/ui";

const ACTIONS: { action: CrewAction; label: string; allowed: string[]; primary?: boolean }[] = [
  { action: "ACCEPT", label: "Accept job", allowed: ["ASSIGNED"], primary: true },
  { action: "PICKED_UP", label: "Picked up", allowed: ["ACCEPTED"], primary: true },
  { action: "SHELTERED", label: "Reached shelter", allowed: ["ACCEPTED", "PICKED_UP"], primary: true },
  { action: "NOT_FOUND", label: "Could not find", allowed: ["ACCEPTED", "PICKED_UP"] },
  { action: "DECLINED", label: "Declined shelter (blanket given)", allowed: ["ACCEPTED", "PICKED_UP"] },
];

export default function CrewPage() {
  const { token } = useParams<{ token: string }>();
  const [data, setData] = React.useState<CrewJob | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [busy, setBusy] = React.useState(false);

  const load = () => getCrewJob(token).then(setData).catch((err) => setError(err.message));
  usePolling(load, 5000);

  const respond = async (action: CrewAction) => {
    setBusy(true);
    setError(null);
    try {
      await crewRespond(token, action);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(false);
    }
  };

  const job = data?.job;

  return (
    <main id="main-content" className="mx-auto max-w-lg space-y-4 px-4 py-6">
      <header className="flex items-center justify-between gap-2">
        <h1 className="text-xl font-bold">{data?.van.name ?? "Crew"}</h1>
        {data?.van.simulated && <SimulatedTag />}
      </header>
      {error && <p role="alert" className="font-semibold text-[#8C2A1C]">{error}</p>}
      {data && !job && <p className="rounded-lg border border-[var(--border)] bg-[var(--surface)] p-6 text-center text-lg">No active job</p>}
      {job && (
        <section className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="rounded-lg bg-[var(--foreground)] px-3 py-1 text-lg font-bold text-white">Priority {job.priority}</span>
            <span className="font-semibold">{STATUS_LABEL[job.status]}</span>
          </div>
          {job.deadline_at && (
            <p className="text-sm">
              {job.status === "ASSIGNED" ? "Accept within: " : "Complete within: "}
              <Countdown deadline={job.deadline_at} />
            </p>
          )}
          {job.image_url && (
            <img src={job.image_url} alt="Blurred photo from the reporter" className="w-full rounded-lg" />
          )}
          {job.summary_en && <p className="font-semibold">{job.summary_en}</p>}
          {job.note && <p className="text-sm">Reporter note: {job.note}</p>}
          <ul className="list-disc pl-5 text-sm">
            {job.reasons.map((r) => <li key={r}>{r}</li>)}
          </ul>
          <a href={job.maps_url} target="_blank" rel="noreferrer" className="block rounded-lg border border-[var(--accent)] p-3 text-center font-semibold text-[var(--accent-strong)]">
            Open location in Google Maps
          </a>
          {job.shelter && (
            <a href={job.shelter.maps_url} target="_blank" rel="noreferrer" className="block text-sm underline">
              Bed held at {job.shelter.name}
            </a>
          )}
          <div className="grid gap-3">
            {ACTIONS.filter((a) => a.allowed.includes(job.status)).map((a) => (
              <button
                key={a.action}
                type="button"
                disabled={busy}
                onClick={() => void respond(a.action)}
                className={`h-14 rounded-xl text-lg font-bold disabled:opacity-50 ${a.primary ? "bg-[var(--accent)] text-white" : "border-2 border-[var(--foreground)] bg-[var(--surface)]"}`}
              >
                {a.label}
              </button>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}
