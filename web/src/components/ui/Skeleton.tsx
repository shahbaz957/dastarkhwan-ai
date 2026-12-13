import { cn } from "@/lib/cn";

export function Skeleton({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("animate-pulse rounded-md bg-border-warm", className)}
      {...props}
    />
  );
}

export function CardSkeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "rounded-md border border-border-warm bg-surface p-6",
        className
      )}
    >
      <Skeleton className="mb-4 h-6 w-40" />
      <Skeleton className="h-24 w-full rounded-md" />
    </div>
  );
}