import { cn } from "@/lib/cn";
import { Button } from "./Button";

export type AlertTone = "error" | "success" | "warn" | "info";

const tones: Record<AlertTone, string> = {
  error: "border-danger-border bg-danger-soft text-danger",
  success: "border-emerald-brand/30 bg-success-soft text-emerald-brand",
  warn: "border-warn-border bg-warn-soft text-warn-text",
  info: "border-border-warm bg-surface-soft text-ink-muted",
};

export function Alert({
  className,
  tone = "info",
  title,
  children,
  onRetry,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & {
  tone?: AlertTone;
  title?: string;
  onRetry?: () => void;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className={cn(
        "rounded-md border p-6 text-center",
        tones[tone],
        className
      )}
      {...props}
    >
      {title && <p className="text-sm font-semibold">{title}</p>}
      {children && (
        <p className={cn("text-sm", title && "mt-1")}>{children}</p>
      )}
      {onRetry && (
        <Button
          variant={tone === "error" ? "danger" : "primary"}
          size="sm"
          className="mt-3"
          onClick={onRetry}
        >
          Retry
        </Button>
      )}
    </div>
  );
}