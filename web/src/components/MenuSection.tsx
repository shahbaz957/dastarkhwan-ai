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
      <section className="rounded-2xl border border-zinc-200 bg-white p-5">
        <div className="mb-4 h-6 w-40 animate-pulse rounded bg-zinc-200" />
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {Array.from({ length: 6 }).map((_, idx) => (
            <div
              key={idx}
              className="h-32 animate-pulse rounded-xl border border-zinc-100 bg-zinc-100"
            />
          ))}
        </div>
      </section>
    );
  }

  if (menuError) {
    return (
      <section className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
        <p className="text-sm font-semibold text-red-800">
          Unable to load menu: {menuError}
        </p>
        <button
          type="button"
          onClick={refreshMenu}
          className="mt-3 rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-700"
        >
          Retry
        </button>
      </section>
    );
  }

  return (
    <section className="space-y-4">
      {/* Group Ordering Person Selector Bar (Module 5) */}
      <div className="rounded-2xl border border-zinc-200 bg-white p-3.5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-semibold text-zinc-600">
              Ordering for:
            </span>
            <button
              type="button"
              onClick={() => setActivePerson(null)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
                activePerson === null
                  ? "bg-zinc-900 text-white"
                  : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
              }`}
            >
              Shared
            </button>
            {people.map((person) => (
              <button
                key={person}
                type="button"
                onClick={() => setActivePerson(person)}
                className={`rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
                  activePerson === person
                    ? "bg-amber-600 text-white"
                    : "bg-amber-50 text-amber-900 hover:bg-amber-100"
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
              className="w-28 rounded-lg border border-zinc-200 px-2 py-1 text-xs text-zinc-900 focus:border-amber-500 focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-100"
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
              className={`rounded-full px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                category === cat
                  ? "bg-amber-600 text-white"
                  : "border border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-50"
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
          className="w-full rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-sm text-zinc-900 focus:border-amber-500 focus:outline-none sm:w-64"
        />
      </div>

      {/* Menu Grid */}
      {filteredItems.length === 0 ? (
        <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-500">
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
                className={`flex flex-col justify-between rounded-2xl border p-4 transition-all ${
                  soldOut
                    ? "border-zinc-200 bg-zinc-100/80 opacity-60 grayscale"
                    : isDeal
                    ? "border-amber-300 bg-linear-to-br from-amber-50/70 to-white shadow-xs"
                    : "border-zinc-200 bg-white shadow-xs hover:border-amber-300"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <h3 className="text-base font-bold text-zinc-900">
                          {item.name}
                        </h3>
                        {isDeal && (
                          <span className="rounded-full bg-amber-600 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                            Deal
                          </span>
                        )}
                        {soldOut && (
                          <span className="rounded-full bg-zinc-700 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
                            Sold Out
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs capitalize text-zinc-500">
                        {item.category} • ~{item.prep_time_minutes} min prep
                      </p>
                    </div>
                    <span className="shrink-0 text-base font-bold text-zinc-900">
                      Rs {item.price.toLocaleString()}
                    </span>
                  </div>

                  {/* Tags & Allergens */}
                  <div className="mt-2.5 flex flex-wrap gap-1">
                    {item.tags.map((tag) => (
                      <span
                        key={tag}
                        className="rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium capitalize text-emerald-800"
                      >
                        {tag}
                      </span>
                    ))}
                    {item.allergens.map((allergen) => (
                      <span
                        key={allergen}
                        className="rounded-md bg-orange-50 px-1.5 py-0.5 text-[10px] font-medium text-orange-800"
                      >
                        Contains {allergen.replaceAll("_", " ")}
                      </span>
                    ))}
                  </div>

                  {isDeal && item.slots && (
                    <p className="mt-2 text-xs text-zinc-600">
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
                      className="w-full cursor-not-allowed rounded-xl bg-zinc-300 px-3 py-2 text-xs font-semibold text-zinc-600"
                    >
                      Currently Unavailable
                    </button>
                  ) : isDeal ? (
                    <button
                      type="button"
                      disabled={chatLoading}
                      onClick={() => setActiveDeal(item)}
                      className="w-full rounded-xl bg-amber-600 px-3 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      Customize Deal
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={chatLoading}
                      onClick={() => handleQuickAdd(item)}
                      className="w-full rounded-xl border border-amber-600 bg-white px-3 py-2 text-xs font-semibold text-amber-700 hover:bg-amber-50 disabled:opacity-50"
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