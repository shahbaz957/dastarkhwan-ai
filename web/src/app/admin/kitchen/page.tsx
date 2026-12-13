"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { getKitchenQueue, updateOrderStatus } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type QueueOrder = Awaited<ReturnType<typeof getKitchenQueue>>["orders"][number] & {
  kitchen_summary?: string;
};

const NEXT_STATUS: Record<string, { next: string; label: string }> = {
  placed: { next: "accepted", label: "Accept Order" },
  accepted: { next: "preparing", label: "Start Preparing" },
  due_soon: { next: "preparing", label: "Start Preparing" },
  preparing: { next: "ready", label: "Mark Ready" },
  ready: { next: "completed", label: "Complete Order" },
  ready_for_pickup: { next: "picked_up", label: "Mark Picked Up" },
};

function formatWaiting(createdAt: string) {
  const mins = Math.max(
    0,
    Math.round((Date.now() - new Date(createdAt).getTime()) / 60000)
  );
  if (mins < 60) return `${mins} min waiting`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ${mins % 60}m waiting`;
  return new Date(createdAt).toLocaleString();
}

function groupItemsByPerson(items: QueueOrder["items"]) {
  const groups = new Map<string, QueueOrder["items"]>();
  for (const item of items) {
    const key = item.person_label || "Order Items";
    const list = groups.get(key) ?? [];
    list.push(item);
    groups.set(key, list);
  }
  return Array.from(groups.entries());
}

export default function KitchenQueuePage() {
  const [orders, setOrders] = useState<QueueOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await getKitchenQueue();
      setOrders(res.orders as QueueOrder[]);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load queue");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load]);

  async function handleAdvance(order: QueueOrder) {
    const step = NEXT_STATUS[order.status];
    if (!step) return;
    setUpdatingId(order.order_id);
    try {
      await updateOrderStatus(order.order_id, { status: step.next });
      setOrders((prev) =>
        prev.map((o) =>
          o.order_id === order.order_id ? { ...o, status: step.next } : o
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update order status"
      );
    } finally {
      setUpdatingId(null);
    }
  }

  async function handleMoveToLive(order: QueueOrder) {
    setUpdatingId(order.order_id);
    try {
      await updateOrderStatus(order.order_id, {
        status: "accepted",
        scheduled_for: null,
      });
      setOrders((prev) =>
        prev.map((o) =>
          o.order_id === order.order_id
            ? { ...o, status: "accepted", scheduled_for: null }
            : o
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not move order to live queue"
      );
    } finally {
      setUpdatingId(null);
    }
  }

  if (loading) return <LoadingState label="Loading live kitchen queue..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (orders.length === 0) {
    return (
      <EmptyState
        title="Kitchen queue is empty"
        description="New orders will appear automatically within 3 seconds."
      />
    );
  }

  const liveOrders = orders
    .filter(
      (o) =>
        !["scheduled", "due_soon"].includes(o.status) &&
        o.status !== "completed"
    )
    .sort((a, b) => Number(a.evaluation.passed) - Number(b.evaluation.passed));

  const scheduledOrders = orders
    .filter((o) => ["scheduled", "due_soon"].includes(o.status))
    .sort((a, b) =>
      String(a.scheduled_for || "").localeCompare(String(b.scheduled_for || ""))
    );

  const completedOrders = orders.filter((o) => o.status === "completed");

  return (
    <div className="space-y-8">
      <PageHeader
        title="Kitchen Queue"
        subtitle="Auto-refreshes every 3 seconds • Forward-only status"
        action={
          <span className="inline-flex items-center rounded-md border border-admin-border bg-admin-surface px-4 py-2 text-base font-bold text-admin-text">
            {liveOrders.length} Active
          </span>
        }
      />

      <section className="space-y-4">
        <h3 className="text-xl font-bold text-admin-text">Live Orders</h3>
        {liveOrders.length === 0 ? (
          <EmptyState title="No active live orders" />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {liveOrders.map((order) => {
              const evalFailed = !order.evaluation?.passed;
              const nextStep = NEXT_STATUS[order.status];
              const grouped = groupItemsByPerson(order.items);

              return (
                <article
                  key={order.order_id}
                  className={`admin-card p-6 flex flex-col justify-between gap-4 ${
                    evalFailed
                      ? "border-2 border-admin-danger-border bg-admin-danger-bg/40"
                      : ""
                  }`}
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                      <div className="flex items-center gap-2.5">
                        <Link
                          href={`/admin/orders/${order.order_id}`}
                          className="text-xl font-bold text-admin-brand hover:underline"
                        >
                          #{order.order_id}
                        </Link>
                        <StatusBadge
                          label={order.status}
                          tone={getStatusTone(order.status)}
                        />
                        <StatusBadge label={order.channel} tone="neutral" />
                      </div>
                      <div className="text-right">
                        <span className="block text-base font-bold text-admin-text">
                          ETA: {order.eta_minutes} min
                        </span>
                        <span className="block text-xs text-admin-text-muted">
                          {formatWaiting(order.created_at)}
                        </span>
                      </div>
                    </div>

                    {evalFailed && (
                      <div className="mb-3 rounded-md border border-admin-danger-border bg-admin-danger-bg px-3.5 py-2 text-sm font-bold text-admin-danger-text">
                        Evaluation Failed — Verify before cooking:{" "}
                        {order.evaluation.mismatches.join(", ") || "Check details"}
                      </div>
                    )}

                    <p className="text-base text-admin-text-muted mb-3">
                      <span className="font-semibold text-admin-text">
                        {order.customer_name}
                      </span>{" "}
                      • {order.phone_masked}
                    </p>

                    {order.kitchen_summary && (
                      <div className="mb-3 rounded-md bg-admin-brand-soft px-3.5 py-2 text-base font-semibold text-admin-text">
                        {order.kitchen_summary}
                      </div>
                    )}

                    <div className="space-y-3">
                      {grouped.map(([person, items]) => (
                        <div key={person}>
                          {grouped.length > 1 && (
                            <p className="text-sm font-bold uppercase tracking-wide text-admin-brand mb-1">
                              {person}
                            </p>
                          )}
                          <ul className="space-y-1.5 text-lg">
                            {items.map((item, i) => {
                              const spice = item.modifiers?.spice_level;
                              const selections = Object.values(
                                item.selections || {}
                              ).filter(Boolean);
                              return (
                                <li
                                  key={`${item.item_id}-${i}`}
                                  className="flex items-baseline justify-between gap-2"
                                >
                                  <span className="font-semibold text-admin-text">
                                    {item.qty}× {item.name}
                                    {spice && (
                                      <span className="ml-2 text-sm font-normal text-admin-text-muted">
                                        ({spice})
                                      </span>
                                    )}
                                    {selections.length > 0 && (
                                      <span className="block text-sm font-normal text-admin-text-muted">
                                        {selections.join(" + ")}
                                      </span>
                                    )}
                                  </span>
                                  <span className="text-base font-medium text-admin-text-muted">
                                    Rs. {item.line_total}
                                  </span>
                                </li>
                              );
                            })}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-4 border-t border-admin-border flex items-center justify-between gap-3">
                    <span className="text-lg font-bold text-admin-text">
                      Total: Rs. {order.total}
                    </span>
                    <div className="flex items-center gap-2">
                      <Link
                        href={`/admin/orders/${order.order_id}`}
                        className="admin-btn-secondary text-sm"
                      >
                        Details
                      </Link>
                      {nextStep && (
                        <button
                          onClick={() => handleAdvance(order)}
                          disabled={updatingId === order.order_id}
                          className="admin-btn-primary text-base"
                        >
                          {updatingId === order.order_id
                            ? "Updating..."
                            : nextStep.label}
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

      {scheduledOrders.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xl font-bold text-admin-text">
            Scheduled Orders
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {scheduledOrders.map((order) => (
              <div
                key={order.order_id}
                className="admin-card p-5 flex items-center justify-between gap-4"
              >
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="font-bold text-lg">#{order.order_id}</span>
                    <StatusBadge label="scheduled" tone="warn" />
                  </div>
                  <p className="text-base text-admin-text-muted">
                    Scheduled for:{" "}
                    {new Date(String(order.scheduled_for)).toLocaleString()}
                  </p>
                  <p className="text-base font-semibold mt-1">
                    {order.customer_name} • Rs. {order.total}
                  </p>
                </div>
                <button
                  onClick={() => handleMoveToLive(order)}
                  disabled={updatingId === order.order_id}
                  className="admin-btn-primary text-sm shrink-0"
                >
                  {updatingId === order.order_id
                    ? "Moving..."
                    : "Move to Live Queue"}
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {completedOrders.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-xl font-bold text-admin-text">
            Completed ({completedOrders.length})
          </h3>
          <div className="admin-card divide-y divide-admin-border">
            {completedOrders.map((order) => (
              <div
                key={order.order_id}
                className="p-4 flex items-center justify-between"
              >
                <div>
                  <span className="font-bold">#{order.order_id}</span> —{" "}
                  {order.customer_name} ({order.phone_masked})
                </div>
                <StatusBadge label="completed" tone="success" />
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
