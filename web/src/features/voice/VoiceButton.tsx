"use client";
import type { VoiceApi } from "./useVoice";

export default function VoiceButton({ voice }: { voice: VoiceApi })
{
  const { state, error, interim, supported, start, stop, stopSpeaking, clearError } = voice;
  const on = state !== "idle";
  const label = !supported ? "Voice not supported" : state === "listening" ? "Listening… tap to stop" : state === "speaking" ? "Speaking…" : "Tap to speak";
  return(
    <div className="flex flex-col gap-1">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={() => (on ? stop() : start())}
          disabled={!supported}
          aria-pressed={on}
          aria-label={label}
          className={`h-10 w-10 rounded-full border text-lg disabled:opacity-40 ${on ? "bg-red-600 text-white" : "bg-white text-black"}`}
        >
          "Mic"
        </button>
        {state === "speaking" && (
          <button type="button" onClick={stopSpeaking} className="rounded border px-3 py-1 text-sm">
            Stop
          </button>
        )}
        <span className="text-sm text-zinc-600">{label}</span>
      </div>
      {interim && <p className="text-sm italic text-zinc-500">{interim}</p>}
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}{" "}
          <button type="button" onClick={clearError} className="underline">
            dismiss
          </button>
        </p>
      )}
    </div>
  );
}
