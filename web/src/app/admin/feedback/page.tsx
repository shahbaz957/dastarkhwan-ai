"use client";

import { useCallback, useEffect, useState } from "react";
import { getFailures } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatCard,
} from "../_components/AdminUI";

type FailuresData = Awaited<ReturnType<typeof getFailures>>;

export default function FeedbackFailuresPage() {
  const [data, setData] = useState<FailuresData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getFailures();
      setData(res);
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

  if (loading) return <LoadingState label="Loading feedback and failures..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <EmptyState title="No feedback data available" />;

  const entries = Object.entries(data.failures_by_category);
  const totalFailures = entries.reduce((sum, [, count]) => sum + count, 0);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Feedback & Failure Analysis"
        subtitle="Customer rating average and conversation failure breakdown"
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
    </div>
  );
}
