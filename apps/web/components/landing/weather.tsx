"use client";

import * as React from "react";
import { fetchWinterToday } from "@/features/winter/api";
import s from "./landing.module.css";

type Lang = "en" | "hi";
type Reading = { now: number; feels: number; low: number; fog: number; aqi: number; hours: number[]; live: boolean };

const CITIES = [
  { id: "delhi", en: "Delhi", hi: "दिल्ली", lat: 28.61, lon: 77.21, demo: [9, 4, 180, 167, [8, 6, 5, 4, 4, 6]] },
  { id: "lucknow", en: "Lucknow", hi: "लखनऊ", lat: 26.85, lon: 80.95, demo: [10, 5, 300, 142, [9, 7, 6, 5, 5, 7]] },
  { id: "kanpur", en: "Kanpur", hi: "कानपुर", lat: 26.45, lon: 80.33, demo: [10, 5, 220, 176, [9, 7, 6, 5, 5, 6]] },
  { id: "patna", en: "Patna", hi: "पटना", lat: 25.59, lon: 85.14, demo: [11, 6, 250, 188, [10, 8, 7, 6, 6, 8]] },
  { id: "varanasi", en: "Varanasi", hi: "वाराणसी", lat: 25.32, lon: 82.97, demo: [11, 6, 400, 131, [10, 8, 7, 6, 6, 8]] },
  { id: "jaipur", en: "Jaipur", hi: "जयपुर", lat: 26.91, lon: 75.79, demo: [12, 7, 1500, 98, [11, 9, 8, 7, 7, 9]] },
  { id: "chandigarh", en: "Chandigarh", hi: "चंडीगढ़", lat: 30.73, lon: 76.78, demo: [8, 3, 120, 121, [7, 5, 4, 3, 3, 5]] },
  { id: "amritsar", en: "Amritsar", hi: "अमृतसर", lat: 31.63, lon: 74.87, demo: [7, 2, 90, 154, [6, 4, 3, 2, 2, 4]] },
] as const;

type City = (typeof CITIES)[number];

const T = {
  en: {
    question: "Is it safe to go out tonight?", hourly: "Tonight, hour by hour", live: "Tonight · Live", demo: "Tonight · Demo reading",
    co: "Never sleep with an angithi or a coal or gas heater in a closed room. Keep a window open: carbon monoxide gives no warning.",
    footLive: "Live · Open-Meteo via the Solstice API · refreshes every 15 minutes · advice, not an official warning",
    footDemo: "Demo reading · the live service could not be reached · advice, not an official warning",
    now: "Now", low: "Tonight low", fog: "Fog", air: "Air (AQI)", feels: "feels", vis: "visibility",
    hours: ["9 PM", "11 PM", "1 AM", "3 AM", "5 AM", "7 AM"],
    lowNote: ["severe cold", "cold wave", "cold", "mild"], aqiNote: ["hazardous", "very unhealthy", "unhealthy", "sensitive", "moderate"],
    care: ["Check on elders living alone before 10 PM.", "Point anyone sleeping outside to a blanket or the nearest shelter."],
    loading: "Loading tonight's reading…",
  },
  hi: {
    question: "क्या आज रात बाहर जाना सुरक्षित है?", hourly: "आज रात, घंटे-दर-घंटे", live: "आज रात · लाइव", demo: "आज रात · डेमो रीडिंग",
    co: "बंद कमरे में अंगीठी या हीटर जलाकर कभी न सोएँ। खिड़की थोड़ी खुली रखें: कार्बन मोनोऑक्साइड कोई चेतावनी नहीं देती।",
    footLive: "लाइव · Solstice API के ज़रिए Open-Meteo · हर 15 मिनट में अपडेट · सलाह, आधिकारिक चेतावनी नहीं",
    footDemo: "डेमो रीडिंग · लाइव सेवा से संपर्क नहीं हो सका · सलाह, आधिकारिक चेतावनी नहीं",
    now: "अभी", low: "आज रात न्यूनतम", fog: "कोहरा", air: "हवा (AQI)", feels: "महसूस", vis: "दृश्यता",
    hours: ["रात 9", "रात 11", "रात 1", "रात 3", "सुबह 5", "सुबह 7"],
    lowNote: ["भीषण ठंड", "शीतलहर", "ठंडी", "हल्की"], aqiNote: ["खतरनाक", "बहुत खराब", "अस्वस्थ", "संवेदनशील", "ठीक"],
    care: ["रात 10 बजे से पहले अकेले रहने वाले बुज़ुर्गों का हाल पूछें।", "बाहर सोने वालों को कंबल या पास का रैन बसेरा बताएँ।"],
    loading: "आज रात की रीडिंग आ रही है…",
  },
};

