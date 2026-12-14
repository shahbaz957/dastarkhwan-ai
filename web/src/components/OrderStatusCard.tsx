"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import * as api from "@/lib/api";
import type { OrderStatusResponse } from "@/types/customer";
import { useCustomer, type TrackedOrder } from "@/context/CustomerContext";
import { FeedbackForm } from "./FeedbackForm";

const TERMINAL = new Set(["picked_up", "completed", "cancelled", "no_show"]);
const IMMEDIATE_STEPS = ["placed", "accepted", "preparing", "ready", "completed"];
const PICKUP_STEPS = [
  "scheduled",
  "due_soon",
  "preparing",
  "ready_for_pickup",
  "picked_up",
];

const fmt = (s: string) =>
  s.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());

export function OrderStatusCard({ tracked }: { tracked: TrackedOrder }) {
  const router = useRouter();
  const { updateTrackedOrder, menu, sessionId } = useCustomer();

  const [order, setOrder] = useState<OrderStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState("");

  const fetchStatus = useCallback(async () => {
    if (!api.isTrackableOrderId(tracked.order_id)) {
      setError("This order ID is invalid. Remove it or track a valid ID.");
      setLoading(false);
      return;
    }
    try {
      const res = await api.getOrderStatus(tracked.order_id, sessionId);
      setOrder(res);
      setError(null);
      setUpdatedAt(new Date().toLocaleTimeString());
      updateTrackedOrder(tracked.order_id, {
        status: res.status,
        eta_minutes: res.eta_minutes,
        scheduled_for: res.scheduled_for ?? tracked.scheduled_for,
        pickup_code: res.pickup_code ?? tracked.pickup_code,
        order_type: res.order_type ?? tracked.order_type,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load status.");
    } finally {
      setLoading(false);
    }
  }, [
    tracked.order_id,
    sessionId,
    tracked.scheduled_for,
    tracked.pickup_code,
    tracked.order_type,
    updateTrackedOrder,
  ]);

  useEffect(() => {
    fetchStatus();
    if (order && TERMINAL.has(order.status)) return;
    const id = setInterval(fetchStatus, 3000);
    return () => clearInterval(id);
  }, [fetchStatus, order?.status]);

  const status = order?.status || tracked.status;
  const scheduled = order?.scheduled_for || tracked.scheduled_for;
  const pickupCode = order?.pickup_code || tracked.pickup_code;
  const eta = order?.eta_minutes ?? tracked.eta_minutes;
  const isPickup =
    Boolean(scheduled) ||
    order?.order_type === "pickup" ||
    tracked.order_type === "pickup";
  const isReady = status === "ready" || status === "ready_for_pickup";
  const isCancelled = status === "cancelled" || status === "no_show";

  const isPickupNear = useMemo(() => {
    if (!scheduled || isReady || TERMINAL.has(status)) return false;
    if (status === "due_soon") return true;
    const diff = new Date(scheduled).getTime() - Date.now();
    return diff > 0 && diff <= 45 * 60 * 1000;
  }, [scheduled, status, isReady]);

  const steps = isPickup ? PICKUP_STEPS : IMMEDIATE_STEPS;
  const stepIdx = steps.indexOf(status === "confirmed" ? "accepted" : status);

  const handleCancel = async () => {
    setCancelling(true);
    setActionError(null);
    try {
      const res = await api.cancelOrder(tracked.order_id, sessionId);
      setOrder((prev) =>
        prev
          ? {
              ...prev,
              status: res.status,
              can_cancel: res.can_cancel,
              can_change: res.can_change,
            }
          : prev
      );
      updateTrackedOrder(tracked.order_id, { status: res.status });
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Could not cancel order."
      );
    } finally {
      setCancelling(false);
    }
  };

  const resolveName = (id: string) =>
    menu.find((m) => m.id === id)?.name || id.replaceAll("_", " ");

  if (loading && !order) {
    return (
      <div className="rounded-md border border-border-warm bg-white p-6">
        <div className="h-5 w-44 animate-pulse rounded bg-border-warm" />
        <div className="mt-4 h-24 animate-pulse rounded-md bg-surface-soft" />
      </div>
    );
  }

  return (
    <article className="space-y-4">
      {/* Top Status & ETA Banner */}
      <div
        className={`rounded-md border p-6 shadow-sm ${
          isReady
            ? "border-emerald-brand bg-white ring-2 ring-emerald-brand/15"
            : isCancelled
            ? "border-danger-border bg-danger-soft"
            : "border-border-warm bg-white"
        }`}
      >
        {isReady && (
          <div className="mb-4 rounded-md bg-emerald-brand px-4 py-3 text-sm font-semibold text-white">
            {isPickup
              ? "Ready for Pickup! Show your pickup code at the counter."
              : "Your order is Ready!"}
          </div>
        )}

        {isPickupNear && (
          <div className="mb-4 rounded-md border border-warn-border bg-warn-soft px-4 py-2.5 text-xs font-semibold text-terracotta-dark">
            Reminder: Scheduled pickup (
            {new Date(scheduled!).toLocaleTimeString([], {
              hour: "2-digit",
              minute: "2-digit",
            })}
            ) is coming up soon!
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1.5">
            <p className="font-mono text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Order {tracked.order_id}
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-bold ${
                  isCancelled
                    ? "bg-white text-danger"
                    : "bg-success-soft text-emerald-brand"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-md ${
                    isCancelled ? "bg-danger" : "bg-emerald-brand"
                  }`}
                />
                {fmt(status)}
              </span>

              {isPickup && (
                <span className="rounded-md bg-brand-soft px-3 py-1 text-xs font-semibold text-terracotta">
                  Advance Pickup
                </span>
              )}

              {updatedAt && !TERMINAL.has(status) && (
                <span className="text-xs font-medium text-emerald-brand">
                  Live polling (3s) · {updatedAt}
                </span>
              )}
            </div>

            <p className="text-xs text-ink-muted">
              {isCancelled
                ? "Your cancellation is confirmed. No payment was taken."
                : scheduled
                ? `Scheduled pickup: ${new Date(scheduled).toLocaleString()}`
                : "Thanks, your order is confirmed."}
            </p>
          </div>

          {eta !== null && !isReady && !isCancelled && (
            <div className="min-w-44 rounded-md bg-surface-soft px-6 py-4 text-center">
              <span className="block text-[10px] font-bold tracking-wider uppercase text-ink-muted">
                {eta >= 35 ? "Busy Kitchen · Est. ETA" : "Est. ETA"}
              </span>
              <span className="mt-0.5 block text-2xl font-extrabold text-emerald-brand">
                ~{eta} mins
              </span>
            </div>
          )}
        </div>
      </div>

      {/* 5-Step Progress Card */}
      {!isCancelled && (
        <div className="rounded-md border border-border-warm bg-white p-6 shadow-sm">
          <h3 className="font-sans text-lg font-bold text-ink">
            The good stuff is happening
          </h3>

          <div className="mt-5 grid grid-cols-5 gap-2">
            {steps.map((step, i) => {
              const reached = stepIdx >= i;
              return (
                <div key={step} className="flex flex-col items-center">
                  <div className="flex w-full items-center">
                    <div
                      className={`h-0.5 flex-1 ${
                        i === 0
                          ? "bg-transparent"
                          : reached
                          ? "bg-emerald-brand"
                          : "bg-border-warm"
                      }`}
                    />
                    <div
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-md text-xs font-bold ${
                        reached
                          ? "bg-emerald-brand text-white"
                          : "bg-surface-soft text-ink-faint"
                      }`}
                    >
                      {reached ? "✓" : `0${i + 1}`}
                    </div>
                    <div
                      className={`h-0.5 flex-1 ${
                        i === steps.length - 1
                          ? "bg-transparent"
                          : stepIdx > i
                          ? "bg-emerald-brand"
                          : "bg-border-warm"
                      }`}
                    />
                  </div>
                  <p
                    className={`mt-2 text-center text-[11px] font-semibold ${
                      reached ? "text-emerald-brand" : "text-ink-faint"
                    }`}
                  >
                    {fmt(step)}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-center justify-between rounded-md border border-danger-border bg-danger-soft px-4 py-3 text-xs text-danger">
          <span>{error}</span>
          <button
            type="button"
            onClick={fetchStatus}
            className="font-bold underline"
          >
            Retry
          </button>
        </div>
      )}

      {/* Receipt Card */}
      {order && order.items?.length > 0 && (
        <div className="rounded-md border border-border-warm bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between border-b border-border-warm pb-3">
            <h3 className="font-sans text-xl font-bold text-ink">
              Your receipt
            </h3>
            <span className="rounded-md bg-brand-soft px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-terracotta">
              {isPickup ? "Advance Pickup" : "Pickup · Today"}
            </span>
          </div>

          <div className="divide-y divide-border-warm">
            {order.items.map((item, idx) => (
              <div
                key={`${item.item_id}-${idx}`}
                className="flex justify-between py-3 text-sm"
              >
                <div>
                  <span className="font-medium text-ink">
                    {item.qty} &times; {item.name}
                  </span>
                  {item.person_label && (
                    <span className="ml-2 rounded-md bg-brand-soft px-2 py-0.5 text-[10px] font-semibold text-terracotta">
                      {item.person_label}
                    </span>
                  )}
                  {Object.keys(item.selections || {}).length > 0 && (
                    <p className="mt-0.5 text-xs text-ink-muted">
                      {Object.entries(item.selections)
                        .map(([k, v]) => `${k}: ${resolveName(v)}`)
                        .join(" · ")}
                    </p>
                  )}
                </div>
                <span className="font-semibold tabular-nums text-ink">
                  Rs {item.line_total.toLocaleString()}
                </span>
              </div>
            ))}
          </div>

          <div className="space-y-1.5 border-t border-border-warm pt-3 text-sm">
            <div className="flex justify-between text-ink-muted">
              <span>Subtotal</span>
              <span className="tabular-nums">
                Rs {order.subtotal.toLocaleString()}
              </span>
            </div>
            <div className="flex justify-between text-ink-muted">
              <span>Tax</span>
              <span className="tabular-nums">
                Rs {order.tax.toLocaleString()}
              </span>
            </div>
            <div className="flex items-baseline justify-between pt-2">
              <span className="text-base font-bold text-ink">Total</span>
              <span className="text-xl font-extrabold tabular-nums text-terracotta">
                Rs {order.total.toLocaleString()}
              </span>
            </div>
          </div>

          {pickupCode && (
            <div className="mt-5 flex items-center justify-between rounded-md bg-surface-soft px-5 py-3.5">
              <span className="text-[11px] font-bold tracking-widest uppercase text-ink-muted">
                Pickup Code
              </span>
              <span className="font-mono text-lg font-extrabold tracking-widest text-terracotta">
                {pickupCode}
              </span>
            </div>
          )}

          {actionError && (
            <p className="mt-3 rounded-md bg-danger-soft px-3 py-2 text-xs text-danger">
              {actionError}
            </p>
          )}

          {(order.can_cancel || order.can_change) && !isCancelled && (
            <div className="mt-5 flex flex-wrap gap-2.5 border-t border-border-warm pt-4">
              {order.can_change && (
                <button
                  type="button"
                  onClick={() =>
                    router.push(
                      `/chat?edit_order=${encodeURIComponent(order.order_id)}`
                    )
                  }
                  className="rounded-md border border-border-warm bg-white px-4 py-2 text-xs font-semibold text-ink hover:bg-canvas"
                >
                  Change via Chat
                </button>
              )}
              {order.can_cancel && (
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={handleCancel}
                  className="rounded-md border border-danger-border bg-danger-soft px-4 py-2 text-xs font-semibold text-danger hover:bg-danger-soft disabled:opacity-50"
                >
                  {cancelling ? "Cancelling..." : "Cancel Order"}
                </button>
              )}
            </div>
          )}

          {(isReady || status === "picked_up" || status === "completed") && (
            <div className="mt-5 border-t border-border-warm pt-5">
              <FeedbackForm
                orderId={tracked.order_id}
                alreadySubmitted={tracked.feedback_submitted}
              />
            </div>
          )}
        </div>
      )}
    </article>
  );
}