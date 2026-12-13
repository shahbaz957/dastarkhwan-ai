import { cn } from "@/lib/cn";

export type CustomerBadgeTone =
  | "neutral"
  | "brand"
  | "success"
  | "danger"
  | "warn"
  | "live"
  | "mock";

const customerTones: Record<CustomerBadgeTone, string> = {
  neutral: "bg-surface-soft text-ink-muted border-border-warm",
  brand: "bg-brand-soft text-terracotta border-border-warm",
  success: "bg-success-soft text-emerald-brand border-border-warm",
  danger: "bg-danger-soft text-danger border-danger-border",
  warn: "bg-warn-soft text-warn-text border-warn-border",
  live: "bg-success-soft text-emerald-brand",
  mock: "bg-brand-soft text-terracotta",
};

export function Badge({
  className,
  tone = "neutral",
  dot,
  children,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  tone?: CustomerBadgeTone;
  dot?: boolean;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md border px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
        customerTones[tone],
        className
      )}
      {...props}
    >
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 shrink-0 rounded-md",
            tone === "mock" || tone === "brand"
              ? "bg-terracotta"
              : tone === "live" || tone === "success"
                ? "bg-emerald-brand"
                : "bg-ink-muted"
          )}
        />
      )}
      {children}
    </span>
  );
}

/** Pill for nav / filters — slightly larger than Badge */
export function Pill({
  className,
  active,
  children,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { active?: boolean }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-semibold transition-colors",
        active
          ? "bg-brand-soft text-terracotta"
          : "text-ink-muted",
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}