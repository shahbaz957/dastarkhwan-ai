"use client";

import { useCallback, useEffect, useState } from "react";
import { getAdvancePickups, updateOrderStatus } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type Pickup = Awaited<
  ReturnType<typeof getAdvancePickups>
>["advance_pickups"][number];

const PICKUP_NEXT: Record<string, { next: string; label: string }> = {
  scheduled: { next: "preparing", label: "Start Preparing" },
  due_soon: { next: "preparing", label: "Start Preparing" },
  placed: { next: "accepted", label: "Accept Pickup" },
  accepted: { next: "preparing", label: "Start Preparing" },
  preparing: { next: "ready_for_pickup", label: "Ready for Pickup" },
  ready_for_pickup: { next: "picked_up", label: "Mark Picked Up" },
};

function getMinutesDiff(iso: string) {
  return Math.round((new Date(iso).getTime() - Date.now()) / 60000);
}

export default function AdvancePickupsPage() {
  const [pickups, setPickups] = useState<Pickup[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getAdvancePickups();
      setPickups(res.advance_pickups);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load pickups");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function changeStatus(orderId: string, status: string) {
    setUpdatingId(orderId);
    try {
      await updateOrderStatus(orderId, { status });
      setPickups((prev) =>
        prev.map((p) => (p.order_id === orderId ? { ...p, status } : p))
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update pickup status"
      );
    } finally {
      setUpdatingId(null);
    }
  }

  if (loading) return <LoadingState label="Loading advance pickups..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (pickups.length === 0) {
    return (
      <EmptyState
        title="No advance pickups scheduled"
        description="Scheduled customer pickups will remain tracked here until completed."
      />
    );
  }

  const active = pickups
    .filter((p) => !["picked_up", "cancelled", "no_show"].includes(p.status))
    .sort((a, b) => a.scheduled_for.localeCompare(b.scheduled_for));

  const finished = pickups.filter((p) =>
    ["picked_up", "cancelled", "no_show"].includes(p.status)
  );

  return (
    <div className="space-y-8">
      <PageHeader
        title="Advance Pickups Board"
        subtitle="Sorted by pickup time • Start preparing near start_preparing_at"
      />

      <section className="space-y-4">
        <h3 className="text-xl font-bold text-admin-text">
          Active Pickups ({active.length})
        </h3>
        {active.length === 0 ? (
          <EmptyState title="No active pickups remaining" />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {active.map((p) => {
              const minsLeft = getMinutesDiff(p.scheduled_for);
              const isOverdue = minsLeft < 0;
              const isDueSoon = !isOverdue && minsLeft <= 30;
              const nextStep = PICKUP_NEXT[p.status];

              const cardHighlight = isOverdue
                ? "border-2 border-admin-danger-border bg-admin-danger-bg/30"
                : isDueSoon
                  ? "border-2 border-admin-warn-border bg-admin-warn-bg/40"
                  : "";

              return (
                <article
                  key={p.order_id}
                  className={`admin-card p-6 space-y-4 ${cardHighlight}`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="text-xl font-bold text-admin-text">
                        #{p.order_id}
                      </span>
                      <span className="ml-3 rounded-md bg-admin-surface-muted px-2.5 py-1 text-sm font-bold text-admin-text">
                        Code: {p.pickup_code}
                      </span>
                    </div>
                    <StatusBadge
                      label={p.status}
                      tone={getStatusTone(p.status)}
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3 text-base">
                    <div>
                      <p className="text-sm text-admin-text-muted">Pickup Time</p>
                      <p className="font-bold text-admin-text">
                        {new Date(p.scheduled_for).toLocaleString()}
                      </p>
                    </div>
                    <div>
                      <p className="text-sm text-admin-text-muted">
                        Start Preparing At
                      </p>
                      <p className="font-semibold text-admin-text">
                        {new Date(p.start_preparing_at).toLocaleTimeString()}
                      </p>
                    </div>
                  </div>

                  <p
                    className={`text-base font-bold ${
                      isOverdue
                        ? "text-admin-danger-text"
                        : isDueSoon
                          ? "text-admin-warn-text"
                          : "text-admin-text-muted"
                    }`}
                  >
                    {isOverdue
                      ? `Overdue by ${Math.abs(minsLeft)} min`
                      : `${minsLeft} min remaining`}
                  </p>

                  <p className="text-base text-admin-text-muted">
                    <span className="font-semibold text-admin-text">
                      {p.customer_name}
                    </span>{" "}
                    • {p.phone_masked}
                  </p>

                  <ul className="space-y-1 text-lg">
                    {p.items.map((item, idx) => (
                      <li key={`${item.item_id}-${idx}`} className="font-medium">
                        {item.qty}× {item.name}
                      </li>
                    ))}
                  </ul>

                  <div className="pt-4 border-t border-admin-border flex flex-wrap items-center justify-between gap-2">
                    <span className="text-lg font-bold">Total: Rs. {p.total}</span>
                    <div className="flex flex-wrap gap-2">
                      {nextStep && (
                        <button
                          onClick={() => changeStatus(p.order_id, nextStep.next)}
                          disabled={updatingId === p.order_id}
                          className="admin-btn-primary text-sm"
                        >
                          {nextStep.label}
                        </button>
                      )}
                      <button
                        onClick={() => changeStatus(p.order_id, "cancelled")}
                        disabled={updatingId === p.order_id}
                        className="admin-btn-secondary text-sm"
                      >
                        Cancel
                      </button>
                      {["scheduled", "due_soon", "ready_for_pickup"].includes(p.status) && (
                        <button
                          onClick={() => changeStatus(p.order_id, "no_show")}
                          disabled={updatingId === p.order_id}
                          className="admin-btn-secondary text-sm"
                        >
                          No-Show
                        </button>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {finished.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xl font-bold text-admin-text">
            Completed / Closed ({finished.length})
          </h3>
          <div className="admin-card divide-y divide-admin-border">
            {finished.map((p) => (
              <div
                key={p.order_id}
                className="p-4 flex items-center justify-between"
              >
                <div>
                  <span className="font-bold">#{p.order_id}</span> •{" "}
                  {p.customer_name} ({p.phone_masked}) • Code {p.pickup_code}
                </div>
                <StatusBadge label={p.status} tone={getStatusTone(p.status)} />
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
