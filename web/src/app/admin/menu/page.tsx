"use client";

import { useCallback, useEffect, useState } from "react";
import { getMenu, toggleMenuAvailability } from "@/lib/admin-api";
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
};

export default function MenuAvailabilityPage() {
  const [items, setItems] = useState<MenuItem[]>([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await getMenu();
      setItems(res.items as MenuItem[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load menu");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleToggle(item: MenuItem) {
    const nextAvailable = !item.available;
    setTogglingId(item.id);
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

  if (loading) return <LoadingState label="Loading menu items..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (items.length === 0) return <EmptyState title="No menu items found" />;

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
        title="Menu Availability"
        subtitle="Toggle items available or sold out for customers"
      />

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
        <EmptyState title="No matching dishes" description="Try another search or category." />
      ) : (
      <div className="admin-card divide-y divide-admin-border">
        {filtered.map((item) => {
          const isAutoBlocked = !item.available && item.auto_sold_out;

          return (
            <div
              key={item.id}
              className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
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
                </p>
              </div>

              <button
                onClick={() => handleToggle(item)}
                disabled={togglingId === item.id}
                className={
                  item.available ? "admin-btn-secondary" : "admin-btn-primary"
                }
              >
                {togglingId === item.id
                  ? "Saving..."
                  : item.available
                    ? "Mark Sold Out"
                    : "Mark Available"}
              </button>
            </div>
          );
        })}
      </div>
      )}
    </div>
  );
}
