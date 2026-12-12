"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { getAnalytics, queryAnalytics } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatCard,
} from "../_components/AdminUI";

type AnalyticsData = Awaited<ReturnType<typeof getAnalytics>>;
type QueryResult = Awaited<ReturnType<typeof queryAnalytics>>;

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [question, setQuestion] = useState("Which dish sold most this week?");
  const [asking, setAsking] = useState(false);
  const [answer, setAnswer] = useState<QueryResult | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getAnalytics();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load analytics");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    try {
      const res = await queryAnalytics(question.trim());
      setAnswer(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed");
    } finally {
      setAsking(false);
    }
  }

  if (loading) return <LoadingState label="Loading analytics..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <EmptyState title="No analytics data available" />;

  const maxDish = Math.max(...data.top_dishes.map((d) => d.orders), 1);
  const maxHour = Math.max(...data.peak_hours.map((h) => h.orders), 1);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Owner Analytics"
        subtitle="Predefined API metrics and owner question assistant"
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Top Dish"
          value={
            data.top_dishes[0]
              ? data.top_dishes[0].item_id.replace(/_/g, " ")
              : "—"
          }
          hint={
            data.top_dishes[0] ? `${data.top_dishes[0].orders} orders` : undefined
          }
          tone="success"
        />
        <StatCard
          label="Peak Hour"
          value={data.peak_hours[0] ? `${data.peak_hours[0].hour}:00` : "—"}
          hint={
            data.peak_hours[0] ? `${data.peak_hours[0].orders} orders` : undefined
          }
        />
        <StatCard
          label="Cancellations"
          value={data.cancellations}
          tone={data.cancellations > 5 ? "danger" : "neutral"}
        />
        <StatCard
          label="Average Order Value"
          value={`Rs. ${data.average_order_value}`}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="admin-card p-6 space-y-4">
          <h3 className="text-xl font-bold text-admin-text">
            Most Ordered Dishes
          </h3>
          <div className="space-y-3">
            {data.top_dishes.map((dish) => (
              <div key={dish.item_id}>
                <div className="flex justify-between text-base font-semibold mb-1">
                  <span className="capitalize">
                    {dish.item_id.replace(/_/g, " ")}
                  </span>
                  <span>{dish.orders} orders</span>
                </div>
                <div className="h-3 rounded-full bg-admin-surface-muted overflow-hidden">
                  <div
                    className="h-full bg-admin-brand rounded-full"
                    style={{ width: `${(dish.orders / maxDish) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="admin-card p-6 space-y-4">
          <h3 className="text-xl font-bold text-admin-text">
            Busy / Peak Hours &amp; Deals
          </h3>
          <div className="space-y-3">
            {data.peak_hours.map((h) => (
              <div key={h.hour}>
                <div className="flex justify-between text-base font-semibold mb-1">
                  <span>{h.hour}:00</span>
                  <span>{h.orders} orders</span>
                </div>
                <div className="h-3 rounded-full bg-admin-surface-muted overflow-hidden">
                  <div
                    className="h-full bg-admin-info-text rounded-full"
                    style={{ width: `${(h.orders / maxHour) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="pt-3 border-t border-admin-border">
            <p className="text-sm font-bold uppercase text-admin-text-muted mb-2">
              Deal Performance
            </p>
            {data.deal_performance.map((deal) => (
              <div
                key={deal.item_id}
                className="flex justify-between text-base font-semibold"
              >
                <span className="capitalize">
                  {deal.item_id.replace(/_/g, " ")}
                </span>
                <span>{deal.orders} orders</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="admin-card p-6 space-y-4">
        <h3 className="text-xl font-bold text-admin-text">
          Ask a Question
        </h3>
        <form onSubmit={handleAsk} className="flex flex-col sm:flex-row gap-3">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Which dish sold most this week?"
            className="flex-1 rounded-lg border border-admin-border bg-admin-surface px-4 py-2.5 text-base"
          />
          <button type="submit" disabled={asking} className="admin-btn-primary">
            {asking ? "Asking..." : "Ask"}
          </button>
        </form>

        {answer && (
          <div className="rounded-lg border border-admin-info-border bg-admin-info-bg p-4 space-y-2">
            <p className="text-lg font-bold text-admin-info-text">
              {answer.answer}
            </p>
            {answer.data.length > 0 && (
              <ul className="text-base text-admin-info-text space-y-1">
                {answer.data.map((row) => (
                  <li key={row.item_id} className="capitalize">
                    {row.item_id.replace(/_/g, " ")}: {row.orders} orders
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
