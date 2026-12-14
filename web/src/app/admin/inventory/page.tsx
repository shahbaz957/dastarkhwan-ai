"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  adjustInventory,
  createIngredient,
  deleteIngredient,
  getInventory,
  updateIngredient,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type Ingredient = Awaited<ReturnType<typeof getInventory>>["ingredients"][number];

type IngredientFormState = {
  ingredient_id: string;
  name: string;
  unit: string;
  stock: string;
  low_threshold: string;
  expiry_date: string;
  supplier: string;
};

const EMPTY_ING_FORM: IngredientFormState = {
  ingredient_id: "",
  name: "",
  unit: "kg",
  stock: "0",
  low_threshold: "5",
  expiry_date: "",
  supplier: "",
};

function isExpired(expiryDate: string | null | undefined) {
  if (!expiryDate) return false;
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

  // Add / Edit Ingredient CRUD state
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [ingForm, setIngForm] = useState<IngredientFormState>(EMPTY_ING_FORM);
  const [savingIng, setSavingIng] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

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

  function openCreate() {
    setEditingId(null);
    setIngForm(EMPTY_ING_FORM);
    setShowForm(true);
    setNotice(null);
    setError(null);
  }

  function openEdit(item: Ingredient) {
    setEditingId(item.ingredient_id);
    setIngForm({
      ingredient_id: item.ingredient_id,
      name: item.name,
      unit: item.unit,
      stock: String(item.stock),
      low_threshold: String(item.low_threshold),
      expiry_date: item.expiry_date || "",
      supplier: item.supplier || "",
    });
    setShowForm(true);
    setNotice(null);
    setError(null);
  }

  async function handleSaveIngredient(e: FormEvent) {
    e.preventDefault();
    if (!ingForm.name.trim()) return;
    setSavingIng(true);
    setError(null);
    setNotice(null);
    try {
      if (editingId) {
        await updateIngredient(editingId, {
          name: ingForm.name.trim(),
          unit: ingForm.unit.trim() || "kg",
          low_threshold: Math.max(0, Number(ingForm.low_threshold) || 0),
          expiry_date: ingForm.expiry_date.trim() || undefined,
          supplier: ingForm.supplier.trim() || undefined,
        });
        setNotice(`Updated ingredient "${ingForm.name.trim()}".`);
      } else {
        const slug =
          ingForm.ingredient_id.trim() ||
          ingForm.name
            .trim()
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, "_")
            .replace(/^_|_$/g, "");
        await createIngredient({
          ingredient_id: slug,
          name: ingForm.name.trim(),
          unit: ingForm.unit.trim() || "kg",
          stock: Math.max(0, Number(ingForm.stock) || 0),
          low_threshold: Math.max(0, Number(ingForm.low_threshold) || 0),
          expiry_date: ingForm.expiry_date.trim() || undefined,
          supplier: ingForm.supplier.trim() || undefined,
        });
        setNotice(`Added ingredient "${ingForm.name.trim()}".`);
      }
      setShowForm(false);
      setEditingId(null);
      setIngForm(EMPTY_ING_FORM);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save ingredient");
    } finally {
      setSavingIng(false);
    }
  }

  async function handleDeleteIngredient(item: Ingredient) {
    if (!window.confirm(`Delete ingredient "${item.name}"?`)) return;
    setBusyId(item.ingredient_id);
    setError(null);
    setNotice(null);
    try {
      await deleteIngredient(item.ingredient_id);
      setIngredients((prev) =>
        prev.filter((i) => i.ingredient_id !== item.ingredient_id)
      );
      setNotice(`Deleted ingredient "${item.name}".`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete ingredient"
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleAdjust(e: FormEvent) {
    e.preventDefault();
    const numericQty = Number(qty);
    if (!selectedId || !numericQty || numericQty <= 0) return;

    setSaving(true);
    setNotice(null);
    setError(null);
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
  if (error && ingredients.length === 0) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory & Stock"
        subtitle="Add, edit, delete ingredients and apply stock adjustments • Low stock is yellow • Finished or expired is red"
        action={
          <button
            type="button"
            onClick={openCreate}
            className="admin-btn-primary cursor-pointer"
          >
            + Add Ingredient
          </button>
        }
      />

      {error && (
        <div className="rounded-md border border-admin-danger-border bg-admin-danger-bg px-4 py-3 text-sm font-semibold text-admin-danger-text">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-md border border-admin-success-border bg-admin-success-bg px-4 py-3 text-sm font-semibold text-admin-success-text">
          {notice}
        </div>
      )}

      {showForm && (
        <form onSubmit={handleSaveIngredient} className="admin-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-bold text-admin-text">
              {editingId ? `Edit Ingredient (${editingId})` : "Add New Ingredient"}
            </h3>
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setEditingId(null);
              }}
              className="admin-btn-secondary cursor-pointer text-sm py-1 px-3"
            >
              Cancel
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {!editingId && (
              <div className="space-y-1">
                <label className="block text-xs font-semibold text-admin-text-muted">
                  Ingredient ID (optional)
                </label>
                <input
                  type="text"
                  placeholder="e.g. garlic"
                  value={ingForm.ingredient_id}
                  onChange={(e) =>
                    setIngForm((f) => ({ ...f, ingredient_id: e.target.value }))
                  }
                  className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
                />
              </div>
            )}
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Ingredient Name *
              </label>
              <input
                type="text"
                required
                placeholder="e.g. Garlic"
                value={ingForm.name}
                onChange={(e) => setIngForm((f) => ({ ...f, name: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Unit *
              </label>
              <input
                type="text"
                required
                placeholder="e.g. kg, pcs, L"
                value={ingForm.unit}
                onChange={(e) => setIngForm((f) => ({ ...f, unit: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            {!editingId && (
              <div className="space-y-1">
                <label className="block text-xs font-semibold text-admin-text-muted">
                  Opening Stock
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  placeholder="e.g. 10"
                  value={ingForm.stock}
                  onChange={(e) =>
                    setIngForm((f) => ({ ...f, stock: e.target.value }))
                  }
                  className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
                />
              </div>
            )}
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Low Stock Threshold
              </label>
              <input
                type="number"
                step="0.1"
                min="0"
                placeholder="e.g. 5"
                value={ingForm.low_threshold}
                onChange={(e) =>
                  setIngForm((f) => ({ ...f, low_threshold: e.target.value }))
                }
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Expiry Date
              </label>
              <input
                type="date"
                value={ingForm.expiry_date}
                onChange={(e) =>
                  setIngForm((f) => ({ ...f, expiry_date: e.target.value }))
                }
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Supplier Name
              </label>
              <input
                type="text"
                placeholder="e.g. Fresh Farms"
                value={ingForm.supplier}
                onChange={(e) =>
                  setIngForm((f) => ({ ...f, supplier: e.target.value }))
                }
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setEditingId(null);
              }}
              className="admin-btn-secondary cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingIng}
              className="admin-btn-primary cursor-pointer"
            >
              {savingIng
                ? "Saving..."
                : editingId
                  ? "Save Changes"
                  : "Create Ingredient"}
            </button>
          </div>
        </form>
      )}

      <form onSubmit={handleAdjust} className="admin-card p-5 space-y-4">
        <h3 className="text-lg font-bold text-admin-text">
          Stock Adjustment (In / Out / Wastage)
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-md border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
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
            className="rounded-md border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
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
            className="rounded-md border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          />

          <input
            type="text"
            placeholder="Reason (optional)"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="rounded-md border border-admin-border bg-admin-surface px-3 py-2.5 text-base"
          />
        </div>

        <div className="flex items-center justify-end gap-3">
          <button type="submit" disabled={saving} className="admin-btn-primary cursor-pointer">
            {saving ? "Saving..." : "Apply Stock Change"}
          </button>
        </div>
      </form>

      {ingredients.length === 0 ? (
        <EmptyState title="No inventory items found" />
      ) : (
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
                <th className="p-4 font-bold">Actions</th>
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
                    <td className="p-4">{item.expiry_date || "—"}</td>
                    <td className="p-4 text-admin-text-muted">{item.supplier || "—"}</td>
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
                    <td className="p-4">
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => openEdit(item)}
                          className="admin-btn-secondary cursor-pointer text-xs py-1 px-2.5"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteIngredient(item)}
                          disabled={busyId === item.ingredient_id}
                          className="admin-btn-secondary cursor-pointer text-xs py-1 px-2.5"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
