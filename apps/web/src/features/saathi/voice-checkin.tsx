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
  language,
  coldNight,
  onFinished,
}: {
  token: string;
  profileId: string;
  language: PreferredLanguage;
  coldNight: boolean;
  onFinished: () => void;
}) {
  const [phase, setPhase] = React.useState<Phase>("idle");
  const [turns, setTurns] = React.useState<ConversationTurn[]>([]);
  const [outcome, setOutcome] = React.useState<CheckinOutcome | null>(null);
  const [typed, setTyped] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const cloud = React.useRef<boolean | null>(null);
  const recorder = React.useRef<MediaRecorder | null>(null);
  const turnsRef = React.useRef<ConversationTurn[]>([]);

  const say = async (text: string) => {
    setPhase("speaking");
    if (cloud.current !== false) {
      try {
        const audio = new Audio(URL.createObjectURL(await synthesizeSpeech(token, text, language)));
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
    await speakInBrowser(text, language);
  };

  const record = async (): Promise<Blob | null> => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.current = rec;
      setPhase("recording");
      return await new Promise((resolve) => {
        rec.ondataavailable = (e) => chunks.push(e.data);
        rec.onstop = () => {
          stream.getTracks().forEach((t) => t.stop());
          resolve(new Blob(chunks, { type: rec.mimeType }));
        };
        rec.start();
        setTimeout(() => rec.state === "recording" && rec.stop(), MAX_RECORD_MS);
      });
    } catch {
      return null;
    }
  };

  const listen = async () => {
    if (cloud.current) {
      const audio = await record();
      if (audio) {
        setPhase("thinking");
        try {
          const { text } = await transcribeAudio(token, audio, language);
          if (text.trim()) return void (await reply(text));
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
        language,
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

  const busy = phase !== "idle" && phase !== "done";

  return (
    <div className="space-y-3 rounded-xl border border-[var(--border)] p-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" size="sm" onClick={() => void start()} disabled={busy}>
          Start voice check-in
        </Button>
        <span className="text-sm text-[var(--muted-foreground)]" aria-live="polite">
          {phase === "speaking" && "Saathi is speaking…"}
          {phase === "recording" && "Listening… speak your reply (max 30 s)."}
          {phase === "thinking" && "Working…"}
          {phase === "typing" && (cloud.current ? "Type the reply." : "Browser voice mode: type the elder's reply.")}
          {phase === "done" && outcome && `Outcome: ${outcome}`}
        </span>
        {phase === "recording" && (
          <Button type="button" size="sm" variant="outline" onClick={() => recorder.current?.stop()}>
            Stop recording
          </Button>
        )}
      </div>
      {error && <p className="text-sm text-[#8C2A1C]" role="alert">{error}</p>}
      {turns.length > 0 && (
        <ul className="space-y-1 text-sm">
          {turns.map((t, i) => (
            <li key={i}>
              <span className="font-semibold">{t.speaker === "assistant" ? "Saathi" : "Elder"}:</span> {t.text}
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
            aria-label="Elder reply"
            className="h-10 flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 text-sm"
          />
          <Button type="submit" size="sm" disabled={!typed.trim()}>Send</Button>
        </form>
      )}
    </div>
  );
}
