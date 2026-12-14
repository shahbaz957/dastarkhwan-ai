"use client";

import { useMemo, useState } from "react";
import type { MenuItem } from "@/types/customer";
import { useCustomer } from "@/context/CustomerContext";
import { DealCustomizeSheet } from "./DealCustomizeSheet";

export function MenuSection() {
  const {
    menu,
    menuLoading,
    menuError,
    refreshMenu,
    sendChatMessage,
    chatLoading,
    people,
    activePerson,
    setActivePerson,
    addPerson,
  } = useCustomer();

  const [category, setCategory] = useState<string>("all");
  const [search, setSearch] = useState<string>("");
  const [activeDeal, setActiveDeal] = useState<MenuItem | null>(null);
  const [newPersonName, setNewPersonName] = useState<string>("");

  const categories = useMemo(() => {
    const cats = Array.from(new Set(menu.map((m) => m.category)));
    return ["all", ...cats];
  }, [menu]);

  const filteredItems = useMemo(() => {
    const q = search.trim().toLowerCase();
    return menu.filter((item) => {
      if (category !== "all" && item.category !== category) return false;
      if (!q) return true;
      return (
        item.name.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q) ||
        item.aliases.some((a) => a.toLowerCase().includes(q)) ||
        item.tags.some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [menu, category, search]);

  const handleQuickAdd = async (item: MenuItem) => {
    if (!item.available) return;
    if (item.type === "deal" && item.slots && item.slots.length > 0) {
      setActiveDeal(item);
      return;
    }
    const personClause = activePerson ? ` for ${activePerson}` : "";
    await sendChatMessage(`Add 1 ${item.name}${personClause}`, "text");
  };

  if (menuLoading) {
    return (
      <section className="rounded-md border border-border-warm bg-surface p-5">
        <div className="mb-4 h-6 w-40 animate-pulse rounded bg-zinc-200" />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-32 animate-pulse rounded-md border border-zinc-100 bg-surface-soft"
            />
          ))}
        </div>
      </section>
    );
  }

  if (menuError) {
    return (
      <section className="rounded-md border border-danger-border bg-danger-soft p-6 text-center">
        <p className="text-sm font-semibold text-danger">
          Unable to load menu: {menuError}
        </p>
        <button
          type="button"
          onClick={refreshMenu}
          className="mt-3 rounded-md bg-danger px-4 py-2 text-xs font-semibold text-white hover:opacity-90"
        >
          Retry
        </button>
      </section>
    );
  }

  return (
    <section className="space-y-4">
      {/* Group Ordering Person Selector Bar (Module 5) */}
      <div className="rounded-md border border-border-warm bg-surface p-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-semibold text-ink-muted">
              Ordering for:
            </span>
            <button
              type="button"
              onClick={() => setActivePerson(null)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                activePerson === null
                  ? "bg-ink text-white"
                  : "bg-surface-soft text-ink-muted hover:bg-surface-soft"
              }`}
            >
              Shared
            </button>
            {people.map((person) => (
              <button
                key={person}
                type="button"
                onClick={() => setActivePerson(person)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                  activePerson === person
                    ? "bg-terracotta text-white"
                    : "bg-brand-soft text-warn-text hover:bg-brand-soft"
                }`}
              >
                {person}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              addPerson(newPersonName);
              setNewPersonName("");
            }}
            className="flex items-center gap-1.5"
          >
            <input
              type="text"
              value={newPersonName}
              onChange={(e) => setNewPersonName(e.target.value)}
              placeholder="Add person..."
              className="w-28 rounded-md border border-border-warm px-2 py-1 text-xs text-ink focus:border-terracotta focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-md border border-warn-border bg-brand-soft px-2.5 py-1 text-xs font-semibold text-warn-text hover:bg-brand-soft"
            >
              + Person
            </button>
          </form>
        </div>
      </div>

      {/* Search & Category Tabs */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-md px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                category === cat
                  ? "bg-terracotta text-white"
                  : "border border-border-warm bg-surface text-ink-muted hover:bg-canvas"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search menu (karahi, بریانی, deal)..."
          className="w-full rounded-md border border-border-warm bg-surface px-3.5 py-2 text-sm text-ink focus:border-terracotta focus:outline-none sm:w-64"
        />
      </div>

      {/* Menu Grid */}
      {filteredItems.length === 0 ? (
        <div className="rounded-md border border-border-warm bg-surface p-8 text-center text-sm text-ink-muted">
          No menu items match &ldquo;{search}&rdquo;.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {filteredItems.map((item) => {
            const isDeal = item.type === "deal";
            const soldOut = !item.available;

            return (
              <div
                key={item.id}
                className={`flex flex-col justify-between rounded-md border p-4 transition-all ${
                  soldOut
                    ? "border-border-warm bg-surface-soft/80 opacity-60 grayscale"
                    : isDeal
                    ? "border-warn-border bg-linear-to-br from-brand-soft/70 to-white shadow-xs"
                    : "border-border-warm bg-surface shadow-xs hover:border-warn-border"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <h3 className="text-base font-bold text-ink">
                          {item.name}
                        </h3>
                        {isDeal && (
                          <span className="rounded-md bg-terracotta px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                            Deal
                          </span>
                        )}
                        {soldOut && (
                          <span className="rounded-md bg-zinc-700 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                            Sold Out
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs capitalize text-ink-muted">
                        {item.category} • ~{item.prep_time_minutes} min prep
                      </p>
                    </div>
                    <span className="shrink-0 text-base font-bold text-ink">
                      Rs {item.price.toLocaleString()}
                    </span>
                  </div>

                  {/* Tags & Allergens */}
                  <div className="mt-2.5 flex flex-wrap gap-1">
                    {item.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-md bg-success-soft px-1.5 py-0.5 text-[10px] font-medium capitalize text-emerald-brand"
                      >
                        {tag}
                      </span>
                    ))}
                    {item.allergens.map((allergen) => (
                      <span
                        key={allergen}
                        className="rounded-md bg-warn-soft px-1.5 py-0.5 text-[10px] font-medium text-warn-text"
                      >
                        Contains {allergen.replaceAll("_", " ")}
                      </span>
                    ))}
                  </div>

                  {isDeal && item.slots && (
                    <p className="mt-2 text-xs text-ink-muted">
                      Choose:{" "}
                      {item.slots.map((s) => s.label).join(" + ")}
                    </p>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between gap-2 pt-2">
                  {soldOut ? (
                    <button
                      type="button"
                      disabled
                      className="w-full cursor-not-allowed rounded-md bg-zinc-300 px-3 py-2 text-xs font-semibold text-ink-muted"
                    >
                      Currently Unavailable
                    </button>
                  ) : isDeal ? (
                    <button
                      type="button"
                      disabled={chatLoading}
                      onClick={() => setActiveDeal(item)}
                      className="w-full rounded-md bg-terracotta px-3 py-2 text-xs font-semibold text-white hover:bg-terracotta-dark disabled:opacity-50"
                    >
                      Customize Deal
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={chatLoading}
                      onClick={() => handleQuickAdd(item)}
                      className="w-full rounded-md border border-terracotta bg-surface px-3 py-2 text-xs font-semibold text-terracotta hover:bg-brand-soft disabled:opacity-50"
                    >
                      + Add{activePerson ? ` (${activePerson})` : ""}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <DealCustomizeSheet
        deal={activeDeal}
        menu={menu}
        onClose={() => setActiveDeal(null)}
      />
    </section>
  );
}