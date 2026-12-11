"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import * as api from "@/lib/api";
import type { OrderStatusResponse } from "@/types/customer";
import { useCustomer, type TrackedOrder } from "@/context/CustomerContext";
import { FeedbackForm } from "./FeedbackForm";

const TERMINAL = new Set(["picked_up", "completed", "cancelled", "no_show"]);
const IMMEDIATE_STEPS = ["placed", "accepted", "preparing", "ready", "completed"];
const PICKUP_STEPS = ["scheduled", "due_soon", "preparing", "ready_for_pickup", "picked_up"];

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
  const isPickup = Boolean(scheduled) || order?.order_type === "pickup" || tracked.order_type === "pickup";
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
          ? { ...prev, status: res.status, can_cancel: res.can_cancel, can_change: res.can_change }
          : prev
      );
      updateTrackedOrder(tracked.order_id, { status: res.status });
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not cancel order.");
    } finally {
      setCancelling(false);
    }
  };

  const resolveName = (id: string) =>
    menu.find((m) => m.id === id)?.name || id.replaceAll("_", " ");

  if (loading && !order) {
    return (
      <div className="rounded-2xl border border-zinc-200 bg-white p-5">
        <div className="h-5 w-44 animate-pulse rounded bg-zinc-200" />
        <div className="mt-3 h-20 animate-pulse rounded-xl bg-zinc-100" />
      </div>
    );
  }

  return (
    <article
      className={`rounded-2xl border bg-white p-5 shadow-xs ${
        isReady
          ? "border-emerald-500 ring-2 ring-emerald-200"
          : isCancelled
          ? "border-red-200 bg-red-50/20"
          : "border-zinc-200"
      }`}
    >
      {isReady && (
        <div className="mb-4 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-bold text-white">
          {isPickup
            ? "Ready for Pickup! Show your pickup code at the counter."
            : "Your order is Ready!"}
        </div>
      )}

      {isPickupNear && (
        <div className="mb-4 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-semibold text-amber-950">
          Reminder: Scheduled pickup ({new Date(scheduled!).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}) is coming up soon!
        </div>
      )}

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-mono text-base font-bold text-zinc-900">{tracked.order_id}</h3>
            <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
              isReady ? "bg-emerald-100 text-emerald-800" : isCancelled ? "bg-red-100 text-red-800" : "bg-amber-100 text-amber-900"
            }`}>
              {fmt(status)}
            </span>
            {isPickup && (
              <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800">
                Advance Pickup
              </span>
            )}
          </div>
          {updatedAt && !TERMINAL.has(status) && (
            <p className="mt-1 text-[11px] text-zinc-400">Live polling (3s) • {updatedAt}</p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {pickupCode && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-center">
              <span className="block text-[10px] font-semibold uppercase text-indigo-700">Pickup Code</span>
              <span className="font-mono text-lg font-extrabold tracking-widest text-indigo-950">{pickupCode}</span>
            </div>
          )}
          {eta !== null && !isReady && !isCancelled && (
            <div className={`rounded-xl border px-3 py-1.5 text-right ${
              eta >= 35 ? "border-orange-200 bg-orange-50 text-orange-900" : "border-zinc-200 bg-zinc-50 text-zinc-900"
            }`}>
              <span className="block text-[10px] font-semibold uppercase opacity-75">
                {eta >= 35 ? "Busy Kitchen" : "Est. ETA"}
              </span>
              <span className="text-sm font-bold">~{eta} mins</span>
            </div>
          )}
        </div>
      </div>

      {scheduled && (
        <div className="mt-3 rounded-xl bg-zinc-50 px-3.5 py-2 text-xs text-zinc-700">
          <span className="font-semibold">Scheduled Pickup:</span> {new Date(scheduled).toLocaleString()}
        </div>
      )}

      {!isCancelled && (
        <div className="mt-4 grid grid-cols-5 gap-1.5">
          {steps.map((step, i) => (
            <div key={step} className="space-y-1">
              <div className={`h-2 rounded-full ${stepIdx >= i ? "bg-emerald-500" : "bg-zinc-200"}`} />
              <p className={`truncate text-center text-[10px] font-medium ${stepIdx >= i ? "text-zinc-900" : "text-zinc-400"}`}>
                {fmt(step)}
              </p>
            </div>
          ))}
        </div>
      )}

      {error && (
        <div className="mt-3 flex justify-between rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          <span>{error}</span>
          <button type="button" onClick={fetchStatus} className="font-semibold underline">Retry</button>
        </div>
      )}

      {order && order.items?.length > 0 && (
        <div className="mt-4 space-y-2 border-t border-zinc-100 pt-3">
          {order.items.map((item, idx) => (
            <div key={`${item.item_id}-${idx}`} className="flex justify-between text-xs text-zinc-700">
              <div>
                <span className="font-semibold text-zinc-900">{item.qty} × {item.name}</span>
                {item.person_label && (
                  <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-900">
                    {item.person_label}
                  </span>
                )}
                {Object.keys(item.selections || {}).length > 0 && (
                  <p className="text-[11px] text-zinc-500">
                    {Object.entries(item.selections).map(([k, v]) => `${k}: ${resolveName(v)}`).join(" • ")}
                  </p>
                )}
              </div>
              <span className="font-semibold text-zinc-900">Rs {item.line_total.toLocaleString()}</span>
            </div>
          ))}
          <div className="space-y-0.5 border-t border-zinc-100 pt-2 text-xs">
            <div className="flex justify-between text-zinc-500"><span>Subtotal</span><span>Rs {order.subtotal.toLocaleString()}</span></div>
            <div className="flex justify-between text-zinc-500"><span>Tax</span><span>Rs {order.tax.toLocaleString()}</span></div>
            <div className="flex justify-between text-sm font-bold text-zinc-900"><span>Total</span><span>Rs {order.total.toLocaleString()}</span></div>
          </div>
        </div>
      )}

      {actionError && <p className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700">{actionError}</p>}

      {order && (order.can_cancel || order.can_change) && !isCancelled && (
        <div className="mt-4 flex flex-wrap gap-2 border-t border-zinc-100 pt-3">
          {order.can_change && (
            <button type="button" onClick={() => router.push("/chat")} className="rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50">
              Change via Chat
            </button>
          )}
          {order.can_cancel && (
            <button type="button" disabled={cancelling} onClick={handleCancel} className="rounded-xl border border-red-300 bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700 hover:bg-red-100 disabled:opacity-50">
              {cancelling ? "Cancelling..." : "Cancel Order"}
            </button>
          )}
        </div>
      )}

      {(isReady || status === "picked_up" || status === "completed") && (
        <div className="mt-4 border-t border-zinc-100 pt-4">
          <FeedbackForm orderId={tracked.order_id} alreadySubmitted={tracked.feedback_submitted} />
        </div>
      )}
    </article>
  );
}