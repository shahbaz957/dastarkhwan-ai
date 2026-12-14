"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  createMenuItem,
  deleteMenuItem,
  getInventory,
  getMenu,
  getRecipe,
  saveRecipe,
  toggleMenuAvailability,
  updateMenuItem,
} from "@/lib/admin-api";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../_components/AdminUI";

type MenuItem = Awaited<ReturnType<typeof getMenu>>["items"][number] & {
  auto_sold_out?: boolean;
  sold_out_reason?: string;
  prep_time_minutes?: number;
  aliases?: string[];
  tags?: string[];
  allergens?: string[];
  type?: string;
};

type Ingredient = Awaited<ReturnType<typeof getInventory>>["ingredients"][number];

type MenuFormState = {
  id: string;
  name: string;
  price: string;
  category: string;
  type: "item" | "deal";
  prep_time_minutes: string;
  aliases: string;
  tags: string;
  allergens: string;
};

const EMPTY_FORM: MenuFormState = {
  id: "",
  name: "",
  price: "",
  category: "mains",
  type: "item",
  prep_time_minutes: "20",
  aliases: "",
  tags: "",
  allergens: "",
};

function splitCsv(val: string): string[] {
  return val
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export default function MenuAvailabilityPage() {
  const [items, setItems] = useState<MenuItem[]>([]);
  const [ingredients, setIngredients] = useState<Ingredient[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  // Add / Edit form state
  const [showForm, setShowForm] = useState(false);
  const [editingItemId, setEditingItemId] = useState<string | null>(null);
  const [form, setForm] = useState<MenuFormState>(EMPTY_FORM);
  const [savingForm, setSavingForm] = useState(false);

  // Recipe modal/panel state
  const [recipeItem, setRecipeItem] = useState<MenuItem | null>(null);
  const [recipeLines, setRecipeLines] = useState<{ ingredient_id: string; qty: string }[]>([]);
  const [savingRecipe, setSavingRecipe] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [menuRes, invRes] = await Promise.all([
        getMenu(),
        getInventory().catch(() => ({ ingredients: [] as Ingredient[] })),
      ]);
      setItems(menuRes.items as MenuItem[]);
      setIngredients(invRes.ingredients || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load menu");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function openCreate() {
    setEditingItemId(null);
    setForm(EMPTY_FORM);
    setShowForm(true);
    setRecipeItem(null);
    setNotice(null);
  }

  function openEdit(item: MenuItem) {
    setEditingItemId(item.id);
    setForm({
      id: item.id,
      name: item.name,
      price: String(item.price),
      category: item.category || "mains",
      type: item.type === "deal" ? "deal" : "item",
      prep_time_minutes: String(item.prep_time_minutes || 20),
      aliases: (item.aliases || []).join(", "),
      tags: (item.tags || []).join(", "),
      allergens: (item.allergens || []).join(", "),
    });
    setShowForm(true);
    setRecipeItem(null);
    setNotice(null);
  }

  async function handleSaveForm(e: FormEvent) {
    e.preventDefault();
    const numericPrice = Number(form.price);
    if (!form.name.trim() || Number.isNaN(numericPrice) || numericPrice < 0) return;

    setSavingForm(true);
    setError(null);
    setNotice(null);
    try {
      const common = {
        name: form.name.trim(),
        price: Math.round(numericPrice),
        category: form.category.trim() || "mains",
        prep_time_minutes: Math.max(1, Math.round(Number(form.prep_time_minutes) || 20)),
        aliases: splitCsv(form.aliases),
        tags: splitCsv(form.tags),
        allergens: splitCsv(form.allergens),
      };
      if (editingItemId) {
        await updateMenuItem(editingItemId, common);
        setNotice(`Updated "${common.name}".`);
      } else {
        await createMenuItem({
          ...(form.id.trim() ? { id: form.id.trim() } : {}),
          ...common,
          type: form.type,
          available: true,
        });
        setNotice(`Created "${common.name}".`);
      }
      setShowForm(false);
      setEditingItemId(null);
      setForm(EMPTY_FORM);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save menu item");
    } finally {
      setSavingForm(false);
    }
  }

  async function handleToggle(item: MenuItem) {
    const nextAvailable = !item.available;
    setTogglingId(item.id);
    setError(null);
    try {
      await toggleMenuAvailability(item.id, nextAvailable);
      setItems((prev) =>
        prev.map((m) =>
          m.id === item.id ? { ...m, available: nextAvailable } : m
        )
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update availability"
      );
    } finally {
      setTogglingId(null);
    }
  }

  async function handleDelete(item: MenuItem) {
    if (!window.confirm(`Delete "${item.name}" from the menu?`)) return;
    setBusyId(item.id);
    setError(null);
    setNotice(null);
    try {
      await deleteMenuItem(item.id);
      setItems((prev) => prev.filter((m) => m.id !== item.id));
      setNotice(`Deleted "${item.name}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete item");
    } finally {
      setBusyId(null);
    }
  }

  async function openRecipe(item: MenuItem) {
    setShowForm(false);
    setRecipeItem(item);
    setNotice(null);
    setError(null);
    try {
      const res = await getRecipe(item.id);
      setRecipeLines(
        res.lines.map((l) => ({
          ingredient_id: l.ingredient_id,
          qty: String(l.qty),
        }))
      );
    } catch {
      setRecipeLines([]);
    }
  }

  async function handleSaveRecipe(e: FormEvent) {
    e.preventDefault();
    if (!recipeItem) return;
    setSavingRecipe(true);
    setError(null);
    setNotice(null);
    try {
      const cleaned = recipeLines
        .map((l) => ({ ingredient_id: l.ingredient_id, qty: Number(l.qty) }))
        .filter((l) => l.ingredient_id && l.qty > 0);
      await saveRecipe(recipeItem.id, cleaned);
      setNotice(`Saved recipe for "${recipeItem.name}".`);
      setRecipeItem(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save recipe");
    } finally {
      setSavingRecipe(false);
    }
  }

  if (loading) return <LoadingState label="Loading menu items..." />;
  if (error && items.length === 0) return <ErrorState message={error} onRetry={load} />;

  const categories = ["all", ...Array.from(new Set(items.map((i) => i.category)))];
  const filtered = items.filter((item) => {
    const matchesCat = category === "all" || item.category === category;
    const matchesSearch =
      !search.trim() ||
      item.name.toLowerCase().includes(search.trim().toLowerCase());
    return matchesCat && matchesSearch;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Menu Management"
        subtitle="Create, edit, delete dishes, link recipes, and toggle availability"
        action={
          <button
            type="button"
            onClick={openCreate}
            className="admin-btn-primary cursor-pointer"
          >
            + Add Dish / Deal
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
        <form onSubmit={handleSaveForm} className="admin-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-bold text-admin-text">
              {editingItemId ? `Edit Menu Item (${editingItemId})` : "Add New Dish / Deal"}
            </h3>
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setEditingItemId(null);
              }}
              className="admin-btn-secondary cursor-pointer text-sm py-1 px-3"
            >
              Cancel
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Dish / Deal Name *
              </label>
              <input
                type="text"
                required
                placeholder="e.g. Chicken Tikka"
                value={form.name}
                onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Price (Rs.) *
              </label>
              <input
                type="number"
                required
                min="0"
                placeholder="e.g. 550"
                value={form.price}
                onChange={(e) => setForm((f) => ({ ...f, price: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Category
              </label>
              <input
                type="text"
                placeholder="e.g. mains, drinks, deals"
                value={form.category}
                onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Prep Time (mins)
              </label>
              <input
                type="number"
                min="1"
                placeholder="e.g. 20"
                value={form.prep_time_minutes}
                onChange={(e) =>
                  setForm((f) => ({ ...f, prep_time_minutes: e.target.value }))
                }
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            {!editingItemId && (
              <div className="space-y-1">
                <label className="block text-xs font-semibold text-admin-text-muted">
                  Type
                </label>
                <select
                  value={form.type}
                  onChange={(e) =>
                    setForm((f) => ({
                      ...f,
                      type: e.target.value as "item" | "deal",
                    }))
                  }
                  className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
                >
                  <option value="item">Single Item</option>
                  <option value="deal">Combo Deal</option>
                </select>
              </div>
            )}
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Aliases (comma separated)
              </label>
              <input
                type="text"
                placeholder="e.g. tikka, bbq chicken"
                value={form.aliases}
                onChange={(e) => setForm((f) => ({ ...f, aliases: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Tags (comma separated)
              </label>
              <input
                type="text"
                placeholder="e.g. popular, spicy"
                value={form.tags}
                onChange={(e) => setForm((f) => ({ ...f, tags: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
            <div className="space-y-1">
              <label className="block text-xs font-semibold text-admin-text-muted">
                Allergens (comma separated)
              </label>
              <input
                type="text"
                placeholder="e.g. dairy, nuts"
                value={form.allergens}
                onChange={(e) => setForm((f) => ({ ...f, allergens: e.target.value }))}
                className="w-full rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setShowForm(false);
                setEditingItemId(null);
              }}
              className="admin-btn-secondary cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={savingForm}
              className="admin-btn-primary cursor-pointer"
            >
              {savingForm ? "Saving..." : editingItemId ? "Save Changes" : "Create Item"}
            </button>
          </div>
        </form>
      )}

      {recipeItem && (
        <form onSubmit={handleSaveRecipe} className="admin-card p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-lg font-bold text-admin-text">
              Recipe for {recipeItem.name}
            </h3>
            <button
              type="button"
              onClick={() => setRecipeItem(null)}
              className="admin-btn-secondary cursor-pointer text-sm py-1 px-3"
            >
              Close
            </button>
          </div>
          <div className="space-y-2">
            {recipeLines.length === 0 && (
              <p className="text-sm text-admin-text-muted">
                No ingredients linked yet. Add an ingredient below.
              </p>
            )}
            {recipeLines.map((line, idx) => (
              <div key={idx} className="flex flex-wrap gap-2 items-center">
                <select
                  value={line.ingredient_id}
                  onChange={(e) =>
                    setRecipeLines((prev) =>
                      prev.map((row, i) =>
                        i === idx ? { ...row, ingredient_id: e.target.value } : row
                      )
                    )
                  }
                  className="flex-1 min-w-[180px] rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
                >
                  <option value="">Select ingredient...</option>
                  {ingredients.map((ing) => (
                    <option key={ing.ingredient_id} value={ing.ingredient_id}>
                      {ing.name} ({ing.unit})
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  step="0.05"
                  min="0.01"
                  required
                  placeholder="Qty per dish"
                  value={line.qty}
                  onChange={(e) =>
                    setRecipeLines((prev) =>
                      prev.map((row, i) =>
                        i === idx ? { ...row, qty: e.target.value } : row
                      )
                    )
                  }
                  className="w-36 rounded-md border border-admin-border bg-admin-surface px-3 py-2 text-base"
                />
                <button
                  type="button"
                  onClick={() =>
                    setRecipeLines((prev) => prev.filter((_, i) => i !== idx))
                  }
                  className="admin-btn-secondary cursor-pointer text-sm py-2 px-3"
                >
                  Remove
                </button>
              </div>
            ))}
          </div>
          <div className="flex flex-wrap justify-between gap-2">
            <button
              type="button"
              onClick={() =>
                setRecipeLines((prev) => [
                  ...prev,
                  {
                    ingredient_id: ingredients[0]?.ingredient_id || "",
                    qty: "0.25",
                  },
                ])
              }
              className="admin-btn-secondary cursor-pointer text-sm"
            >
              + Add Ingredient
            </button>
            <button
              type="submit"
              disabled={savingRecipe}
              className="admin-btn-primary cursor-pointer"
            >
              {savingRecipe ? "Saving..." : "Save Recipe"}
            </button>
          </div>
        </form>
      )}

      <div className="admin-card p-4 flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search dish name..."
          className="flex-1 rounded-md border border-admin-border bg-admin-surface px-4 py-2 text-base"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-md border border-admin-border bg-admin-surface px-4 py-2 text-base capitalize"
        >
          {categories.map((c) => (
            <option key={c} value={c}>
              {c === "all" ? "All Categories" : c}
            </option>
          ))}
        </select>
      </div>

      {filtered.length === 0 ? (
        <EmptyState
          title="No matching dishes"
          description="Try another search, category, or click Add Dish / Deal."
        />
      ) : (
        <div className="admin-card divide-y divide-admin-border">
          {filtered.map((item) => {
            const isAutoBlocked = !item.available && item.auto_sold_out;

            return (
              <div
                key={item.id}
                className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <p className="text-xl font-bold text-admin-text">
                      {item.name}
                    </p>
                    <StatusBadge
                      label={item.available ? "Available" : "Sold Out"}
                      tone={item.available ? "success" : "danger"}
                    />
                    {item.type === "deal" && (
                      <StatusBadge label="Deal" tone="info" />
                    )}
                    {isAutoBlocked && (
                      <StatusBadge
                        label={
                          item.sold_out_reason ||
                          "Unavailable — ingredient finished"
                        }
                        tone="warn"
                      />
                    )}
                  </div>
                  <p className="text-base text-admin-text-muted mt-1 capitalize">
                    {item.category} • Rs. {item.price}
                    {item.prep_time_minutes ? ` • ${item.prep_time_minutes} min` : ""}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => openEdit(item)}
                    className="admin-btn-secondary cursor-pointer text-sm py-1.5 px-3"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => openRecipe(item)}
                    className="admin-btn-secondary cursor-pointer text-sm py-1.5 px-3"
                  >
                    Recipe
                  </button>
                  <button
                    type="button"
                    onClick={() => handleToggle(item)}
                    disabled={togglingId === item.id}
                    className={`${item.available ? "admin-btn-secondary" : "admin-btn-primary"} cursor-pointer text-sm py-1.5 px-3`}
                  >
                    {togglingId === item.id
                      ? "Saving..."
                      : item.available
                        ? "Mark Sold Out"
                        : "Mark Available"}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(item)}
                    disabled={busyId === item.id}
                    className="admin-btn-secondary cursor-pointer text-sm py-1.5 px-3"
                  >
                    Delete
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