const VERDICTS = [
  { en: ["Yes, it is a mild night", "Usual winter care is enough."], hi: ["हाँ, आज रात हल्की ठंड है", "सामान्य सावधानी काफ़ी है।"], badge: ["✓ Fine", "✓ ठीक है"], bg: "#E6F3EC", fg: "#1F5A3A", tone: "#3C8A5E" },
  { en: ["Yes, but wrap up warm", "Cold night. Elders should stay in after dark."], hi: ["हाँ, पर गर्म कपड़े पहनें", "ठंडी रात है। बुज़ुर्ग अँधेरे के बाद घर में रहें।"], badge: ["◐ Cold", "◐ ठंड"], bg: "#DCEBF7", fg: "#0E2A47", tone: "#2F6FAD" },
  { en: ["Only if you must", "Stay in tonight if you can. People outside are at risk."], hi: ["ज़रूरी हो तभी निकलें", "हो सके तो आज रात घर में रहें। बाहर रहने वालों को ख़तरा।"], badge: ["⚠ Take care", "⚠ सावधान"], bg: "#FBEBD3", fg: "#6B3E05", tone: "#6B3E05" },
];

type Reason = { level: number; en: string; hi: string };

function reasons(r: Reading): Reason[] {
  const out: Reason[] = [];
  if (r.low <= 2) out.push({ level: 2, en: "Severe cold tonight. Elders and people without shelter should not stay out late.", hi: "आज रात भीषण ठंड। बुज़ुर्ग और बेघर लोग देर रात बाहर न रहें।" });
  else if (r.low <= 4) out.push({ level: 1, en: "Cold-wave level tonight. People outside are at risk after 11 PM.", hi: "आज रात शीतलहर का स्तर। बाहर रहने वालों को रात 11 के बाद ख़तरा।" });
  if (r.feels <= 5) out.push({ level: 1, en: `Feels like ${r.feels}°C outside (wind chill). Cover head, ears and hands.`, hi: `बाहर ${r.feels}°C जैसा महसूस हो रहा है (ठंडी हवा)। सिर, कान और हाथ ढकें।` });
  if (r.fog < 50) out.push({ level: 2, en: "Very dense fog: avoid driving.", hi: "बहुत घना कोहरा: गाड़ी चलाने से बचें।" });
  else if (r.fog < 200) out.push({ level: 1, en: "Dense fog: drive slowly with low beams.", hi: "घना कोहरा: धीरे चलाएँ, लो बीम रखें।" });
  if (r.aqi > 300) out.push({ level: 2, en: "Hazardous air: stay indoors.", hi: "खतरनाक हवा: घर के अंदर रहें।" });
  else if (r.aqi > 200) out.push({ level: 2, en: "Very unhealthy air: avoid outdoor exercise.", hi: "बहुत खराब हवा: बाहर कसरत न करें।" });
  else if (r.aqi > 150) out.push({ level: 1, en: "Unhealthy air: limit outdoor exertion.", hi: "खराब हवा: बाहर मेहनत कम करें।" });
  else if (r.aqi > 100) out.push({ level: 0, en: "Air is poor for sensitive groups.", hi: "हवा संवेदनशील लोगों के लिए खराब है।" });
  return out;
}

