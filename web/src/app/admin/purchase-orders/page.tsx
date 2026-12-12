"use client";

import { useCallback, useEffect, useState } from "react";
import {
  createPurchaseOrder,
  getInventoryAlerts,
  updatePurchaseOrder,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  getStatusTone,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type PurchaseOrder = Awaited<ReturnType<typeof createPurchaseOrder>>;

export default function PurchaseOrdersPage() {
  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [alertsRes, draft] = await Promise.all([
        getInventoryAlerts(),
        createPurchaseOrder({}),
      ]);
      const extra = alertsRes.alerts
        .filter((a) => a.type === "low_stock" && a.suggested_order_qty)
        .filter(
          (a) =>
            !draft.items.some((i) => i.ingredient_id === a.ingredient_id)
        )
        .map((a, idx) => ({
          ...draft,
          purchase_order_id: `po_${502 + idx}`,
          items: [
            {
              ingredient_id: a.ingredient_id,
              name: a.ingredient_id,
              qty: a.suggested_order_qty || 5,
              unit: a.unit || "kg",
              supplier: "Default Supplier",
              reason: a.message,
            },
          ],
        }));
      setOrders([draft, ...extra]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load purchase orders"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function changeStatus(id: string, status: string) {
    setBusyId(id);
    try {
      const res = await updatePurchaseOrder(id, status);
      setOrders((prev) =>
        prev.map((po) =>
          po.purchase_order_id === id ? { ...po, status: res.status } : po
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update purchase order"
      );
    } finally {
      setBusyId(null);
    }
  }

  if (loading) return <LoadingState label="Loading purchase orders..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (orders.length === 0) {
    return (
      <EmptyState
        title="No purchase orders"
        description="Agent-drafted reorder suggestions will appear here."
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Purchase Orders"
        subtitle="Approve agent-drafted reorders and mark deliveries received"
      />

      <div className="space-y-4">
        {orders.map((po) => (
          <article key={po.purchase_order_id} className="admin-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="text-xl font-bold text-admin-text">
                  #{po.purchase_order_id}
                </span>
                <span className="ml-3 text-sm text-admin-text-muted">
                  Created by: {po.created_by}
                </span>
              </div>
              <StatusBadge label={po.status} tone={getStatusTone(po.status)} />
            </div>

            <div className="divide-y divide-admin-border">
              {po.items.map((item, i) => (
                <div
                  key={`${item.ingredient_id}-${i}`}
                  className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                >
                  <div>
                    <p className="text-lg font-bold text-admin-text">
                      {item.name} — {item.qty} {item.unit}
                    </p>
                    <p className="text-sm text-admin-text-muted">
                      Supplier: {item.supplier} • Reason: {item.reason}
                    </p>
                  </div>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              {po.status === "draft" && (
                <>
                  <button
                    onClick={() =>
                      changeStatus(po.purchase_order_id, "approved")
                    }
                    disabled={busyId === po.purchase_order_id}
                    className="admin-btn-primary"
                  >
                    Approve Order
                  </button>
                  <button
                    onClick={() =>
                      changeStatus(po.purchase_order_id, "rejected")
                    }
                    disabled={busyId === po.purchase_order_id}
                    className="admin-btn-secondary"
                  >
                    Reject
                  </button>
                </>
              )}
              {po.status === "approved" && (
                <button
                  onClick={() => changeStatus(po.purchase_order_id, "received")}
                  disabled={busyId === po.purchase_order_id}
                  className="admin-btn-primary"
                >
                  Mark Received (Update Stock)
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
