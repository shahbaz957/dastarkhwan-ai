"use client";
import { useEffect, useRef } from "react";
import type { VoiceInputLang, VoiceOutputLang } from "./languagePrefs";
import { cancelStreamingTts } from "./ttsStream";
import { useVoice } from "./useVoice";

type VoiceBridgeProps = {
  sessionId?: string;
  lastReplyText: string | null;
  lastReplySeq?: number;
  sttLang?: VoiceInputLang;
  ttsLang?: VoiceOutputLang;
  onTranscript: (text: string, opts?: { interrupted?: boolean }) => Promise<void>;
  onVoiceRating?: (rating: number, tags?: string[]) => Promise<void>;
  onSpeakingChange?: (speaking: boolean) => void;
  /** When false, parent plays TTS (e.g. sentence queue after WebSocket reply). */
  playReplyTts?: boolean;
  /** Parent TTS (WebSocket stream) — show Stop + block duplicate pending */
  agentVoiceBusy?: boolean;
  disabled?: boolean;
};

export function VoiceBridge({
  lastReplyText,
  lastReplySeq = 0,
  sttLang = "ur-PK",
  ttsLang = "ur-PK",
  onTranscript,
  onSpeakingChange,
  playReplyTts = true,
  agentVoiceBusy = false,
  disabled,
}: VoiceBridgeProps) {
  const pending = useRef(false);
  const send = useRef(onTranscript);
  const stopMicRef = useRef<() => void>(() => {});

  useEffect(() => {
    send.current = onTranscript;
  });

  const voice = useVoice({
    sttLang,
    ttsLang,
    onTranscript: async (text, meta) => {
      if (pending.current) return;
      pending.current = true;
      stopMicRef.current();
      try {
        await send.current(text, meta);
      } finally {
        pending.current = false;
      }
    },
  });
  const { state, error, interim, supported, start, stop, speak, stopSpeaking, clearError } = voice;

  useEffect(() => {
    stopMicRef.current = stop;
  }, [stop]);

  useEffect(() => {
    onSpeakingChange?.(state === "speaking");
  }, [state, onSpeakingChange]);

  useEffect(() => {
    if (!playReplyTts) {
      pending.current = false;
      return;
    }
    if (pending.current && lastReplyText) {
      pending.current = false;
      void speak(lastReplyText);
    }
  }, [lastReplyText, lastReplySeq, speak, playReplyTts]);

  const resetVoice = () => {
    pending.current = false;
    cancelStreamingTts();
    stopSpeaking();
    stop();
  };

  const handleMainButton = () => {
    if (state === "idle" && !agentVoiceBusy) {
      start();
    } else {
      resetVoice();
    }
  };

  const showStop =
    state === "speaking" || state === "listening" || agentVoiceBusy;

  const label = !supported
    ? "Voice N/A"
    : state === "listening"
      ? "Listening..."
      : state === "speaking"
        ? "Speaking..."
        : interim
          ? "Transcribing..."
          : "Voice";

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={
            !supported ||
            pending.current ||
            (Boolean(disabled) && state === "idle" && !agentVoiceBusy)
          }
          onClick={handleMainButton}
          className={`flex h-10 items-center gap-2 rounded-md px-4 text-xs font-semibold text-white shadow-xs transition-colors disabled:opacity-50 ${
            state === "listening"
              ? "animate-pulse bg-terracotta"
              : "bg-terracotta hover:bg-terracotta-dark"
          }`}
        >
          <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 10v2a7 7 0 01-14 0v-2M12 19v4m-4 0h8" />
          </svg>
          <span>{label}</span>
        </button>
        {showStop && (
          <button
            type="button"
            onClick={resetVoice}
            className="h-10 rounded-md border border-border-warm bg-surface-soft px-3.5 text-xs font-medium text-ink hover:bg-border-subtle"
          >
            Stop
          </button>
        )}
        {(error || agentVoiceBusy || Boolean(disabled)) && (
          <button
            type="button"
            onClick={() => {
              clearError();
              resetVoice();
              if (!disabled) start();
            }}
            className="h-10 rounded-md border border-border-warm bg-canvas px-3.5 text-xs font-medium text-terracotta hover:bg-brand-soft"
            title="Restart voice (mic + playback)"
          >
            Refresh
          </button>
        )}
      </div>
      {interim && <p className="max-w-56 text-caption italic text-ink-muted">{interim}</p>}
      {error && (
        <p role="alert" className="max-w-56 text-caption text-danger">
          {error}{" "}
          <button type="button" onClick={clearError} className="underline">
            dismiss
          </button>
        </p>
      )}
    </div>
  );
}
