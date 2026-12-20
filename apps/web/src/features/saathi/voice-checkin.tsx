"use client";

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  simulateProfileConversation,
  synthesizeSpeech,
  transcribeAudio,
  type CheckinAnalysisResult,
  type CheckinOutcome,
  type ConversationTurn,
  type PreferredLanguage,
} from "@/features/saathi/api";

type Phase = "idle" | "speaking" | "recording" | "typing" | "thinking" | "done";

const MAX_RECORD_MS = 30000;
const SILENCE_MS = 2000;
const NO_SPEECH_MS = 5000;
const SPEECH_RMS = 0.04;

const QUICK_REPLIES: Record<PreferredLanguage, string[]> = {
  hi: [
    "Haan, main theek hoon",
    "बहुत ठंड लग रही है, हीटर खराब है",
    "Main gir gaya hoon, madad chahiye",
  ],
  en: [
    "Yes, I am feeling fine",
    "I am feeling very cold, heater is not working",
    "I fell down and need help",
  ],
};

function outcomeVariant(outcome: CheckinOutcome): "success" | "warning" | "danger" | "default" {
  if (outcome === "SAFE") return "success";
  if (outcome === "NEEDS_ASSISTANCE") return "warning";
  if (outcome === "EMERGENCY") return "danger";
  return "default";
}

function speakInBrowser(text: string, language: PreferredLanguage): Promise<void> {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) return resolve();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = language === "hi" ? "hi-IN" : "en-IN";
    utterance.onend = () => resolve();
    utterance.onerror = () => resolve();
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  });
}

