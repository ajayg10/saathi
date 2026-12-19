"use client";

import * as React from "react";
import Link from "next/link";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchWinterToday, type SafetyLevel, type Scenario, type WinterToday as WinterData } from "@/features/winter/api";

type Lang = "en" | "hi";

const CITIES = [
  { name: "Delhi", hi: "दिल्ली", lat: 28.61, lon: 77.21 },
  { name: "Lucknow", hi: "लखनऊ", lat: 26.85, lon: 80.95 },
  { name: "Chandigarh", hi: "चंडीगढ़", lat: 30.73, lon: 76.78 },
  { name: "Jaipur", hi: "जयपुर", lat: 26.91, lon: 75.79 },
  { name: "Patna", hi: "पटना", lat: 25.59, lon: 85.14 },
];

const SCENARIOS: Record<Scenario, { en: string; hi: string }> = {
  cold_night: { en: "Cold night", hi: "ठंडी रात" },
  dense_fog: { en: "Dense fog", hi: "घना कोहरा" },
  severe_air: { en: "Severe air", hi: "बहुत खराब हवा" },
};

const T = {
  en: {
    title: "Winter Today",
    subtitle: "Is it safe to go out right now?",
    myLocation: "My location",
    feelsLike: "Feels like",
    tonightLow: "Tonight's low",
    fog: "Visibility",
    aqi: "Air quality (US AQI)",
    reasons: "Why",
    live: "Live data",
    demo: "Demo scenario (simulated)",
    tip: "Night safety",
    loading: "Loading today's weather…",
    error: "Could not load the weather. Please try again.",
    partial: "Some data is unavailable right now.",
    source: "Source",
    updated: "Updated",
    advisory: "Advisory only, not an official IMD warning.",
    saathi: "Daily voice check-ins for elders living alone, with family alerts if something is wrong.",
    aasra: "Report a person sleeping out in the cold. A team and a shelter bed are arranged.",
    open: "Open",
  },
  hi: {
    title: "आज की सर्दी",
    subtitle: "क्या अभी बाहर जाना सुरक्षित है?",
    myLocation: "मेरी जगह",
    feelsLike: "महसूस होता है",
    tonightLow: "आज रात न्यूनतम",
    fog: "दृश्यता",
    aqi: "हवा की गुणवत्ता (US AQI)",
    reasons: "कारण",
    live: "असली डेटा",
    demo: "डेमो स्थिति (नकली डेटा)",
    tip: "रात की सुरक्षा",
    loading: "आज का मौसम लोड हो रहा है…",
    error: "मौसम लोड नहीं हो सका। कृपया फिर कोशिश करें।",
    partial: "कुछ जानकारी अभी उपलब्ध नहीं है।",
    source: "स्रोत",
    updated: "अपडेट",
    advisory: "केवल सलाह, यह IMD की आधिकारिक चेतावनी नहीं है।",
    saathi: "अकेले रहने वाले बुज़ुर्गों से रोज़ाना फ़ोन पर हालचाल, गड़बड़ी पर परिवार को सूचना।",
    aasra: "ठंड में बाहर सोते व्यक्ति की सूचना दें। टीम और शेल्टर में बिस्तर की व्यवस्था होती है।",
    open: "खोलें",
  },
};

const VERDICT: Record<SafetyLevel, { en: string; hi: string; className: string }> = {
  SAFE: { en: "Safe to go out", hi: "बाहर जाना सुरक्षित", className: "bg-[var(--accent-soft)] text-[var(--accent-strong)] border-[var(--accent)]" },
  CAUTION: { en: "Go out with care", hi: "सावधानी से निकलें", className: "bg-[#FDF3E1] text-[#7A4F00] border-[#D9A441]" },
  AVOID: { en: "Avoid going out", hi: "बाहर जाने से बचें", className: "bg-[#FBEAE7] text-[#8C2A1C] border-[#C9614F]" },
};

const fmt = (value: number | null | undefined, unit: string) =>
  value === null || value === undefined ? "–" : `${Math.round(value)}${unit}`;

