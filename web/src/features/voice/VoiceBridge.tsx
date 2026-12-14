"use client";
import { useEffect, useRef, useState } from "react";
import type { VoiceInputLang, VoiceOutputLang } from "./languagePrefs";
import { cancelStreamingTts } from "./ttsStream";
import { cancelSyncedChunkTts } from "./syncedChunkTts";
import { cancelQueuedSpeech } from "./ttsQueue";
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
  /** Keep mic open and allow interrupting streamed agent TTS */
  duplex?: boolean;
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
  duplex = true,
  disabled,
}: VoiceBridgeProps) {
  const [review, setReview] = useState(true);
  const [draft, setDraft] = useState<{text: string; interrupted: boolean} | null>(null);
  const [sending, setSending] = useState(false);
  const pending = useRef(false);
  const micEngagedByUser = useRef(false);
  const send = useRef(onTranscript);
  const stopMicRef = useRef<() => void>(() => {});

  useEffect(() => {
    send.current = onTranscript;
  });

  const submit = async (text: string, meta: {interrupted: boolean}) => {
    if (pending.current || !text.trim()) return;
    pending.current = true;
    setSending(true);
    setDraft(null);
    stopMicRef.current();
    try { await send.current(text.trim(), meta); }
    finally { pending.current = false; setSending(false); }
  };
  const voice = useVoice({
    sttLang,
    ttsLang,
    duplex,
    onTranscript: async (text, meta) => {
      if (pending.current && !meta.interrupted) return;
      stopMicRef.current();
      if (review) {
        setDraft({ text, interrupted: meta.interrupted });
        return;
      }
      await submit(text, meta);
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
    if (
      duplex &&
      micEngagedByUser.current &&
      agentVoiceBusy &&
      state === "idle" &&
      !pending.current &&
      !disabled
    ) {
      start();
    }
  }, [duplex, agentVoiceBusy, state, start, disabled]);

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
    setDraft(null);
    pending.current = false;
    micEngagedByUser.current = false;
    cancelStreamingTts();
    cancelSyncedChunkTts();
    cancelQueuedSpeech();
    stopSpeaking();
    stop();
  };

  const handleMainButton = () => {
    if (state === "idle") {
      micEngagedByUser.current = true;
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
            sending || Boolean(draft) || pending.current ||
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
      <label className="flex items-center gap-1 text-caption text-ink-muted"><input type="checkbox" checked={review} disabled={state !== "idle" || sending || !!draft} onChange={(e) => setReview(e.target.checked)} /> Review transcript before sending</label>
      {draft && <div className="space-y-2 rounded-md border border-border-warm bg-canvas p-2">
        <textarea aria-label="Review transcript" dir="auto" value={draft.text} onChange={(e) => setDraft({...draft, text:e.target.value})} className="w-full rounded-md border border-border-warm bg-white p-2 text-sm" />
        <div className="flex gap-2">
          <button
            type="button"
            disabled={disabled || sending || !draft.text.trim()}
            onClick={() => void submit(draft.text, { interrupted: draft.interrupted })}
            className="rounded-md bg-terracotta px-3 py-1 text-xs text-white disabled:opacity-50"
          >
            Send
          </button>
          <button
            type="button"
            onClick={() => {
              setDraft(null);
              pending.current = false;
            }}
            className="text-xs text-ink-muted"
          >
            Discard
          </button>
        </div>
      </div>}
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
