"use client";
import type { VoiceApi } from "./useVoice";

export default function VoiceButton({ voice }: { voice: VoiceApi }) {
  const { state, error, interim, supported, start, stop, stopSpeaking, clearError } = voice;
  const on = state !== "idle";
  const label = !supported ? "Voice not supported" : state === "listening" ? "Listening… tap to stop" : state === "speaking" ? "Speaking…" : "Tap to speak";

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => {
            if (on) {
              stopSpeaking();
              stop();
            } else {
              start();
            }
          }}
          disabled={!supported}
          aria-pressed={on}
          aria-label={label}
          className={`h-10 w-10 rounded-md border border-border-warm text-lg disabled:opacity-40 ${on ? "bg-terracotta text-white" : "bg-surface text-ink"}`}
        >
          <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true" className="mx-auto">
            <path d="M12 14a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v6a3 3 0 0 0 3 3Zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.92V21h2v-3.08A7 7 0 0 0 19 11h-2Z" />
          </svg>
        </button>
        {state === "speaking" && (
          <button type="button" onClick={stopSpeaking} className="rounded border px-3 py-1 text-sm">
            Stop
          </button>
        )}
        <span className="text-sm text-ink-muted">{label}</span>
      </div>
      {interim && <p className="text-sm italic text-ink-muted">{interim}</p>}
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}{" "}
          <button type="button" onClick={clearError} className="underline">
            dismiss
          </button>
        </p>
      )}
    </div>
  );
}
