"use client";

import { useCallback, useEffect, useState } from "react";
import {
  FeedbackRecord,
  getAdminFeedback,
  getFailures,
  updateFeedbackStatus,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatCard,
  StatusBadge,
} from "../_components/AdminUI";

type FailuresData = Awaited<ReturnType<typeof getFailures>>;

export default function FeedbackFailuresPage() {
  const [data, setData] = useState<FailuresData | null>(null);
  const [reviews, setReviews] = useState<FeedbackRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [res, fbRes] = await Promise.all([
        getFailures(),
        getAdminFeedback().catch(() => ({ feedback: [] })),
      ]);
      setData(res);
      setReviews(fbRes.feedback || []);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load feedback data"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function setStatus(id: number, status: "reviewed" | "resolved") {
    setBusyId(id);
    try {
      const updated = await updateFeedbackStatus(id, status);
      setReviews((prev) => prev.map((r) => (r.id === id ? updated : r)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update feedback");
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <LoadingState label="Loading feedback and failures..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <EmptyState title="No feedback data available" />;

  const entries = Object.entries(data.failures_by_category);
  const totalFailures = entries.reduce((sum, [, count]) => sum + count, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Feedback & Failure Analysis"
        subtitle="Customer rating average, individual reviews, and conversation failure breakdown"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <StatCard
          label="Customer Feedback Average"
          value={`${data.feedback_average} / 5`}
          tone="success"
        />
        <StatCard
          label="Total Logged Failures"
          value={totalFailures}
          tone={totalFailures > 0 ? "warn" : "neutral"}
        />
      </div>

      <section className="admin-card p-6">
        <h3 className="text-xl font-bold text-admin-text mb-4">
          Failures by Category
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {entries.map(([category, count]) => (
            <div
              key={category}
              className={`rounded-md border p-4 ${
                count > 0
                  ? "border-admin-warn-border bg-admin-warn-bg/50"
                  : "border-admin-border bg-admin-surface-muted/40"
              }`}
            >
              <p className="text-sm font-bold uppercase text-admin-text-muted">
                {category.replace(/_/g, " ")}
              </p>
              <p className="text-3xl font-bold text-admin-text mt-1">{count}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="admin-card p-6 space-y-4">
        <h3 className="text-xl font-bold text-admin-text">
          Individual Customer Reviews
        </h3>
        {reviews.length === 0 ? (
          <p className="text-admin-text-muted">No customer reviews submitted yet.</p>
        ) : (
          <div className="divide-y divide-admin-border">
            {reviews.map((r) => (
              <div
                key={r.id}
                className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-admin-text">
                      Order #{r.order_id}
                    </span>
                    <StatusBadge
                      label={`${r.rating} / 5`}
                      tone={r.rating >= 4 ? "success" : r.rating <= 2 ? "danger" : "warn"}
                    />
                    <StatusBadge label={r.status} tone={getStatusTone(r.status)} />
                  </div>
                  {r.tags.length > 0 && (
                    <p className="text-sm text-admin-text-muted">
                      Tags: {r.tags.join(", ")}
                    </p>
                  )}
                </div>
                <div className="flex gap-2">
                  {r.status !== "reviewed" && r.status !== "resolved" && (
                    <button
                      type="button"
                      onClick={() => setStatus(r.id, "reviewed")}
                      disabled={busyId === r.id}
                      className="admin-btn-secondary text-sm py-1.5 px-3"
                    >
                      Mark Reviewed
                    </button>
                  )}
                  {r.status !== "resolved" && (
                    <button
                      type="button"
                      onClick={() => setStatus(r.id, "resolved")}
                      disabled={busyId === r.id}
                      className="admin-btn-primary text-sm py-1.5 px-3"
                    >
                      Resolve
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
