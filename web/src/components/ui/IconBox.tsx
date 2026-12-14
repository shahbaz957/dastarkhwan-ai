import { cn } from "@/lib/cn";

type IconBoxTone = "brand" | "soft" | "inverse";

const tones: Record<IconBoxTone, string> = {
  brand: "bg-brand-soft text-terracotta",
  soft: "bg-surface-soft text-terracotta",
  inverse: "bg-white/15 text-white",
};

export function IconBox({
  className,
  tone = "brand",
  children,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: IconBoxTone }) {
  return (
    <span
      className={cn(
        "flex h-10 w-10 shrink-0 items-center justify-center rounded-md",
        tones[tone],
        className
      )}
      {...props}
    >
      {children}
    </span>
  );
}