"use client";

import { useEffect, useState } from "react";
import type { AgentActivityStep } from "@/lib/chatWs";
import { cn } from "@/lib/cn";

type AgentThinkingBubbleProps = {
  steps: AgentActivityStep[];
  startedAt: number | null;
  voicePhase: "idle" | "preparing" | "playing";
  defaultOpen?: boolean;
};

export function AgentThinkingBubble({
  steps,
  startedAt,
  voicePhase,
  defaultOpen = true,
}: AgentThinkingBubbleProps) {
  const [open, setOpen] = useState(defaultOpen);
  const [elapsed, setElapsed] = useState(0);

  useEffect(() => {
    if (!startedAt) return;
    const tick = () => setElapsed(Math.floor((Date.now() - startedAt) / 1000));
    tick();
    const id = window.setInterval(tick, 500);
    return () => clearInterval(id);
  }, [startedAt]);

  const ordered = steps.filter(
    (s, i, arr) => arr.findIndex((x) => x.id === s.id) === i
  );

  const headline =
    voicePhase === "playing"
      ? "Speaking"
      : voicePhase === "preparing"
        ? "Preparing voice"
        : "Working";

  return (
    <div className="flex flex-col items-start">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="group flex items-center gap-2 rounded-md px-1 py-1 text-left text-xs font-medium text-ink-muted transition-colors hover:text-ink"
      >
        <span className="flex h-6 w-6 items-center justify-center rounded-md bg-agent-soft text-agent">
          <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
            <path d="M12 2l1.2 3.6L17 7l-3.6 1.2L12 12l-1.2-3.8L7 7l3.8-1.4L12 2zm0 12l1 3 3 1-3 1-1 3-1-3-3-1 3-1 1-3z" />
          </svg>
        </span>
        <span>
          {headline}
          {startedAt != null && elapsed > 0 ? ` · ${elapsed}s` : ""}
        </span>
        <svg
          className={cn(
            "h-3.5 w-3.5 transition-transform text-ink-faint",
            open && "rotate-180"
          )}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {open && ordered.length > 0 && (
        <div className="mt-1.5 max-w-[85%] rounded-md border border-border-warm bg-surface-soft/90 px-3.5 py-2.5 text-xs text-ink-muted">
          <ul className="space-y-1.5">
            {ordered.map((step) => (
              <li key={step.id} className="flex items-start gap-2">
                <span
                  className={cn(
                    "mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full",
                    step.status === "done" ? "bg-emerald-brand" : "animate-pulse bg-agent"
                  )}
                />
                <span
                  className={cn(
                    step.status === "active" && "font-medium text-ink"
                  )}
                >
                  {step.label}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}