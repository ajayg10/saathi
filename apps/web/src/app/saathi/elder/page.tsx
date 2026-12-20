"use client";

import * as React from "react";
import { ProtectedRoute } from "@/components/protected-route";
import { fetchDashboardSummary, seedDemoData, type ElderlyProfile } from "@/features/saathi/api";
import { VoiceCheckin } from "@/features/saathi/voice-checkin";
import { useAuth } from "@/lib/auth";

function ElderScreen({ token }: { token: string }) {
  const [elder, setElder] = React.useState<ElderlyProfile | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    const findKamla = async () => {
      const list = (await fetchDashboardSummary(token)).profile_cards.map((c) => c.profile);
      return list.find((p) => p.name.startsWith("Kamla")) ?? null;
    };
    void (async () => {
      try {
        let kamla = await findKamla();
        if (!kamla) {
          await seedDemoData(token);
          kamla = await findKamla();
        }
        if (kamla) setElder(kamla);
        else setError("Kamla Devi's demo profile could not be loaded.");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load the elder profile.");
      }
    })();
  }, [token]);

  const name = elder?.name.replace(/\s*\(demo\)\s*$/i, "") ?? "Kamla Devi";
  const hindi = elder?.preferred_language !== "en";

  return (
    <main id="main-content" className="mx-auto max-w-2xl space-y-6 px-4 py-10">
      <header className="space-y-2 text-center">
        <p className="font-mono text-xs font-bold uppercase tracking-widest text-muted">Saathi · Elder screen (demo)</p>
        <h1 className="text-4xl font-bold" lang={hindi ? "hi" : "en"}>
          {hindi ? `नमस्ते, ${name} जी` : `Hello, ${name}`}
        </h1>
        <p className="text-lg text-muted" lang={hindi ? "hi" : "en"}>
          {hindi
            ? "नीचे बटन दबाइए और साथी से बात कीजिए। मदद चाहिए तो बस बोलिए।"
            : "Press the button below and talk to Saathi. If you need help, just say so."}
        </p>
      </header>
      {error && <p role="alert" className="rounded-lg border border-bad-line bg-bad-fill p-3 text-bad-text">{error}</p>}
      {!elder && !error && <p className="text-center text-muted">Loading…</p>}
      {elder && (
        <section className="rounded-2xl border-[1.6px] border-navy bg-white p-5 shadow-panel">
          <VoiceCheckin
            token={token}
            profileId={elder.profile_id}
            elderName={elder.name}
            language={elder.preferred_language}
            coldNight={false}
            onFinished={() => undefined}
          />
        </section>
      )}
    </main>
  );
}

export default function ElderPage() {
  const { token } = useAuth();
  return <ProtectedRoute>{token && <ElderScreen token={token} />}</ProtectedRoute>;
}
