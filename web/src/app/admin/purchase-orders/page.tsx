"use client";

import { useCallback, useEffect, useState } from "react";
import {
  createPurchaseOrder,
  deletePurchaseOrder,
  getPurchaseOrders,
  PurchaseOrderRecord,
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

export default function PurchaseOrdersPage() {
  const [orders, setOrders] = useState<PurchaseOrderRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [drafting, setDrafting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getPurchaseOrders();
      setOrders(res.purchase_orders || []);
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

  async function handleDraftFromAlerts() {
    setDrafting(true);
    setError(null);
    setNotice(null);
    try {
      await createPurchaseOrder({});
      await load();
      setNotice("Draft purchase order created for low-stock ingredients.");
    } catch (err) {
      const msg =
        err instanceof Error ? err.message : "Failed to draft purchase order";
      if (msg.toLowerCase().includes("sufficiently stocked")) {
        setNotice(msg);
      } else {
        setError(msg);
      }
    } finally {
      setDrafting(false);
    }
  }

  async function handleDelete(id: string) {
    setBusyId(id);
    try {
      await deletePurchaseOrder(id);
      setOrders((prev) => prev.filter((po) => po.purchase_order_id !== id));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete purchase order"
      );
    } finally {
      setBusyId(null);
    }
  }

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

  return (
    <div className="space-y-6">
      <PageHeader
        title="Purchase Orders"
        subtitle="Approve agent-drafted reorders and mark deliveries received"
        action={
          <button
            type="button"
            onClick={handleDraftFromAlerts}
            disabled={drafting}
            className="admin-btn-primary"
          >
            {drafting ? "Drafting..." : "Draft PO from Low Stock"}
          </button>
        }
      />

      {notice && (
        <div className="rounded-md border border-admin-info-border bg-admin-info-bg px-4 py-3 text-sm font-semibold text-admin-info-text">
          {notice}
        </div>
      )}

      {orders.length === 0 ? (
        <EmptyState
          title="No purchase orders"
          description="Click 'Draft PO from Low Stock' or ask the AI Copilot to create one."
        />
      ) : (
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
                {po.items.length === 0 ? (
                  <p className="py-3 text-sm text-admin-text-muted">
                    No items in this draft — you can delete it below.
                  </p>
                ) : (
                  po.items.map((item, i) => (
                    <div
                      key={`${item.ingredient_id}-${i}`}
                      className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div>
                        <p className="text-lg font-bold text-admin-text">
                          {item.name} — {item.qty} {item.unit}
                        </p>
                        <p className="text-sm text-admin-text-muted">
                          Supplier: {item.supplier}
                          {item.reason ? ` • Reason: ${item.reason}` : ""}
                        </p>
                      </div>
                    </div>
                  ))
                )}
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
                    <button
                      onClick={() => handleDelete(po.purchase_order_id)}
                      disabled={busyId === po.purchase_order_id}
                      className="admin-btn-secondary"
                    >
                      Delete Draft
                    </button>
                  </>
                )}
                {po.status === "rejected" && (
                  <button
                    onClick={() => handleDelete(po.purchase_order_id)}
                    disabled={busyId === po.purchase_order_id}
                    className="admin-btn-secondary"
                  >
                    Delete
                  </button>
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
      )}
    </div>
  );
}
