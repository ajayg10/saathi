"use client";

import * as React from "react";
import type { CaseStatus } from "@/features/aasra/api";

export const STATUS_LABEL: Record<CaseStatus, string> = {
  RECEIVED: "Received",
  TRIAGED: "Triaged",
  ASSIGNED: "Waiting for crew",
  ACCEPTED: "Crew on the way",
  PICKED_UP: "Picked up",
  SHELTERED: "Safe at shelter",
  NOT_FOUND: "Not found",
  DECLINED: "Declined shelter",
  RECHECK_DUE: "Re-check due",
  NO_CAPACITY: "No bed free",
  NO_VAN: "No van free",
  ESCALATED: "Escalated",
  CLOSED: "Closed",
};

export function usePolling(fn: () => void, ms: number, enabled = true) {
  const ref = React.useRef(fn);
  ref.current = fn;
  React.useEffect(() => {
    if (!enabled) return;
    ref.current();
    const id = setInterval(() => ref.current(), ms);
    return () => clearInterval(id);
  }, [ms, enabled]);
}

export function Countdown({ deadline }: { deadline?: number | null }) {
  const [now, setNow] = React.useState(() => Date.now() / 1000);
  React.useEffect(() => {
    const id = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(id);
  }, []);
  if (!deadline) return null;
  const left = Math.round(deadline - now);
  if (left <= 0) return <span className="font-semibold text-[#8C2A1C]">deadline passed</span>;
  return (
    <span className="font-semibold tabular-nums">
      {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")} left
    </span>
  );
}

export function SimulatedTag() {
  return (
    <span className="rounded-full border border-dashed border-[var(--accent)] px-2 py-0.5 text-xs font-semibold text-[var(--accent-strong)]">
      Simulated
    </span>
  );
}
