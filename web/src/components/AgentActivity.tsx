"use client";

import type { AgentActivityStep } from "@/lib/chatWs";
import { cn } from "@/lib/cn";

type AgentActivityProps = {
  steps: AgentActivityStep[];
  visible: boolean;
  voicePhase?: "idle" | "preparing" | "playing";
};

export function AgentActivity({ steps, visible, voicePhase = "idle" }: AgentActivityProps) {
  if (!visible || steps.length === 0) return null;

  const ordered = dedupeSteps(steps);

  return (
    <div
      className="border-b border-border-warm bg-canvas/80 px-5 py-3 backdrop-blur-sm"
      aria-live="polite"
      aria-busy={visible}
    >
      <p className="mb-2 text-[10px] font-bold tracking-widest text-ink-muted uppercase">
        Agent activity
      </p>
      <ol className="flex flex-col gap-1.5">
        {ordered.map((step, i) => {
          const isLast = i === ordered.length - 1;
          const active = step.status === "active" && isLast;
          return (
            <li
              key={`${step.id}-${i}`}
              className={cn(
                "flex items-center gap-2.5 text-xs transition-opacity",
                step.status === "done" && !isLast ? "text-ink-muted opacity-70" : "text-ink"
              )}
            >
              <span
                className={cn(
                  "flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-bold",
                  active
                    ? "animate-pulse border-agent bg-agent-soft text-agent"
                    : step.status === "done"
                      ? "border-emerald-brand bg-emerald-brand/10 text-emerald-brand"
                      : "border-border-warm bg-surface-soft text-ink-muted"
                )}
              >
                {step.status === "done" ? "✓" : "·"}
              </span>
              <span className={cn(active && "font-semibold")}>{step.label}</span>
            </li>
          );
        })}
        {voicePhase === "preparing" && (
          <li className="flex items-center gap-2.5 text-xs font-semibold text-agent">
            <span className="h-5 w-5 shrink-0 animate-pulse rounded-full border border-agent bg-agent-soft" />
            Preparing voice…
          </li>
        )}
        {voicePhase === "playing" && (
          <li className="flex items-center gap-2.5 text-xs font-semibold text-terracotta">
            <span className="h-5 w-5 shrink-0 animate-pulse rounded-full border border-terracotta bg-brand-soft" />
            Speaking…
          </li>
        )}
      </ol>
    </div>
  );
}

function dedupeSteps(steps: AgentActivityStep[]): AgentActivityStep[] {
  const out: AgentActivityStep[] = [];
  for (const s of steps) {
    const prev = out[out.length - 1];
    if (prev && prev.id === s.id && prev.status === s.status) continue;
    out.push(s);
  }
  return out.slice(-6);
}