function assess(r: Reading) {
  const list = reasons(r);
  const level = list.reduce((m, x) => Math.max(m, x.level), 0);
  const lead = list.find((x) => x.level === level && level > 0);
  return { level, lead, rest: list.filter((x) => x !== lead) };
}

function demoReading(city: City): Reading {
  const [now, low, fog, aqi, hours] = city.demo;
  return { now, feels: now - 3, low, fog, aqi, hours: [...hours], live: false };
}

async function fetchNight(lat: number, lon: number) {
  const res = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${lat}&longitude=${lon}&hourly=temperature_2m&timezone=auto&past_days=1&forecast_days=2`);
  if (!res.ok) throw new Error("forecast");
  const data = await res.json();
  const local = new Date(Date.now() + data.utc_offset_seconds * 1000);
  if (local.getUTCHours() < 7) local.setUTCDate(local.getUTCDate() - 1);
  const start = data.hourly.time.indexOf(`${local.toISOString().slice(0, 10)}T21:00`);
  const night: number[] = start < 0 ? [] : data.hourly.temperature_2m.slice(start, start + 11);
  if (night.length < 11 || night.some((v) => typeof v !== "number")) throw new Error("night");
  return { low: Math.round(Math.min(...night)), hours: [0, 2, 4, 6, 8, 10].map((i) => Math.round(night[i])) };
}

async function load(city: City): Promise<Reading> {
  const [today, night] = await Promise.all([fetchWinterToday(city.lat, city.lon, ""), fetchNight(city.lat, city.lon)]);
  const w = today.weather;
  if (!w || w.temperature == null || w.apparent_temperature == null || w.visibility_m == null || today.air?.us_aqi == null) throw new Error("partial");
  return { now: Math.round(w.temperature), feels: Math.round(w.apparent_temperature), low: night.low, fog: w.visibility_m, aqi: Math.round(today.air.us_aqi), hours: night.hours, live: true };
}

type Ctx = { city: City; lang: Lang; reading: Reading | null; pickCity: (id: string) => void; pickLang: (l: Lang) => void };
const WeatherContext = React.createContext<Ctx | null>(null);
const useWeather = () => React.useContext(WeatherContext) as Ctx;
const REFRESH_MS = 15 * 60 * 1000;

function writeUrl(city: string, lang: Lang) {
  const params = new URLSearchParams(window.location.search);
  if (city === "delhi") params.delete("city");
  else params.set("city", city);
  if (lang === "en") params.delete("lang");
  else params.set("lang", lang);
  const qs = params.toString();
  window.history.replaceState(null, "", `${window.location.pathname}${qs ? `?${qs}` : ""}${window.location.hash}`);
}

export function WeatherProvider({ children }: { children: React.ReactNode }) {
  const [city, setCity] = React.useState<City>(CITIES[0]);
  const [lang, setLang] = React.useState<Lang>("en");
  const [reading, setReading] = React.useState<Reading | null>(null);
  const [ready, setReady] = React.useState(false);

  React.useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = CITIES.find((c) => c.id === params.get("city"));
    const stored = window.localStorage.getItem("solstice-lang");
    const l = params.get("lang") ?? stored;
    if (fromUrl) setCity(fromUrl);
    if (l === "hi" || l === "en") setLang(l);
    setReady(true);
  }, []);

  React.useEffect(() => {
    if (!ready) return;
    let active = true;
    let fetchedAt = 0;
    const run = () => {
      fetchedAt = Date.now();
      load(city)
        .catch(() => demoReading(city))
        .then((r) => active && setReading(r));
    };
    setReading(null);
    run();
    const tick = () => {
      if (document.visibilityState === "visible" && Date.now() - fetchedAt >= REFRESH_MS) run();
    };
    const id = window.setInterval(tick, 60 * 1000);
    document.addEventListener("visibilitychange", tick);
    return () => {
      active = false;
      window.clearInterval(id);
      document.removeEventListener("visibilitychange", tick);
    };
  }, [city, ready]);

  const pickCity = (id: string) => {
    const next = CITIES.find((c) => c.id === id);
    if (!next || next.id === city.id) return;
    setCity(next);
    writeUrl(next.id, lang);
  };
  const pickLang = (l: Lang) => {
    setLang(l);
    window.localStorage.setItem("solstice-lang", l);
    writeUrl(city.id, l);
  };

  return <WeatherContext.Provider value={{ city, lang, reading, pickCity, pickLang }}>{children}</WeatherContext.Provider>;
}

const lowLabel = (low: number) => (low <= 4 ? "Cold-wave level" : low <= 10 ? "Cold night" : "Mild night");

export function HeroWeatherCard() {
  const { city, reading } = useWeather();
  const v = reading ? VERDICTS[assess(reading).level] : null;
  return (
    <div className={s.heroCard} aria-live="polite">
      <p className={s.eyebrow} style={{ fontSize: 11 }}>
        <span className={s.liveDot} aria-hidden="true" />
        Winter Today · {city.en}
      </p>
      {reading && v ? (
        <>
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <span className={s.bigLow}>{reading.low}°C</span>
            <span style={{ fontSize: 14, color: "#4A6178" }}>tonight&apos;s low</span>
          </div>
          <div className={s.pillRow}>
            <span className={s.pill} style={{ background: v.bg, color: v.fg, borderColor: v.tone }}>{v.badge[0]}</span>
            <span className={s.pill} style={{ background: "#DCEBF7" }}>{lowLabel(reading.low)}</span>
          </div>
        </>
      ) : (
        <div className={s.skeleton} style={{ minHeight: 84 }} />
      )}
    </div>
  );
}

export function TodaySection() {
  const { city, lang, reading, pickCity, pickLang } = useWeather();
  const t = T[lang];
  const hi = lang === "hi";
  const a = reading ? assess(reading) : null;
  const v = a ? VERDICTS[a.level] : null;
  const lowIdx = reading ? (reading.low <= 2 ? 0 : reading.low <= 4 ? 1 : reading.low <= 10 ? 2 : 3) : 0;
  const aqiIdx = reading ? (reading.aqi > 300 ? 0 : reading.aqi > 200 ? 1 : reading.aqi > 150 ? 2 : reading.aqi > 100 ? 3 : 4) : 4;
  const minT = reading ? Math.min(...reading.hours) : 0;
  const span = reading ? Math.max(1, Math.max(...reading.hours) - minT) : 1;

  return (
    <section id="today" className={s.today} aria-labelledby="today-title">
      <div className={`${s.wrap} ${s.todayInner}`}>
        <div className={s.todayText}>
          <p className={s.eyebrow}>02 — Winter Today</p>
          <h2 id="today-title" className={s.h2}>Know tonight&apos;s cold before it finds you.</h2>
          <p className={s.lead}>
            Live temperature, tonight&apos;s low, fog and air quality for your city, turned into one plain answer: is it safe to go out? The thresholds follow IMD&apos;s cold-wave levels for the plains, as advice, not an official warning.
          </p>
          <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 4 }}>
            <p className={s.eyebrow} style={{ fontSize: 11, color: "#4A6178" }}>{hi ? "अपना शहर चुनें" : "Pick your city"}</p>
            <div className={s.chips} role="group" aria-label={hi ? "शहर" : "City"}>
              {CITIES.map((c) => (
                <button key={c.id} type="button" className={s.chip} aria-pressed={c.id === city.id} onClick={() => pickCity(c.id)}>
                  {hi ? c.hi : c.en}
                </button>
              ))}
            </div>
          </div>
          <p className={s.hand} style={{ transform: "rotate(-2deg)" }}>switch to हिंदी on the card →</p>
        </div>

        <div className={s.card} lang={lang}>
          <div className={s.cardTop}>
            <p className={s.eyebrow} style={{ fontSize: 12, color: "#4A6178" }}>
              <span className={s.liveDot} aria-hidden="true" />
              {(hi ? city.hi : city.en) + " · " + (reading ? (reading.live ? t.live : t.demo) : t.loading)}
            </p>
            <div className={s.seg} role="group" aria-label="Language">
              <button type="button" aria-pressed={!hi} onClick={() => pickLang("en")}>EN</button>
              <button type="button" aria-pressed={hi} onClick={() => pickLang("hi")}>हिंदी</button>
            </div>
          </div>

          {!reading || !a || !v ? (
            <div aria-busy="true" aria-label={t.loading} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div className={s.skeleton} style={{ minHeight: 96 }} />
              <div className={s.stats}>{[0, 1, 2, 3].map((i) => <div key={i} className={s.skeleton} />)}</div>
              <div className={s.skeleton} style={{ minHeight: 140 }} />
            </div>
          ) : (
            <>
              <div className={s.verdict} style={{ "--tone": v.tone, "--bg": v.bg, "--fg": v.fg } as React.CSSProperties} aria-live="polite">
                <div style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 0 }}>
                  <p className={s.small}>{t.question}</p>
                  <p className={s.verdictTitle}>{(hi ? v.hi : v.en)[0]}</p>
                  <p className={s.small}>{a.lead ? a.lead[lang] : (hi ? v.hi : v.en)[1]}</p>
                </div>
                <span className={s.badge}>{v.badge[hi ? 1 : 0]}</span>
              </div>

              <div className={s.stats}>
                <div className={s.stat}>
                  <p className={s.eyebrow} style={{ fontSize: 10.5, color: "#4A6178" }}>{t.now}</p>
                  <p className={s.statValue}>{reading.now}°</p>
                  <p className={s.statNote}>{t.feels} {reading.feels}°</p>
                </div>
                <div className={s.stat}>
                  <p className={s.eyebrow} style={{ fontSize: 10.5, color: "#4A6178" }}>{t.low}</p>
                  <p className={s.statValue} style={{ color: "#2F6FAD" }}>{reading.low}°</p>
                  <p className={s.statNote}>{t.lowNote[lowIdx]}</p>
                </div>
                <div className={s.stat}>
                  <p className={s.eyebrow} style={{ fontSize: 10.5, color: "#4A6178" }}>{t.fog}</p>
                  <p className={s.statValue}>{reading.fog >= 1000 ? `${Math.round(reading.fog / 100) / 10}km` : `${Math.round(reading.fog)}m`}</p>
                  <p className={s.statNote}>{t.vis}</p>
                </div>
                <div className={s.stat}>
                  <p className={s.eyebrow} style={{ fontSize: 10.5, color: "#4A6178" }}>{t.air}</p>
                  <p className={s.statValue} style={reading.aqi > 150 ? { color: "#9A4B00" } : undefined}>{reading.aqi}</p>
                  <p className={s.statNote}>{t.aqiNote[aqiIdx]}</p>
                </div>
              </div>

              <div className={s.hours}>
                <p className={s.eyebrow} style={{ fontSize: 10.5, color: "#4A6178" }}>{t.hourly}</p>
                <div className={s.bars}>
                  {reading.hours.map((temp, i) => (
                    <div key={i} className={s.barCol}>
                      <span style={{ fontSize: 12, fontWeight: 700 }}>{temp}°</span>
                      <span className={`${s.bar} ${temp <= 4 ? s.barCold : ""}`} style={{ height: 22 + ((temp - minT) / span) * 44 }} />
                      <span style={{ fontSize: 11, color: "#4A6178" }}>{t.hours[i]}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className={s.tips}>
                <p>{t.care[reading.low <= 4 ? 0 : 1]}</p>
                {a.rest.map((r) => <p key={r.en}>{r[lang]}</p>)}
              </div>
            </>
          )}

          <div className={s.co}>
            <span style={{ color: "#E9A23B", fontSize: 18 }} aria-hidden="true">◆</span>
            <span>{t.co}</span>
          </div>
          <p className={s.small} style={{ fontSize: 12 }}>{reading?.live ? t.footLive : t.footDemo}</p>
        </div>
      </div>
    </section>
  );
}
