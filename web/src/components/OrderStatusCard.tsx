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
  const { updateTrackedOrder, menu } = useCustomer();

  const [order, setOrder] = useState<OrderStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [updatedAt, setUpdatedAt] = useState("");

  const fetchStatus = useCallback(async () => {
    try {
      const res = await api.getOrderStatus(tracked.order_id);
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
      const res = await api.cancelOrder(tracked.order_id);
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
      <div className="rounded-3xl border border-[#EAE2D6] bg-white p-6">
        <div className="h-5 w-44 animate-pulse rounded bg-[#EAE2D6]" />
        <div className="mt-4 h-24 animate-pulse rounded-2xl bg-[#F6F2EB]" />
      </div>
    );
  }

  return (
    <article className="space-y-4">
      {/* Top Status & ETA Banner */}
      <div
        className={`rounded-3xl border p-6 shadow-sm ${
          isReady
            ? "border-[#0F5132] bg-white ring-2 ring-[#0F5132]/15"
            : isCancelled
            ? "border-[#F3D1D1] bg-[#FDF2F2]"
            : "border-[#EAE2D6] bg-white"
        }`}
      >
        {isReady && (
          <div className="mb-4 rounded-2xl bg-[#0F5132] px-4 py-3 text-sm font-semibold text-white">
            {isPickup
              ? "Ready for Pickup! Show your pickup code at the counter."
              : "Your order is Ready!"}
          </div>
        )}

        {isPickupNear && (
          <div className="mb-4 rounded-2xl border border-[#F5D0A9] bg-[#FFF8EF] px-4 py-2.5 text-xs font-semibold text-[#9A3412]">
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
            <p className="font-mono text-xs font-semibold uppercase tracking-wider text-[#6B6258]">
              Order {tracked.order_id}
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                  isCancelled
                    ? "bg-white text-[#B91C1C]"
                    : "bg-[#EDF7F0] text-[#0F5132]"
                }`}
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    isCancelled ? "bg-[#B91C1C]" : "bg-[#0F5132]"
                  }`}
                />
                {fmt(status)}
              </span>

              {isPickup && (
                <span className="rounded-full bg-[#FAF2EA] px-3 py-1 text-xs font-semibold text-[#C2410C]">
                  Advance Pickup
                </span>
              )}

              {updatedAt && !TERMINAL.has(status) && (
                <span className="text-xs font-medium text-[#0F5132]">
                  Live polling (3s) · {updatedAt}
                </span>
              )}
            </div>

            <p className="text-xs text-[#6B6258]">
              {isCancelled
                ? "Your cancellation is confirmed. No payment was taken."
                : scheduled
                ? `Scheduled pickup: ${new Date(scheduled).toLocaleString()}`
                : "Thanks, your order is confirmed."}
            </p>
          </div>

          {eta !== null && !isReady && !isCancelled && (
            <div className="min-w-44 rounded-2xl bg-[#F6F2EB] px-6 py-4 text-center">
              <span className="block text-[10px] font-bold tracking-wider uppercase text-[#6B6258]">
                {eta >= 35 ? "Busy Kitchen · Est. ETA" : "Est. ETA"}
              </span>
              <span className="mt-0.5 block text-2xl font-extrabold text-[#0F5132]">
                ~{eta} mins
              </span>
            </div>
          )}
        </div>
      </div>

      {/* 5-Step Progress Card */}
      {!isCancelled && (
        <div className="rounded-3xl border border-[#EAE2D6] bg-white p-6 shadow-sm">
          <h3 className="font-serif text-lg font-bold text-[#1C1917]">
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
                          ? "bg-[#0F5132]"
                          : "bg-[#EAE2D6]"
                      }`}
                    />
                    <div
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                        reached
                          ? "bg-[#0F5132] text-white"
                          : "bg-[#F6F2EB] text-[#8C8277]"
                      }`}
                    >
                      {reached ? "✓" : `0${i + 1}`}
                    </div>
                    <div
                      className={`h-0.5 flex-1 ${
                        i === steps.length - 1
                          ? "bg-transparent"
                          : stepIdx > i
                          ? "bg-[#0F5132]"
                          : "bg-[#EAE2D6]"
                      }`}
                    />
                  </div>
                  <p
                    className={`mt-2 text-center text-[11px] font-semibold ${
                      reached ? "text-[#0F5132]" : "text-[#8C8277]"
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
        <div className="flex items-center justify-between rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs text-red-700">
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
        <div className="rounded-3xl border border-[#EAE2D6] bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between border-b border-[#EAE2D6] pb-3">
            <h3 className="font-serif text-xl font-bold text-[#1C1917]">
              Your receipt
            </h3>
            <span className="rounded-full bg-[#FAF2EA] px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-[#C2410C]">
              {isPickup ? "Advance Pickup" : "Pickup · Today"}
            </span>
          </div>

          <div className="divide-y divide-[#EAE2D6]">
            {order.items.map((item, idx) => (
              <div
                key={`${item.item_id}-${idx}`}
                className="flex justify-between py-3 text-sm"
              >
                <div>
                  <span className="font-medium text-[#1C1917]">
                    {item.qty} &times; {item.name}
                  </span>
                  {item.person_label && (
                    <span className="ml-2 rounded-full bg-[#FAF2EA] px-2 py-0.5 text-[10px] font-semibold text-[#C2410C]">
                      {item.person_label}
                    </span>
                  )}
                  {Object.keys(item.selections || {}).length > 0 && (
                    <p className="mt-0.5 text-xs text-[#6B6258]">
                      {Object.entries(item.selections)
                        .map(([k, v]) => `${k}: ${resolveName(v)}`)
                        .join(" · ")}
                    </p>
                  )}
                </div>
                <span className="font-semibold tabular-nums text-[#1C1917]">
                  Rs {item.line_total.toLocaleString()}
                </span>
              </div>
            ))}
          </div>

          <div className="space-y-1.5 border-t border-[#EAE2D6] pt-3 text-sm">
            <div className="flex justify-between text-[#6B6258]">
              <span>Subtotal</span>
              <span className="tabular-nums">
                Rs {order.subtotal.toLocaleString()}
              </span>
            </div>
            <div className="flex justify-between text-[#6B6258]">
              <span>Tax</span>
              <span className="tabular-nums">
                Rs {order.tax.toLocaleString()}
              </span>
            </div>
            <div className="flex items-baseline justify-between pt-2">
              <span className="text-base font-bold text-[#1C1917]">Total</span>
              <span className="text-xl font-extrabold tabular-nums text-[#C2410C]">
                Rs {order.total.toLocaleString()}
              </span>
            </div>
          </div>

          {pickupCode && (
            <div className="mt-5 flex items-center justify-between rounded-2xl bg-[#F6F2EB] px-5 py-3.5">
              <span className="text-[11px] font-bold tracking-widest uppercase text-[#6B6258]">
                Pickup Code
              </span>
              <span className="font-mono text-lg font-extrabold tracking-widest text-[#C2410C]">
                {pickupCode}
              </span>
            </div>
          )}

          {actionError && (
            <p className="mt-3 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">
              {actionError}
            </p>
          )}

          {(order.can_cancel || order.can_change) && !isCancelled && (
            <div className="mt-5 flex flex-wrap gap-2.5 border-t border-[#EAE2D6] pt-4">
              {order.can_change && (
                <button
                  type="button"
                  onClick={() => router.push("/chat")}
                  className="rounded-full border border-[#EAE2D6] bg-white px-4 py-2 text-xs font-semibold text-[#1C1917] hover:bg-[#FAF7F2]"
                >
                  Change via Chat
                </button>
              )}
              {order.can_cancel && (
                <button
                  type="button"
                  disabled={cancelling}
                  onClick={handleCancel}
                  className="rounded-full border border-[#F3D1D1] bg-[#FDF2F2] px-4 py-2 text-xs font-semibold text-[#B91C1C] hover:bg-red-100 disabled:opacity-50"
                >
                  {cancelling ? "Cancelling..." : "Cancel Order"}
                </button>
              )}
            </div>
          )}

          {(isReady || status === "picked_up" || status === "completed") && (
            <div className="mt-5 border-t border-[#EAE2D6] pt-5">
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