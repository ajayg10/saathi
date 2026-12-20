"use client";

import * as React from "react";
import { ProtectedRoute } from "@/components/protected-route";
import { useAuth } from "@/lib/auth";
import { listShelters, type Shelter } from "@/features/aasra/api";
import { usePolling } from "@/features/aasra/ui";

function ShelterTable({ token }: { token: string }) {
  const [shelters, setShelters] = React.useState<Shelter[]>([]);
  usePolling(() => void listShelters(token).then(setShelters).catch(() => undefined), 5000);
  const total = (key: "capacity" | "held" | "occupied" | "available") => shelters.reduce((sum, s) => sum + s[key], 0);

  return (
    <main id="main-content" className="mx-auto max-w-5xl space-y-4 px-4 py-6">
      <h1 className="text-2xl font-bold">Shelter capacity (simulated)</h1>
      <div className="overflow-x-auto rounded-2xl border-[1.6px] border-navy bg-white shadow-panel">
        <table className="w-full min-w-[540px] text-sm">
          <thead className="bg-[var(--surface-muted)] text-left">
            <tr>
              <th className="p-2">Shelter</th>
              <th className="p-2">Type</th>
              <th className="p-2 text-right">Capacity</th>
              <th className="p-2 text-right">Held</th>
              <th className="p-2 text-right">Occupied</th>
              <th className="p-2 text-right">Available</th>
            </tr>
          </thead>
          <tbody>
            {shelters.map((s) => (
              <tr key={s.shelter_id} className="border-t border-[var(--border)]">
                <td className="p-2">{s.name}</td>
                <td className="p-2">{s.type}</td>
                <td className="p-2 text-right">{s.capacity}</td>
                <td className="p-2 text-right">{s.held}</td>
                <td className="p-2 text-right">{s.occupied}</td>
                <td className={`p-2 text-right font-semibold ${s.available === 0 ? "text-bad-text" : ""}`}>{s.available}</td>
              </tr>
            ))}
          </tbody>
          <tfoot className="border-t-2 border-[var(--border)] font-semibold">
            <tr>
              <td className="p-2" colSpan={2}>Total</td>
              <td className="p-2 text-right">{total("capacity")}</td>
              <td className="p-2 text-right">{total("held")}</td>
              <td className="p-2 text-right">{total("occupied")}</td>
              <td className="p-2 text-right">{total("available")}</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </main>
  );
}

export default function SheltersPage() {
  const { user, token } = useAuth();
  return (
    <ProtectedRoute>
      {user?.role === "ADMIN" && token ? <ShelterTable token={token} /> : <p className="p-6">Shelter capacity is for coordinators (ADMIN) only.</p>}
    </ProtectedRoute>
  );
}
