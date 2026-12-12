"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { adjustInventory, getInventory } from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type Ingredient = Awaited<ReturnType<typeof getInventory>>["ingredients"][number];

function isExpired(expiryDate: string) {
  return new Date(expiryDate).getTime() < Date.now();
}

export default function InventoryPage() {
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState("");
  const [adjType, setAdjType] = useState<"in" | "out" | "wastage">("in");
  const [qty, setQty] = useState("");
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getInventory();
      setIngredients(res.ingredients);
      if (res.ingredients.length > 0) {
        setSelectedId((prev) => prev || res.ingredients[0].ingredient_id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load inventory");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleAdjust(e: FormEvent) {
    e.preventDefault();
    const numericQty = Number(qty);
    if (!selectedId || !numericQty || numericQty <= 0) return;

    setSaving(true);
    setNotice(null);
    try {
      await adjustInventory(selectedId, {
        type: adjType,
        qty: numericQty,
        reason: reason || undefined,
      });
      setIngredients((prev) =>
        prev.map((item) => {
          if (item.ingredient_id !== selectedId) return item;
          const nextStock =
            adjType === "in"
              ? item.stock + numericQty
              : Math.max(0, item.stock - numericQty);
          return { ...item, stock: nextStock };
        })
      );
      setNotice(`Updated ${selectedId} (${adjType}: ${numericQty})`);
      setQty("");
      setReason("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <LoadingState label="Loading inventory..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (ingredients.length === 0) {
    return <EmptyState title="No inventory items found" />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory & Stock"
        subtitle="Low stock is yellow • Finished or expired is red"
      />

      <form onSubmit={handleAdjust} className="admin-card p-5 space-y-4">
        <h3 className="text-lg font-bold text-admin-text">
          Stock Adjustment (In / Out / Wastage)
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-lg border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          >
            {ingredients.map((item) => (
              <option key={item.ingredient_id} value={item.ingredient_id}>
                {item.name} ({item.unit})
              </option>
            ))}
          </select>

          <select
            value={adjType}
            onChange={(e) =>
              setAdjType(e.target.value as "in" | "out" | "wastage")
            }
            className="rounded-lg border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          >
            <option value="in">Stock In (Delivery)</option>
            <option value="out">Stock Out</option>
            <option value="wastage">Wastage</option>
          </select>

          <input
            type="number"
            step="0.1"
            min="0.1"
            required
            placeholder="Quantity"
            value={qty}
            onChange={(e) => setQty(e.target.value)}
            className="rounded-lg border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          />

          <input
            type="text"
            placeholder="Reason (optional)"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="rounded-lg border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          />
        </div>

        <div className="flex items-center justify-between gap-3">
          {notice ? (
            <p className="text-sm font-semibold text-admin-success-text">
              {notice}
            </p>
          ) : (
            <span />
          )}
          <button type="submit" disabled={saving} className="admin-btn-primary">
            {saving ? "Saving..." : "Apply Stock Change"}
          </button>
        </div>
      </form>

      <div className="admin-card overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-admin-border bg-admin-surface-muted text-sm uppercase text-admin-text-muted">
              <th className="p-4 font-bold">Ingredient</th>
              <th className="p-4 font-bold">Stock</th>
              <th className="p-4 font-bold">Threshold</th>
              <th className="p-4 font-bold">Expiry</th>
              <th className="p-4 font-bold">Supplier</th>
              <th className="p-4 font-bold">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-admin-border text-base">
            {ingredients.map((item) => {
              const expired = isExpired(item.expiry_date);
              const finished = item.stock <= 0;
              const low = !finished && item.stock <= item.low_threshold;

              const rowBg =
                finished || expired
                  ? "bg-admin-danger-bg/40"
                  : low
                    ? "bg-admin-warn-bg/50"
                    : "";

              return (
                <tr key={item.ingredient_id} className={rowBg}>
                  <td className="p-4 font-bold text-admin-text">{item.name}</td>
                  <td className="p-4 font-semibold">
                    {item.stock} {item.unit}
                  </td>
                  <td className="p-4 text-admin-text-muted">
                    {item.low_threshold} {item.unit}
                  </td>
                  <td className="p-4">{item.expiry_date}</td>
                  <td className="p-4 text-admin-text-muted">{item.supplier}</td>
                  <td className="p-4">
                    {finished ? (
                      <StatusBadge label="Finished" tone="danger" />
                    ) : expired ? (
                      <StatusBadge label="Expired" tone="danger" />
                    ) : low ? (
                      <StatusBadge label="Low Stock" tone="warn" />
                    ) : (
                      <StatusBadge label="OK" tone="success" />
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
