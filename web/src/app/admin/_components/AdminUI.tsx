"use client";

import React from "react";
import { Button } from "@/components/ui/Button";
import { Spinner } from "@/components/ui/Spinner";

export function PageHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
      <div>
        <h2 className="text-2xl sm:text-3xl font-bold text-admin-text">
          {title}
        </h2>
        {subtitle && (
          <p className="text-base text-admin-text-muted mt-1">{subtitle}</p>
        )}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function LoadingState({ label = "Loading data..." }: { label?: string }) {
  return (
    <div className="space-y-6" aria-busy="true" aria-label={label}>
      <div className="flex items-center justify-between gap-4">
        <div className="space-y-2">
          <div className="h-7 w-52 rounded-md bg-admin-surface-muted animate-pulse" />
          <div className="h-4 w-72 rounded-md bg-admin-surface-muted animate-pulse" />
        </div>
        <div className="inline-flex items-center gap-2 rounded-md border border-admin-border bg-admin-surface px-3 py-1.5 text-sm font-medium text-admin-text-muted">
          <Spinner className="h-4 w-4 border-admin-border border-t-admin-brand" />
          <span>{label}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {[0, 1, 2, 3].map((idx) => (
          <div key={idx} className="admin-card p-5 space-y-3 animate-pulse">
            <div className="h-3.5 w-24 rounded bg-admin-surface-muted" />
            <div className="h-8 w-20 rounded bg-admin-surface-muted" />
            <div className="h-3 w-32 rounded bg-admin-surface-muted" />
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {[0, 1].map((idx) => (
          <div key={idx} className="admin-card p-6 space-y-3 animate-pulse">
            <div className="h-5 w-40 rounded bg-admin-surface-muted" />
            <div className="h-10 w-full rounded bg-admin-surface-muted" />
            <div className="h-10 w-5/6 rounded bg-admin-surface-muted" />
            <div className="h-10 w-2/3 rounded bg-admin-surface-muted" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <div className="admin-card p-10 text-center">
      <p className="text-xl font-semibold text-admin-text">{title}</p>
      {description && (
        <p className="text-base text-admin-text-muted mt-1">{description}</p>
      )}
    </div>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="rounded-md border border-admin-danger-border bg-admin-danger-bg p-6 text-center">
      <p className="text-lg font-bold text-admin-danger-text">
        Something went wrong
      </p>
      <p className="text-base text-admin-danger-text mt-1 mb-4">{message}</p>
      <Button variant="adminPrimary" onClick={onRetry}>
        Retry
      </Button>
    </div>
  );
}

type BadgeTone = "neutral" | "info" | "warn" | "success" | "danger";

const TONE_MAP: Record<BadgeTone, string> = {
  neutral: "bg-admin-surface-muted text-admin-text border-admin-border",
  info: "bg-admin-info-bg text-admin-info-text border-admin-info-border",
  warn: "bg-admin-warn-bg text-admin-warn-text border-admin-warn-border",
  success: "bg-admin-success-bg text-admin-success-text border-admin-success-border",
  danger: "bg-admin-danger-bg text-admin-danger-text border-admin-danger-border",
};

export function StatusBadge({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-3 py-1 text-sm font-semibold capitalize ${TONE_MAP[tone]}`}
    >
      {label.replace(/_/g, " ")}
    </span>
  );
}

export function getStatusTone(status: string): BadgeTone {
  switch (status.toLowerCase()) {
    case "placed":
    case "scheduled":
    case "draft":
    case "pending":
      return "warn";
    case "accepted":
    case "preparing":
    case "confirmed":
      return "info";
    case "ready":
    case "ready_for_pickup":
    case "completed":
    case "picked_up":
    case "approved":
    case "received":
      return "success";
    case "cancelled":
    case "no_show":
    case "rejected":
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}

export function StatCard({
  label,
  value,
  hint,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  hint?: string;
  tone?: BadgeTone;
}) {
  const accent =
    tone === "danger"
      ? "border-l-4 border-l-admin-danger-text"
      : tone === "warn"
        ? "border-l-4 border-l-admin-warn-text"
        : tone === "success"
          ? "border-l-4 border-l-admin-success-text"
          : "";

  return (
    <div className={`admin-card p-5 ${accent}`}>
      <p className="text-sm font-semibold uppercase tracking-wide text-admin-text-muted">
        {label}
      </p>
      <p className="text-3xl font-bold text-admin-text mt-2">{value}</p>
      {hint && <p className="text-sm text-admin-text-muted mt-1">{hint}</p>}
    </div>
  );
}
