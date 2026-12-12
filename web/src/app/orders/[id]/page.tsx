"use client";

import { Suspense } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useCustomer, type TrackedOrder } from "@/context/CustomerContext";
import { OrderStatusCard } from "@/components/OrderStatusCard";

function SingleOrderContent() {
  const params = useParams<{ id: string }>();
  const orderId = decodeURIComponent(params?.id || "");
  const { trackedOrders } = useCustomer();

  const existing = trackedOrders.find((o) => o.order_id === orderId);
  const tracked: TrackedOrder = existing ?? {
    order_id: orderId,
    status: "placed",
    eta_minutes: null,
    scheduled_for: null,
    created_at: "",
  };

  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex items-center justify-between">
        <Link
          href="/orders"
          className="text-xs font-semibold text-amber-700 hover:text-amber-800"
        >
          &larr; Back to All Orders
        </Link>
        <span className="font-mono text-xs text-zinc-500">Live Status</span>
      </div>

      {orderId ? (
        <OrderStatusCard tracked={tracked} />
      ) : (
        <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-600">
          Invalid order ID.
        </div>
      )}
    </div>
  );
}

export default function SingleOrderPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-3xl rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
          Loading order status...
        </div>
      }
    >
      <SingleOrderContent />
    </Suspense>
  );
}