export function WinterToday() {
  const [lang, setLang] = React.useState<Lang>("en");
  const [place, setPlace] = React.useState({ key: "Delhi", lat: CITIES[0].lat, lon: CITIES[0].lon });
  const [scenario, setScenario] = React.useState<Scenario | "">("");
  const [data, setData] = React.useState<WinterData | null>(null);
  const [error, setError] = React.useState(false);
  const [demoMode, setDemoMode] = React.useState(false);
  const t = T[lang];

  React.useEffect(() => {
    navigator.geolocation?.getCurrentPosition(
      (pos) => setPlace({ key: "geo", lat: pos.coords.latitude, lon: pos.coords.longitude }),
      () => undefined,
      { timeout: 5000, maximumAge: 600000 }
    );
  }, []);

  React.useEffect(() => {
    setData(null);
    setError(false);
    fetchWinterToday(place.lat, place.lon, scenario)
      .then((res) => {
        setData(res);
        setDemoMode(res.demo_mode);
      })
      .catch(() => setError(true));
  }, [place.lat, place.lon, scenario]);

  const w = data?.weather;
  const verdict = data ? VERDICT[data.level] : null;

  return (
    <main id="main-content" className="mx-auto max-w-3xl space-y-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t.title}</h1>
          <p className="text-sm text-[var(--muted-foreground)]">{t.subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          <label className="sr-only" htmlFor="city">City</label>
          <select
            id="city"
            value={place.key}
            onChange={(e) => {
              const city = CITIES.find((c) => c.name === e.target.value);
              if (city) setPlace({ key: city.name, lat: city.lat, lon: city.lon });
            }}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
          >
            {place.key === "geo" && <option value="geo">{t.myLocation}</option>}
            {CITIES.map((c) => (
              <option key={c.name} value={c.name}>{lang === "hi" ? c.hi : c.name}</option>
            ))}
          </select>
          {demoMode && (
            <>
              <label className="sr-only" htmlFor="scenario">{t.demo}</label>
              <select
                id="scenario"
                value={scenario}
                onChange={(e) => setScenario(e.target.value as Scenario | "")}
                className="rounded-lg border border-dashed border-[var(--accent)] bg-[var(--surface)] px-3 py-2 text-sm"
              >
                <option value="">{t.live}</option>
                {(Object.keys(SCENARIOS) as Scenario[]).map((key) => (
                  <option key={key} value={key}>{SCENARIOS[key][lang]}</option>
                ))}
              </select>
            </>
          )}
          <button
            type="button"
            onClick={() => setLang(lang === "en" ? "hi" : "en")}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm font-semibold"
            aria-label="Switch language"
          >
            {lang === "en" ? "हिंदी" : "EN"}
          </button>
        </div>
      </header>

      <Card>
        <CardContent className="space-y-5 pt-6">
          {error && <p role="alert">{t.error}</p>}
          {!data && !error && <p aria-live="polite">{t.loading}</p>}
          {data && verdict && (
            <>
              {data.scenario && (
                <p className="inline-block rounded-full border border-dashed border-[var(--accent)] px-3 py-1 text-xs font-semibold text-[var(--accent-strong)]">
                  {t.demo}: {SCENARIOS[data.scenario][lang]}
                </p>
              )}
              <div className="flex flex-wrap items-end justify-between gap-4">
                <div>
                  <p className="text-6xl font-bold leading-none">{fmt(w?.temperature, "°C")}</p>
                  <p className="mt-2 text-sm text-[var(--muted-foreground)]">
                    {t.feelsLike} {fmt(w?.apparent_temperature, "°C")}
                  </p>
                </div>
                <p className={`rounded-xl border-2 px-4 py-2 text-lg font-bold ${verdict.className}`} role="status">
                  {verdict[lang]}
                </p>
              </div>

              <dl className="grid grid-cols-3 gap-3 text-sm">
                <div className="rounded-lg bg-[var(--surface-muted)] p-3">
                  <dt className="text-[var(--muted-foreground)]">{t.tonightLow}</dt>
                  <dd className="text-xl font-semibold">{fmt(w?.tonight_low, "°C")}</dd>
                </div>
                <div className="rounded-lg bg-[var(--surface-muted)] p-3">
                  <dt className="text-[var(--muted-foreground)]">{t.fog}</dt>
                  <dd className="text-xl font-semibold">{fmt(w?.visibility_m, " m")}</dd>
                </div>
                <div className="rounded-lg bg-[var(--surface-muted)] p-3">
                  <dt className="text-[var(--muted-foreground)]">{t.aqi}</dt>
                  <dd className="text-xl font-semibold">{fmt(data.air?.us_aqi, "")}</dd>
                </div>
              </dl>

              <section>
                <h2 className="mb-2 font-semibold">{t.reasons}</h2>
                <ul className="list-disc space-y-1 pl-5 text-sm">
                  {data.reasons.map((r) => (
                    <li key={r.code}>
                      {r.level !== "INFO" && <span className="font-semibold">{VERDICT[r.level][lang]}: </span>}
                      {r[lang]}
                    </li>
                  ))}
                </ul>
              </section>

              {data.tip && (
                <section className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] p-3 text-sm">
                  <h2 className="font-semibold">{t.tip}</h2>
                  <p>{data.tip[lang]}</p>
                </section>
              )}

              {data.cta.map((c) => (
                <Link key={c.service} href={c.href} className="block text-sm font-semibold text-[var(--accent-strong)] underline">
                  {c[lang]}
                </Link>
              ))}

              <p className="text-xs text-[var(--muted-foreground)]">
                {data.partial && <>{t.partial} </>}
                {t.source}: {data.source} · {t.updated}: {new Date(data.updated_at).toLocaleTimeString(lang === "hi" ? "hi-IN" : "en-IN", { hour: "2-digit", minute: "2-digit" })} · {t.advisory}
              </p>
            </>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        {[
          { href: "/saathi/dashboard", title: lang === "hi" ? "साथी" : "Saathi", body: t.saathi },
          { href: "/aasra/report", title: lang === "hi" ? "आसरा" : "Aasra", body: t.aasra },
        ].map((entry) => (
          <Link key={entry.href} href={entry.href} className="block">
            <Card className="h-full transition-colors hover:border-[var(--accent)]">
              <CardHeader>
                <CardTitle>{entry.title}</CardTitle>
                <CardDescription>{entry.body}</CardDescription>
              </CardHeader>
              <CardContent className="text-sm font-semibold text-[var(--accent-strong)]">{t.open} →</CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </main>
  );
}
