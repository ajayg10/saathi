"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { createReport, type Need } from "@/features/aasra/api";

const AasraMap = dynamic(() => import("@/features/aasra/map"), { ssr: false });

const NEEDS: { value: Need; label: string }[] = [
  { value: "elderly", label: "Elderly person" },
  { value: "child", label: "Child" },
  { value: "woman", label: "Woman alone" },
  { value: "injured", label: "Looks injured" },
];

export default function ReportPage() {
  const router = useRouter();
  const [idempotencyKey] = React.useState(() => crypto.randomUUID());
  const [photo, setPhoto] = React.useState<File | null>(null);
  const [location, setLocation] = React.useState<{ lat: number; lon: number } | null>(null);
  const [showMap, setShowMap] = React.useState(false);
  const [needs, setNeeds] = React.useState<Need[]>([]);
  const [note, setNote] = React.useState("");
  const [status, setStatus] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const useMyLocation = () => {
    setStatus("Finding your location…");
    navigator.geolocation?.getCurrentPosition(
      (pos) => {
        setLocation({ lat: pos.coords.latitude, lon: pos.coords.longitude });
        setStatus(null);
      },
      () => {
        setShowMap(true);
        setStatus("Location not available. Tap the map to drop a pin.");
      },
      { enableHighAccuracy: true, timeout: 8000 }
    );
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!location) return setStatus("Add a location first.");
    setSubmitting(true);
    setStatus(null);
    const form = new FormData();
    form.append("lat", String(location.lat));
    form.append("lon", String(location.lon));
    form.append("note", note);
    form.append("language", "en");
    needs.forEach((n) => form.append("needs", n));
    if (photo) form.append("photo", photo);
    try {
      const res = await createReport(form, idempotencyKey);
      router.push(`/aasra/r/${res.reporter_token}`);
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "Could not send the report.");
      setSubmitting(false);
    }
  };

  return (
    <main id="main-content" className="mx-auto max-w-lg space-y-5 px-4 py-6">
      <header>
        <h1 className="text-2xl font-bold">Report someone out in the cold</h1>
        <p className="text-sm text-[var(--muted-foreground)]">Aasra sends a rescue team and holds a shelter bed.</p>
      </header>

      <p className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] p-3 text-sm">
        Please respect their dignity. Faces in the photo are blurred automatically and photos are deleted after 24 hours. Do not wake or crowd the person.
      </p>

      <form onSubmit={submit} className="space-y-5">
        <label className="block space-y-1">
          <span className="font-semibold">Photo (optional)</span>
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            capture="environment"
            onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
            className="block w-full text-sm file:mr-3 file:mb-[3px] file:h-11 file:cursor-pointer file:rounded-md file:border-[1.6px] file:border-solid file:border-navy file:bg-white file:px-5 file:font-mono file:text-sm file:font-bold file:text-navy file:shadow-hard hover:file:shadow-hard-sm focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-sky"
          />
        </label>

        <div className="space-y-2">
          <span className="font-semibold">Location</span>
          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={useMyLocation}>Use my location</Button>
            <Button type="button" variant="outline" onClick={() => setShowMap(!showMap)}>
              {showMap ? "Hide map" : "Drop a pin on the map"}
            </Button>
          </div>
          {location && (
            <p className="text-sm">Location set ({location.lat.toFixed(4)}, {location.lon.toFixed(4)}).</p>
          )}
          {showMap && (
            <AasraMap
              className="h-64"
              onPick={(lat, lon) => {
                setLocation({ lat, lon });
                setStatus(null);
              }}
              points={location ? [{ id: "pin", kind: "pin", lat: location.lat, lon: location.lon, label: "Person is here" }] : []}
            />
          )}
        </div>

        <fieldset className="space-y-2">
          <legend className="font-semibold">Anything you noticed (optional)</legend>
          <div className="grid grid-cols-2 gap-2">
            {NEEDS.map((n) => (
              <label key={n.value} className="flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
                <input
                  type="checkbox"
                  checked={needs.includes(n.value)}
                  onChange={(e) => setNeeds(e.target.checked ? [...needs, n.value] : needs.filter((x) => x !== n.value))}
                />
                {n.label}
              </label>
            ))}
          </div>
        </fieldset>

        <label className="block space-y-1">
          <span className="font-semibold">Note (optional)</span>
          <textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            maxLength={500}
            rows={3}
            placeholder="e.g. old man near the bus stop, no blanket"
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface)] p-3 text-sm"
          />
        </label>

        {status && <p role="status" className="text-sm font-semibold">{status}</p>}
        <Button type="submit" size="lg" className="w-full" disabled={submitting}>
          {submitting ? "Sending…" : "Send report"}
        </Button>
      </form>
    </main>
  );
}
