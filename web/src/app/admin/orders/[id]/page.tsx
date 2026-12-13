"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import {
  getKitchenQueue,
  getOrderById,
  updateOrderStatus,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../../_components/AdminUI";

const STATUS_FLOW = ["placed", "accepted", "preparing", "ready", "completed"];

type OrderDetail = Awaited<ReturnType<typeof getOrderById>> & {
  customer_name?: string;
  phone_masked?: string;
  evaluation?: { passed: boolean; mismatches: string[] };
  kitchen_summary?: string;
};

function OrderDetailContent() {
  const params = useParams<{ id: string }>();
  const orderId = params?.id || "";

  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);

  const load = useCallback(async () => {
    if (!orderId) return;
    setError(null);
    try {
      const [detail, queue] = await Promise.all([
        getOrderById(orderId),
        getKitchenQueue().catch(() => null),
      ]);
      const match = queue?.orders.find((o) => o.order_id === orderId);
      setOrder({
        ...detail,
        customer_name: match?.customer_name ?? "Customer",
        phone_masked: match?.phone_masked ?? "***",
        evaluation: match?.evaluation ?? { passed: true, mismatches: [] },
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load order");
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState label="Loading order details..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!order) return <EmptyState title="Order not found" />;

  const currentIndex = STATUS_FLOW.indexOf(order.status);
  const nextStatus =
    currentIndex >= 0 && currentIndex < STATUS_FLOW.length - 1
      ? STATUS_FLOW[currentIndex + 1]
      : null;

  async function handleNextStatus() {
    if (!nextStatus || !order) return;
    setUpdating(true);
    try {
      await updateOrderStatus(order.order_id, { status: nextStatus });
      setOrder({ ...order, status: nextStatus });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update status");
    } finally {
      setUpdating(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Order #${order.order_id}`}
        subtitle={`${order.customer_name} • ${order.phone_masked}`}
        action={
          <Link href="/admin/kitchen" className="admin-btn-secondary inline-block">
            Back to Queue
          </Link>
        }
      />

      {order.evaluation && !order.evaluation.passed && (
        <div className="rounded-md border-2 border-admin-danger-border bg-admin-danger-bg p-5 text-admin-danger-text">
          <p className="text-lg font-bold">Evaluation Failed — Review Before Cooking</p>
          <ul className="list-disc pl-5 mt-2 text-base">
            {order.evaluation.mismatches.map((m, i) => (
              <li key={i}>{m}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <section className="admin-card p-6 lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-xl font-bold text-admin-text">Items</h3>
            <StatusBadge
              label={order.status}
              tone={getStatusTone(order.status)}
            />
          </div>

          <div className="divide-y divide-admin-border">
            {order.items.map((item, idx) => (
              <div
                key={`${item.item_id}-${idx}`}
                className="py-3 flex items-center justify-between text-lg"
              >
                <div>
                  <p className="font-semibold text-admin-text">
                    {item.qty}× {item.name}
                  </p>
                  {item.modifiers?.spice_level && (
                    <p className="text-sm text-admin-text-muted">
                      Spice: {item.modifiers.spice_level}
                    </p>
                  )}
                </div>
                <p className="font-bold text-admin-text">Rs. {item.line_total}</p>
              </div>
            ))}
          </div>

          <div className="pt-4 border-t border-admin-border space-y-1 text-base">
            <div className="flex justify-between text-admin-text-muted">
              <span>Subtotal</span>
              <span>Rs. {order.subtotal}</span>
            </div>
            <div className="flex justify-between text-admin-text-muted">
              <span>Tax</span>
              <span>Rs. {order.tax}</span>
            </div>
            <div className="flex justify-between text-xl font-bold text-admin-text pt-1">
              <span>Total</span>
              <span>Rs. {order.total}</span>
            </div>
          </div>
        </section>

        <section className="admin-card p-6 space-y-5">
          <div>
            <h3 className="text-xl font-bold text-admin-text mb-3">
              Status Progress
            </h3>
            <ol className="space-y-2">
              {STATUS_FLOW.map((step, i) => {
                const done = i <= currentIndex;
                return (
                  <li
                    key={step}
                    className={`rounded-md px-3.5 py-2 text-base font-semibold capitalize border ${
                      done
                        ? "bg-admin-success-bg text-admin-success-text border-admin-success-border"
                        : "bg-admin-surface-muted text-admin-text-muted border-admin-border"
                    }`}
                  >
                    {done ? "✓ " : ""}
                    {step}
                  </li>
                );
              })}
            </ol>
          </div>

          {nextStatus && (
            <button
              onClick={handleNextStatus}
              disabled={updating}
              className="admin-btn-primary w-full text-lg capitalize"
            >
              {updating ? "Updating..." : `Move to ${nextStatus}`}
            </button>
          )}
        </section>
      </div>
    </div>
  );
}

export default function OrderDetailPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading order details..." />}>
      <OrderDetailContent />
    </Suspense>
  );
}
