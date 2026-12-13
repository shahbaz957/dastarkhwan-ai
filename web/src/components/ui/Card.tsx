import { cn } from "@/lib/cn";

type CardProps = React.HTMLAttributes<HTMLDivElement> & {
  variant?: "elevated" | "flat" | "soft" | "admin";
  padding?: "none" | "sm" | "md" | "lg";
};

const paddingMap = {
  none: "",
  sm: "p-4",
  md: "p-6",
  lg: "p-8",
};

export function Card({
  className,
  variant = "elevated",
  padding = "md",
  ...props
}: CardProps) {
  return (
    <div
      className={cn(
        paddingMap[padding],
        variant === "elevated" && "customer-card",
        variant === "flat" && "customer-card-flat shadow-2xs",
        variant === "soft" &&
          "rounded-md border border-border-warm bg-surface-soft",
        variant === "admin" && "admin-card",
        className
      )}
      {...props}
    />
  );
}