export function VoiceCheckin({
  token,
  profileId,
  elderName,
  language,
  coldNight,
  onLanguageChange,
  onFinished,
}: {
  token: string;
  profileId: string;
  elderName: string;
  language: PreferredLanguage;
  coldNight: boolean;
  onLanguageChange?: (lang: PreferredLanguage) => void;
  onFinished: () => void;
}) {
  const [phase, setPhase] = React.useState<Phase>("idle");
  const [turns, setTurns] = React.useState<ConversationTurn[]>([]);
  const [outcome, setOutcome] = React.useState<CheckinOutcome | null>(null);
  const [analysis, setAnalysis] = React.useState<CheckinAnalysisResult | null>(null);
  const [analysisSource, setAnalysisSource] = React.useState<string | null>(null);
  const [typed, setTyped] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [level, setLevel] = React.useState(0);
  const [lang, setLang] = React.useState<PreferredLanguage>(language);
  const langRef = React.useRef<PreferredLanguage>(language);
  const cloud = React.useRef<boolean | null>(null);
  const recorder = React.useRef<MediaRecorder | null>(null);
  const turnsRef = React.useRef<ConversationTurn[]>([]);
  const typeMode = React.useRef(false);
  const doneSpeaking = React.useRef(false);
  const name = elderName.replace(/\s*\(demo\)\s*$/i, "");

  React.useEffect(() => {
    langRef.current = language;
    setLang(language);
  }, [language]);

  const switchLanguage = (next: PreferredLanguage) => {
    langRef.current = next;
    setLang(next);
    onLanguageChange?.(next);
  };

  const say = async (text: string) => {
    setPhase("speaking");
    if (cloud.current !== false) {
      try {
        const audio = new Audio(URL.createObjectURL(await synthesizeSpeech(token, text, langRef.current)));
        await new Promise<void>((resolve) => {
          audio.onended = () => resolve();
          audio.onerror = () => resolve();
          void audio.play().catch(() => resolve());
        });
        cloud.current = true;
        return;
      } catch {
        cloud.current = false;
      }
    }
    await speakInBrowser(text, langRef.current);
  };

  const record = async (): Promise<Blob | null> => {
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      return null;
    }
    const rec = new MediaRecorder(stream);
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    const samples = new Uint8Array(analyser.fftSize);
    const chunks: Blob[] = [];
    recorder.current = rec;
    doneSpeaking.current = false;
    setPhase("recording");
    return new Promise((resolve) => {
      const started = Date.now();
      let quietSince = started;
      let heard = false;
      let frame = 0;
      const tick = () => {
        analyser.getByteTimeDomainData(samples);
        let sum = 0;
        for (const v of samples) sum += (v - 128) ** 2;
        const rms = Math.sqrt(sum / samples.length) / 128;
        setLevel(Math.min(1, rms * 5));
        const now = Date.now();
        if (rms > SPEECH_RMS) {
          heard = true;
          quietSince = now;
        }
        const limit = heard ? SILENCE_MS : NO_SPEECH_MS;
        if (now - started >= MAX_RECORD_MS || now - quietSince >= limit) {
          if (rec.state === "recording") rec.stop();
          return;
        }
        frame = requestAnimationFrame(tick);
      };
      rec.ondataavailable = (e) => chunks.push(e.data);
      rec.onstop = () => {
        cancelAnimationFrame(frame);
        stream.getTracks().forEach((t) => t.stop());
        void ctx.close();
        setLevel(0);
        const keep = !typeMode.current && (heard || doneSpeaking.current);
        resolve(keep ? new Blob(chunks, { type: rec.mimeType }) : null);
      };
      rec.start();
      frame = requestAnimationFrame(tick);
    });
  };

  const listen = async () => {
    if (cloud.current && !typeMode.current) {
      const audio = await record();
      if (audio) {
        setPhase("thinking");
        try {
          const heard = await transcribeAudio(token, audio, langRef.current);
          if (heard.language && heard.language !== langRef.current) switchLanguage(heard.language);
          if (heard.text.trim()) return void (await reply(heard.text));
        } catch (err) {
          setError(err instanceof Error ? err.message : "Could not transcribe; please type the reply.");
        }
      }
    }
    setPhase("typing");
  };

  const sendTurn = async (payload: { latest_user_utterance?: string; dtmf_digit?: string }) => {
    if (recorder.current?.state === "recording") {
      typeMode.current = true;
      recorder.current.stop();
    }
    setPhase("thinking");
    setTyped("");
    setError(null);
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language: langRef.current,
        turns: turnsRef.current,
        ...payload,
      });
      turnsRef.current = res.turns;
      setTurns(res.turns);
      if (res.analysis) setAnalysis(res.analysis);
      if (res.analysis_source) setAnalysisSource(res.analysis_source);
      await say(res.assistant_reply);
      if (res.should_end_call) {
        setOutcome(res.final_outcome ?? null);
        setPhase("done");
        onFinished();
      } else {
        await listen();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice check-in failed.");
      setPhase("typing");
    }
  };

  const reply = async (text: string) => {
    await sendTurn({ latest_user_utterance: text });
  };

  const triggerSos = async () => {
    await sendTurn({ dtmf_digit: "9", latest_user_utterance: "SOS" });
  };

  const start = async () => {
    setError(null);
    setOutcome(null);
    setAnalysis(null);
    setAnalysisSource(null);
    turnsRef.current = [];
    setTurns([]);
    typeMode.current = false;
    setPhase("thinking");
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language: langRef.current,
        turns: [],
        ...(coldNight ? { scenario: "cold_night" as const } : {}),
      });
      turnsRef.current = res.turns;
      setTurns(res.turns);
      if (res.analysis) setAnalysis(res.analysis);
      if (res.analysis_source) setAnalysisSource(res.analysis_source);
      await say(res.assistant_reply);
      await listen();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice check-in failed.");
      setPhase("idle");
    }
  };

  const typeInstead = () => {
    typeMode.current = true;
    if (recorder.current?.state === "recording") recorder.current.stop();
    else if (phase !== "speaking" && phase !== "thinking") setPhase("typing");
  };

  const busy = phase !== "idle" && phase !== "done";
  const canReply = turns.length > 0 && phase !== "done";
  const inputDisabled = phase === "speaking" || phase === "thinking";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-4 py-3">
        <div className="flex flex-wrap items-center gap-3">
          <Button type="button" size="sm" onClick={() => void start()} disabled={busy}>
            {phase === "done" ? "Restart voice check-in" : "Start voice check-in"}
          </Button>
          <span className="text-sm font-semibold text-[var(--muted-foreground)]" aria-live="polite">
            {phase === "speaking" && "Saathi is speaking…"}
            {phase === "recording" && "Listening…"}
            {phase === "thinking" && "Understanding…"}
            {phase === "typing" && `Ready for ${name}'s reply`}
            {phase === "done" && outcome && `Outcome: ${outcome}`}
          </span>
          {phase === "recording" && (
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => {
                doneSpeaking.current = true;
                recorder.current?.stop();
              }}
            >
              Done speaking
            </Button>
          )}
          {busy && phase !== "typing" && (
            <Button type="button" size="sm" variant="secondary" onClick={typeInstead}>
              Type instead
            </Button>
          )}
        </div>

        <div
          role="group"
          aria-label="Conversation language"
          className="inline-flex items-center rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/60 p-0.5"
        >
          <button
            type="button"
            onClick={() => switchLanguage("hi")}
            aria-pressed={lang === "hi"}
            className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
              lang === "hi"
                ? "bg-[var(--accent)] text-white shadow-sm"
                : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            }`}
          >
            हिन्दी / Hindi
          </button>
          <button
            type="button"
            onClick={() => switchLanguage("en")}
            aria-pressed={lang === "en"}
            className={`rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
              lang === "en"
                ? "bg-[var(--accent)] text-white shadow-sm"
                : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
            }`}
          >
            English
          </button>
        </div>
      </div>

      {phase === "recording" && (
        <div
          role="meter"
          aria-label="Microphone level"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(level * 100)}
          className="h-2 w-full overflow-hidden rounded-full bg-ice"
        >
          <div className="h-full bg-blue transition-[width] duration-75" style={{ width: `${Math.round(level * 100)}%` }} />
        </div>
      )}

      {error && (
        <p className="rounded-lg border border-bad-line bg-bad-fill px-3 py-2 text-sm text-bad-text" role="alert">
          {error}
        </p>
      )}

      {(turns.length > 0 || analysis) && (
        <div className="space-y-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          {turns.length > 0 && (
            <div className="space-y-3" lang={lang === "hi" ? "hi" : "en"}>
              {turns.map((t, i) => {
                const isAssistant = t.speaker === "assistant";
                return (
                  <div
                    key={i}
                    className={
                      isAssistant
                        ? "rounded-xl border border-[var(--accent)]/20 bg-[var(--accent-soft)] px-4 py-3"
                        : "rounded-xl border border-[var(--border)] bg-white px-4 py-3"
                    }
                  >
                    <p
                      className={`text-[11px] font-bold uppercase tracking-wider ${
                        isAssistant ? "text-[var(--accent-strong)]" : "text-[var(--muted-foreground)]"
                      }`}
                    >
                      {isAssistant ? "SAATHI AI" : `${name.toUpperCase()} (SIMULATED)`}
                    </p>
                    <p className="mt-1 text-sm leading-relaxed text-[var(--foreground)]">{t.text}</p>
                  </div>
                );
              })}
            </div>
          )}

          {canReply && (
            <div className="space-y-2.5 pt-1">
              <form
                className="flex flex-wrap gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (typed.trim() && !inputDisabled) void reply(typed.trim());
                }}
              >
                <input
                  value={typed}
                  onChange={(e) => setTyped(e.target.value)}
                  disabled={inputDisabled}
                  placeholder={
                    lang === "hi"
                      ? "Type elder reply (e.g. 'Haan main theek hoon')"
                      : "Type elder reply (e.g. 'Yes, I am fine')"
                  }
                  aria-label={`${name}'s reply`}
                  lang={lang === "hi" ? "hi" : "en"}
                  className="h-10 min-w-[220px] flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
                />
                <Button type="submit" size="sm" disabled={inputDisabled || !typed.trim()}>
                  Send Reply
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  disabled={inputDisabled}
                  onClick={() => void triggerSos()}
                >
                  Trigger SOS (9)
                </Button>
              </form>

              <div className="flex flex-wrap gap-2">
                {QUICK_REPLIES[lang].map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    disabled={inputDisabled}
                    onClick={() => void reply(chip)}
                    className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/60 px-3 py-1.5 text-xs font-medium text-[var(--foreground)] transition-colors hover:bg-[var(--accent-soft)] disabled:opacity-50"
                  >
                    {chip}
                  </button>
                ))}
              </div>
            </div>
          )}

          {analysis && (
            <div className="space-y-2 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/40 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-bold text-[var(--foreground)]">AI Structured Analysis</span>
                <Badge variant={outcomeVariant(analysis.intent)}>{analysis.intent}</Badge>
                <Badge>Confidence: {Math.round(analysis.confidence * 100)}%</Badge>
                {analysisSource && <Badge>{analysisSource}</Badge>}
              </div>
              <p className="text-sm text-[var(--foreground)]">{analysis.conversation_summary}</p>
              <p className="text-xs font-medium text-[var(--muted-foreground)]">
                Next step: {analysis.recommended_next_step}
              </p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
