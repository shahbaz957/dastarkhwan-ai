import { cn } from "@/lib/cn";

export function Spinner({
  className,
  size = "md",
}: {
  className?: string;
  size?: "sm" | "md" | "lg";
}) {
  const sizes = {
    sm: "h-5 w-5 border-2",
    md: "h-8 w-8 border-4",
    lg: "h-10 w-10 border-4",
  };
  return (
    <span
      className={cn(
        "inline-block animate-spin rounded-full border-border-warm border-t-terracotta",
        sizes[size],
        className
      )}
      aria-hidden
    />
  );
}