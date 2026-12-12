"use client";
import { useEffect, useRef } from "react";
import { useVoice } from "./useVoice";

type VoiceBridgeProps = {
  sessionId?: string;
  lastReplyText: string | null;
  onTranscript: (text: string, opts?: { interrupted?: boolean }) => Promise<void>;
  onVoiceRating?: (rating: number, tags?: string[]) => Promise<void>;
  disabled?: boolean;
};

export function VoiceBridge({ lastReplyText, onTranscript, disabled }: VoiceBridgeProps) {
  const pending = useRef(false);
  const send = useRef(onTranscript);

  useEffect(() => {
    send.current = onTranscript;
  });

  const voice = useVoice({
    onTranscript: async (text, meta) => {
      pending.current = true;
      try {
        await send.current(text, meta);
      } catch {
        pending.current = false;
      }
    },
  });
  const { state, error, interim, supported, start, stop, speak, stopSpeaking, clearError } = voice;

  useEffect(() => {
    if (pending.current && lastReplyText) {
      pending.current = false;
      void speak(lastReplyText);
    }
  }, [lastReplyText, speak]);

  const label = !supported
    ? "Voice N/A"
    : state === "listening"
      ? "Listening..."
      : state === "speaking"
        ? "Speaking..."
        : "Voice";

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={!supported || (Boolean(disabled) && state === "idle")}
          onClick={() => (state === "idle" ? start() : stop())}
          className={`flex h-10 items-center gap-2 rounded-full px-4 text-xs font-semibold text-white shadow-xs transition-colors disabled:opacity-50 ${
            state === "listening" ? "animate-pulse bg-[#C2410C]" : "bg-[#D97706] hover:bg-[#B45309]"
          }`}
        >
          <svg className="h-4 w-4 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z" />
            <path strokeLinecap="round" strokeLinejoin="round" d="M19 10v2a7 7 0 01-14 0v-2M12 19v4m-4 0h8" />
          </svg>
          <span>{label}</span>
        </button>
        {state === "speaking" && (
          <button
            type="button"
            onClick={stopSpeaking}
            className="h-10 rounded-full border border-[#EAE2D6] bg-[#F6F2EB] px-3.5 text-xs font-medium text-[#6B6258] hover:bg-[#EDE6DA]"
          >
            Stop
          </button>
        )}
      </div>
      {interim && <p className="max-w-56 text-[11px] italic text-[#6B6258]">{interim}</p>}
      {error && (
        <p role="alert" className="max-w-56 text-[11px] text-red-700">
          {error}{" "}
          <button type="button" onClick={clearError} className="underline">
            dismiss
          </button>
        </p>
      )}
    </div>
  );
}
