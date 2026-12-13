"use client";

import Link from "next/link";
import { cn } from "@/lib/cn";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "ghost"
  | "dark"
  | "agent"
  | "danger"
  | "outline"
  | "adminPrimary"
  | "adminSecondary";

export type ButtonSize = "sm" | "md" | "lg";

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-terracotta text-white shadow-sm hover:bg-terracotta-dark disabled:opacity-50",
  secondary:
    "border border-border-warm bg-surface text-ink shadow-2xs hover:border-terracotta hover:bg-canvas",
  ghost:
    "bg-transparent text-ink-muted hover:bg-canvas hover:text-ink",
  dark: "bg-ink text-white shadow-sm hover:bg-ink-hover",
  agent:
    "border border-agent-border bg-agent-soft text-agent shadow-2xs hover:bg-agent hover:text-white",
  danger:
    "border border-danger-border bg-danger-soft text-danger hover:bg-danger-soft disabled:opacity-50",
  outline:
    "border border-border-warm bg-surface text-ink font-bold hover:border-terracotta hover:text-terracotta",
  adminPrimary: "admin-btn-primary",
  adminSecondary: "admin-btn-secondary",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-3 py-1.5 text-xs",
  md: "px-4 py-2 text-xs sm:text-sm",
  lg: "px-6 py-3 text-xs font-bold",
};

const base =
  "inline-flex items-center justify-center gap-2 font-semibold transition-colors rounded-md disabled:cursor-not-allowed focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-terracotta";

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  fullWidth?: boolean;
  pill?: boolean;
};

export function Button({
  className,
  variant = "primary",
  size = "md",
  fullWidth,
  pill: _pill = false,
  type = "button",
  ...props
}: ButtonProps) {
  const isAdmin = variant === "adminPrimary" || variant === "adminSecondary";
  return (
    <button
      type={type}
      className={cn(
        isAdmin ? "" : base,
        variantClasses[variant],
        !isAdmin && sizeClasses[size],
        fullWidth && "w-full",
        className
      )}
      {...props}
    />
  );
}

type ButtonLinkProps = React.ComponentProps<typeof Link> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  pill?: boolean;
};

export function ButtonLink({
  className,
  variant = "primary",
  size = "md",
  pill: _pill = false,
  ...props
}: ButtonLinkProps) {
  return (
    <Link
      className={cn(
        base,
        variantClasses[variant],
        sizeClasses[size],
        className
      )}
      {...props}
    />
  );
}