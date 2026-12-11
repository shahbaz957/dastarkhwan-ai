"use client";

import { useState } from "react";
import type { VoiceBridgeProps } from "@/types/customer";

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
    <div className="flex items-center gap-2">
      <button
        type="button"
        disabled={disabled}
        onClick={handleFakeMicClick}
        title={
          lastReplyText
            ? "Voice placeholder (Hafiz Talal's STT/TTS plugs here)"
            : "Click to test simulated voice input"
        }
        className={`flex h-10 items-center gap-2 rounded-full px-4 text-xs font-semibold text-white shadow-xs transition-colors disabled:opacity-50 ${
          voiceState === "listening"
            ? "animate-pulse bg-[#C2410C]"
            : "bg-[#D97706] hover:bg-[#B45309]"
        }`}
      >
        <svg
          className="h-4 w-4 shrink-0"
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
        <span>{voiceState === "listening" ? "Listening..." : "Voice"}</span>
      </button>

      <button
        type="button"
        disabled={disabled}
        onClick={handleSimulateBargeIn}
        title="Simulate voice interruption (barge-in: interrupted=true)"
        className="h-10 rounded-full border border-[#EAE2D6] bg-[#F6F2EB] px-3.5 text-xs font-medium text-[#6B6258] transition-colors hover:bg-[#EDE6DA] disabled:opacity-50"
      >
        Barge-in
      </button>
    </div>
  );
}