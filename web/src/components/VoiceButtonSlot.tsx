"use client";

import { useState } from "react";
import type { VoiceBridgeProps } from "@/types/customer";

/**
 * Day 1 Voice Placeholder Slot.
 * Day 2 Integration: Replace the body of this component (or swap it in ChatPanel)
 * with Hafiz Talal's module from `@/features/voice/...` using the exact same props:
 *   - sessionId
 *   - lastReplyText (for TTS playback)
 *   - onTranscript(text, { interrupted })  <-- Faizan remains the ONLY POST /chat sender
 *   - onVoiceRating(rating, tags)
 */
export function VoiceButtonSlot({
  lastReplyText,
  onTranscript,
  disabled,
}: VoiceBridgeProps) {
  const [voiceState, setVoiceState] = useState<"idle" | "listening">("idle");

  const handleFakeMicClick = async () => {
    if (disabled) return;
    if (voiceState === "idle") {
      setVoiceState("listening");
      // Simulates a customer speaking an Urdu-English order
      setTimeout(async () => {
        setVoiceState("idle");
        await onTranscript("ek chicken karahi half aur 2 naan", {
          interrupted: false,
        });
      }, 900);
    } else {
      setVoiceState("idle");
    }
  };

  const handleSimulateBargeIn = async () => {
    if (disabled) return;
    await onTranscript("Wait, Deal 2 with Pepsi instead of 7up, kam mirch", {
      interrupted: true,
    });
  };

  return (
    <div className="flex items-center gap-1.5">
      <button
        type="button"
        disabled={disabled}
        onClick={handleFakeMicClick}
        title={
          lastReplyText
            ? "Voice placeholder (Day 2: Hafiz Talal's STT/TTS plugs here)"
            : "Click to test simulated voice input"
        }
        className={`flex h-10 items-center gap-1.5 rounded-xl px-3 text-xs font-semibold transition-colors disabled:opacity-50 ${
          voiceState === "listening"
            ? "bg-red-600 text-white animate-pulse"
            : "border border-zinc-300 bg-zinc-50 text-zinc-800 hover:bg-zinc-100"
        }`}
      >
        <svg
          className="h-4 w-4"
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 1a3 3 0 00-3 3v8a3 3 0 006 0V4a3 3 0 00-3-3z"
          />
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M19 10v2a7 7 0 01-14 0v-2M12 19v4m-4 0h8"
          />
        </svg>
        <span className="hidden sm:inline">
          {voiceState === "listening" ? "Listening..." : "Voice"}
        </span>
      </button>

      {/* Quick test button for Module 1 (Barge-in interrupted: true) */}
      <button
        type="button"
        disabled={disabled}
        onClick={handleSimulateBargeIn}
        title="Simulate voice interruption (barge-in: interrupted=true)"
        className="rounded-xl border border-amber-200 bg-amber-50 px-2.5 py-2 text-[11px] font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-50"
      >
        Barge-in
      </button>
    </div>
  );
}