"use client";

import { useCallback, useEffect, useState } from "react";
import { getHandoffs, handleHandoff } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type HandoffCase = Awaited<ReturnType<typeof getHandoffs>>[number] & {
  handoff_id?: string;
  status?: string;
  transcript?: string[];
  summary?: string;
  staff_reply?: string;
};

export default function HandoffsPage() {
  const [cases, setCases] = useState<HandoffCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getHandoffs();
      setCases(
        res.map((c, idx) => ({
          ...c,
          handoff_id: (c as HandoffCase).handoff_id || `ho_${301 + idx}`,
          status: (c as HandoffCase).status || "pending",
        }))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load handoffs");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function onAction(
    handoffId: string,
    action: "approve" | "reject" | "modify"
  ) {
    setBusyId(handoffId);
    try {
      const res = await handleHandoff(handoffId, { action });
      setCases((prev) =>
        prev.map((c) =>
          c.handoff_id === handoffId
            ? { ...c, status: res.status, staff_reply: res.reply_text }
            : c
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to process handoff"
      );
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <LoadingState label="Loading handoff inbox..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (cases.length === 0) {
    return (
      <EmptyState
        title="No handoff cases"
        description="When the AI agent needs staff help, cases appear here with full transcript and cart."
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Handoff Inbox"
        subtitle="Review transcript and cart so the customer never repeats themselves"
      />

      <div className="space-y-5">
        {cases.map((c) => {
          const id = c.handoff_id || c.session_id;
          return (
            <article key={id} className="admin-card p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-xl font-bold text-admin-text">
                    Case #{id}
                  </span>
                  <span className="ml-3 text-base text-admin-text-muted">
                    Session: {c.session_id}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={c.handoff_reason} tone="warn" />
                  <StatusBadge
                    label={c.status || "pending"}
                    tone={getStatusTone(c.status || "pending")}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div className="rounded-lg bg-admin-surface-muted p-4 space-y-2">
                  <p className="text-sm font-bold uppercase text-admin-text-muted">
                    Transcript / Context
                  </p>
                  <p className="text-base text-admin-text">
                    {c.summary || c.reply_text}
                  </p>
                  {c.transcript && c.transcript.length > 0 && (
                    <ul className="space-y-1 text-sm text-admin-text-muted pt-2 border-t border-admin-border">
                      {c.transcript.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-lg border border-admin-border p-4 space-y-2">
                  <p className="text-sm font-bold uppercase text-admin-text-muted">
                    Customer Cart
                  </p>
                  <ul className="space-y-1.5 text-base">
                    {c.cart.items.map((item, i) => (
                      <li
                        key={`${item.item_id}-${i}`}
                        className="flex justify-between font-medium"
                      >
                        <span>
                          {item.qty}× {item.name}
                        </span>
                        <span>Rs. {item.line_total}</span>
                      </li>
                    ))}
                  </ul>
                  <p className="text-lg font-bold pt-2 border-t border-admin-border flex justify-between">
                    <span>Total</span>
                    <span>Rs. {c.cart.total}</span>
                  </p>
                </div>
              </div>

              {c.staff_reply && (
                <div className="rounded-lg border border-admin-success-border bg-admin-success-bg px-4 py-2.5 text-base font-semibold text-admin-success-text">
                  Customer resumed: &ldquo;{c.staff_reply}&rdquo;
                </div>
              )}

              <div className="flex flex-wrap gap-3 pt-2">
                <button
                  onClick={() => onAction(id, "approve")}
                  disabled={busyId === id}
                  className="admin-btn-primary"
                >
                  Approve &amp; Resume
                </button>
                <button
                  onClick={() => onAction(id, "modify")}
                  disabled={busyId === id}
                  className="admin-btn-secondary"
                >
                  Modify
                </button>
                <button
                  onClick={() => onAction(id, "reject")}
                  disabled={busyId === id}
                  className="admin-btn-secondary"
                >
                  Reject
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
}
