"use client";

import { useState } from "react";
import Link from "next/link";
import { useCustomer, type TrackedOrder } from "@/context/CustomerContext";
import { OrderStatusCard } from "@/components/OrderStatusCard";
import { isTrackableOrderId } from "@/lib/api";

export default function OrdersPage() {
  const { trackedOrders } = useCustomer();
  const [lookupId, setLookupId] = useState("");
  const [manualOrders, setManualOrders] = useState<TrackedOrder[]>([]);

  const allOrders = [
    ...trackedOrders,
    ...manualOrders.filter(
      (m) => !trackedOrders.some((t) => t.order_id === m.order_id)
    ),
  ].filter((o) => isTrackableOrderId(o.order_id));

  const advancePickups = allOrders.filter(
    (o) => Boolean(o.scheduled_for) || o.order_type === "pickup"
  );
  const regularOrders = allOrders.filter(
    (o) => !o.scheduled_for && o.order_type !== "pickup"
  );

  const handleLookup = (e: React.FormEvent) => {
    e.preventDefault();
    const id = lookupId.trim();
    if (!id) return;
    setManualOrders((prev) => [
      {
        order_id: id,
        status: "placed",
        eta_minutes: null,
        scheduled_for: null,
        created_at: "",
      },
      ...prev.filter((o) => o.order_id !== id),
    ]);
    setLookupId("");
  };

  return (
    <div className="w-full max-w-4xl space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900">My Orders</h1>
          <p className="text-sm text-zinc-500">Live status updates every 3 seconds.</p>
        </div>
        <form onSubmit={handleLookup} className="flex gap-2">
          <input
            type="text"
            value={lookupId}
            onChange={(e) => setLookupId(e.target.value)}
            placeholder="Track ID (e.g. ord_1001)"
            className="w-48 rounded-md border border-zinc-300 bg-white px-3 py-2 text-xs text-zinc-900"
          />
          <button
            type="submit"
            className="rounded-md bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800"
          >
            Track
          </button>
        </form>
      </div>

      {allOrders.length === 0 ? (
        <div className="space-y-3 rounded-md border border-zinc-200 bg-white p-10 text-center">
          <p className="text-base font-semibold text-zinc-800">No active orders yet</p>
          <p className="text-sm text-zinc-500">
            Order from Menu &amp; Chat, or enter <code className="font-mono">ord_1001</code> above.
          </p>
          <Link
            href="/menu"
            className="inline-block rounded-md bg-terracotta px-5 py-2.5 text-sm font-semibold text-white hover:bg-terracotta-dark"
          >
            Browse Menu &amp; Order
          </Link>
        </div>
      ) : (
        <div className="space-y-6">
          {advancePickups.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-indigo-800">
                Advance Pickups ({advancePickups.length})
              </h2>
              {advancePickups.map((o) => (
                <div key={o.order_id} className="space-y-1.5">
                  <div className="flex justify-end">
                    <Link
                      href={`/orders/${encodeURIComponent(o.order_id)}`}
                      className="text-xs font-semibold text-indigo-700 hover:underline"
                    >
                      Open Single Order View &rarr;
                    </Link>
                  </div>
                  <OrderStatusCard tracked={o} />
                </div>
              ))}
            </section>
          )}
          {regularOrders.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-sm font-bold uppercase tracking-wider text-zinc-600">
                Live &amp; Recent Orders ({regularOrders.length})
              </h2>
              {regularOrders.map((o) => (
                <div key={o.order_id} className="space-y-1.5">
                  <div className="flex justify-end">
                    <Link
                      href={`/orders/${encodeURIComponent(o.order_id)}`}
                      className="text-xs font-semibold text-terracotta hover:underline"
                    >
                      Open Single Order View &rarr;
                    </Link>
                  </div>
                  <OrderStatusCard tracked={o} />
                </div>
              ))}
            </section>
          )}
        </div>
      )}
    </div>
  );
}