"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  getAdvancePickups,
  getDailySummary,
  getHandoffs,
  getInventoryAlerts,
  getKitchenQueue,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatCard,
} from "./_components/AdminUI";

type DashboardData = {
  summary: Awaited<ReturnType<typeof getDailySummary>>;
  queue: Awaited<ReturnType<typeof getKitchenQueue>>;
  pickups: Awaited<ReturnType<typeof getAdvancePickups>>;
  alerts: Awaited<ReturnType<typeof getInventoryAlerts>>;
  handoffs: Awaited<ReturnType<typeof getHandoffs>>;
};

export default function AdminDashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [summary, queue, pickups, alerts, handoffs] = await Promise.all([
        getDailySummary(),
        getKitchenQueue(),
        getAdvancePickups(),
        getInventoryAlerts(),
        getHandoffs(),
      ]);
      setData({ summary, queue, pickups, alerts, handoffs });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState label="Loading restaurant overview..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return <EmptyState title="No dashboard data available" />;

  const pendingOrders = data.queue.orders.filter(
    (o) => !["completed", "cancelled"].includes(o.status)
  );
  const estimatedLoadMins = pendingOrders.reduce(
    (sum, o) => sum + (o.eta_minutes || 0),
    0
  );
  const handoffWaiting =
    data.queue.orders.filter((o) => o.handoff).length || data.handoffs.length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Restaurant Dashboard"
        subtitle={`Overview for ${data.summary.date}`}
        action={
          <Link href="/admin/kitchen" className="admin-btn-primary inline-block">
            Open Kitchen Queue
          </Link>
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard label="Today's Orders" value={data.summary.total_orders} />
        <StatCard
          label="Today's Revenue"
          value={`Rs. ${data.summary.revenue.toLocaleString()}`}
          tone="success"
        />
        <StatCard
          label="Pending Kitchen Load"
          value={pendingOrders.length}
          hint={`${estimatedLoadMins} min est. prep • ${pendingOrders.length >= 10 ? "Kitchen busy" : "Normal load"}`}
          tone={pendingOrders.length >= 10 ? "warn" : "neutral"}
        />
        <StatCard
          label="Handoffs Waiting"
          value={handoffWaiting}
          hint="Needs staff review"
          tone={handoffWaiting > 0 ? "danger" : "neutral"}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="admin-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-xl font-bold text-admin-text">
              Live Alerts &amp; Due Pickups
            </h3>
            <Link
              href="/admin/inventory"
              className="text-sm font-semibold text-admin-brand hover:underline"
            >
              View Inventory
            </Link>
          </div>
          <div className="space-y-3">
            {data.alerts.alerts.map((alert, idx) => (
              <div
                key={`${alert.ingredient_id}-${idx}`}
                className="rounded-lg border border-admin-warn-border bg-admin-warn-bg px-4 py-3 text-admin-warn-text font-medium"
              >
                {alert.message}
              </div>
            ))}
            {data.pickups.advance_pickups.length > 0 && (
              <div className="rounded-lg border border-admin-info-border bg-admin-info-bg px-4 py-3 text-admin-info-text font-medium">
                {data.pickups.advance_pickups.length} advance pickup(s) tracked —{" "}
                <Link href="/admin/pickups" className="underline font-bold">
                  View board
                </Link>
              </div>
            )}
            {data.alerts.alerts.length === 0 &&
              data.pickups.advance_pickups.length === 0 && (
                <p className="text-admin-text-muted">No active alerts.</p>
              )}
          </div>
        </section>

        <section className="admin-card p-6">
          <h3 className="text-xl font-bold text-admin-text mb-4">
            Daily Summary
          </h3>
          <dl className="grid grid-cols-2 gap-4 text-base">
            <div>
              <dt className="text-admin-text-muted text-sm">Top Dish</dt>
              <dd className="font-bold text-admin-text capitalize">
                {data.summary.top_dish.replace(/_/g, " ")}
              </dd>
            </div>
            <div>
              <dt className="text-admin-text-muted text-sm">Cancellations</dt>
              <dd className="font-bold text-admin-text">
                {data.summary.cancelled_orders}
              </dd>
            </div>
            <div>
              <dt className="text-admin-text-muted text-sm">
                Advance Pickups
              </dt>
              <dd className="font-bold text-admin-text">
                {data.summary.advance_pickups_completed} completed /{" "}
                {data.summary.advance_pickups_pending} pending
              </dd>
            </div>
            <div>
              <dt className="text-admin-text-muted text-sm">
                Feedback Average
              </dt>
              <dd className="font-bold text-admin-text">
                {data.summary.feedback_average} / 5
              </dd>
            </div>
            <div>
              <dt className="text-admin-text-muted text-sm">Wastage</dt>
              <dd className="font-bold text-admin-text">
                {data.summary.wastage.length > 0
                  ? data.summary.wastage
                      .map((w) => `${w.ingredient_id} (${w.qty} ${w.unit})`)
                      .join(", ")
                  : "None"}
              </dd>
            </div>
            <div>
              <dt className="text-admin-text-muted text-sm">Low Stock</dt>
              <dd className="font-bold text-admin-danger-text">
                {data.summary.low_stock.length > 0
                  ? data.summary.low_stock.join(", ")
                  : "All stocked"}
              </dd>
            </div>
          </dl>
        </section>
      </div>
    </div>
  );
}
