"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";
import {
  simulateProfileConversation,
  synthesizeSpeech,
  transcribeAudio,
  type CheckinOutcome,
  type ConversationTurn,
  type PreferredLanguage,
} from "@/features/saathi/api";

type Phase = "idle" | "speaking" | "recording" | "typing" | "thinking" | "done";

const MAX_RECORD_MS = 30000;
const SILENCE_MS = 2000;
const NO_SPEECH_MS = 5000;
const SPEECH_RMS = 0.04;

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
  onFinished,
}: {
  token: string;
  profileId: string;
  elderName: string;
  language: PreferredLanguage;
  coldNight: boolean;
  onFinished: () => void;
}) {
  const [phase, setPhase] = React.useState<Phase>("idle");
  const [turns, setTurns] = React.useState<ConversationTurn[]>([]);
  const [outcome, setOutcome] = React.useState<CheckinOutcome | null>(null);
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

  const switchLanguage = (next: PreferredLanguage) => {
    langRef.current = next;
    setLang(next);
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

  const reply = async (text: string) => {
    setPhase("thinking");
    setTyped("");
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language: langRef.current,
        turns: turnsRef.current,
        latest_user_utterance: text,
      });
      turnsRef.current = res.turns;
      setTurns(res.turns);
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

  const start = async () => {
    setError(null);
    setOutcome(null);
    typeMode.current = false;
    switchLanguage(language);
    setPhase("thinking");
    try {
      const res = await simulateProfileConversation(token, profileId, {
        language,
        turns: [],
        ...(coldNight ? { scenario: "cold_night" as const } : {}),
      });
      turnsRef.current = res.turns;
      setTurns(res.turns);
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

  return (
    <div className="space-y-3 rounded-xl border border-[var(--border)] p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" size="sm" onClick={() => void start()} disabled={busy}>
          Start voice check-in
        </Button>
        <span className="text-sm font-semibold text-[var(--muted-foreground)]" aria-live="polite">
          {phase === "speaking" && "Saathi is speaking…"}
          {phase === "recording" && "Listening…"}
          {phase === "thinking" && "Understanding…"}
          {phase === "typing" && `Type ${name}'s reply.`}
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
      {error && <p className="text-sm text-bad-text" role="alert">{error}</p>}
      {turns.length > 0 && (
        <ul className="space-y-1 text-sm" lang={lang === "hi" ? "hi" : "en"}>
          {turns.map((t, i) => (
            <li key={i}>
              <span className="font-semibold">{t.speaker === "assistant" ? "Saathi" : name}:</span> {t.text}
            </li>
          ))}
        </ul>
      )}
      {phase === "typing" && (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (typed.trim()) void reply(typed.trim());
          }}
        >
          <input
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            aria-label={`${name}'s reply`}
            lang={lang === "hi" ? "hi" : "en"}
            className="h-10 flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
          />
          <Button type="submit" size="sm" disabled={!typed.trim()}>Send</Button>
        </form>
      )}
    </div>
  );
}
