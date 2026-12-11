"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";
import type { MenuItem } from "@/types/customer";

function normalizeSearch(str: string): string {
  return str
    .toLowerCase()
    .replace(/karhai/g, "karahi")
    .replace(/biriyani/g, "biryani")
    .replace(/kabab/g, "kebab")
    .replace(/daal/g, "dal")
    .replace(/naan/g, "nan")
    .trim();
}

export default function MenuPage() {
  const {
    menu,
    menuLoading,
    menuError,
    refreshMenu,
    sendChatMessage,
    chatLoading,
    cart,
    people,
    activePerson,
    setActivePerson,
    addPerson,
  } = useCustomer();

  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");
  const [vegOnly, setVegOnly] = useState(false);
  const [halalOnly, setHalalOnly] = useState(false);

  // Deal / item customization modal state
  const [customizingItem, setCustomizingItem] = useState<MenuItem | null>(null);
  const [qty, setQty] = useState(1);
  const [spice, setSpice] = useState("medium");
  const [slotChoices, setSlotChoices] = useState<Record<string, string>>({});

  const categories = useMemo(() => {
    const set = new Set<string>(["All"]);
    menu.forEach((m) => {
      if (m.category) set.add(m.category);
    });
    return Array.from(set);
  }, [menu]);

  const filteredMenu = useMemo(() => {
    const q = normalizeSearch(search);
    return menu.filter((item) => {
      const raw = item as unknown as Record<string, unknown>;
      if (selectedCategory !== "All" && item.category !== selectedCategory) {
        return false;
      }
      if (vegOnly && !raw.is_veg && !raw.vegetarian) {
        return false;
      }
      if (halalOnly && raw.is_halal === false) {
        return false;
      }
      if (!q) return true;

      const haystack = normalizeSearch(
        [
          item.name,
          raw.urdu_name,
          raw.name_ur,
          item.category,
          raw.description,
        ]
          .filter((v): v is string => typeof v === "string")
          .join(" ")
      );
      return haystack.includes(q);
    });
  }, [menu, search, selectedCategory, vegOnly, halalOnly]);

  const openCustomize = (item: MenuItem) => {
    const raw = item as unknown as Record<string, unknown>;
    const slots = (raw.deal_slots || raw.slots || {}) as Record<
      string,
      unknown
    >;
    const defaults: Record<string, string> = {};
    Object.entries(slots).forEach(([slotName, opts]) => {
      if (Array.isArray(opts) && opts.length > 0) {
        const first = opts[0];
        defaults[slotName] =
          typeof first === "string"
            ? first
            : String((first as Record<string, unknown>).name || "");
      }
    });
    setSlotChoices(defaults);
    setQty(1);
    setSpice("medium");
    setCustomizingItem(item);
  };

  const handleQuickAdd = async (item: MenuItem) => {
    const personSuffix = activePerson ? ` for ${activePerson}` : "";
    await sendChatMessage(`Add 1 ${item.name}${personSuffix}`, "text");
  };

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!customizingItem) return;

    const slotParts = Object.entries(slotChoices)
      .filter(([, val]) => Boolean(val))
      .map(([k, v]) => `${k}: ${v}`);
    const details = [...slotParts, `spice level: ${spice}`].join(", ");
    const personSuffix = activePerson ? ` for ${activePerson}` : "";

    const prompt =
      qty > 1
        ? `Add ${qty} ${customizingItem.name} (${details})${personSuffix}`
        : `Add ${customizingItem.name} (${details})${personSuffix}`;

    setCustomizingItem(null);
    await sendChatMessage(prompt, "text");
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header & Group Person Selector */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-zinc-200 bg-white p-5 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900">Menu &amp; Deals</h1>
          <p className="text-xs text-zinc-500">
            Search in English, Roman Urdu (&ldquo;karhai&rdquo;), or Urdu script.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-zinc-600">
            Ordering for:
          </span>
          {people.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setActivePerson(activePerson === p ? null : p)}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                activePerson === p
                  ? "bg-amber-600 text-white"
                  : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
              }`}
            >
              {p}
            </button>
          ))}
          <button
            type="button"
            onClick={() => addPerson()}
            className="rounded-full border border-dashed border-zinc-400 px-3 py-1 text-xs font-semibold text-zinc-700 hover:border-amber-600"
          >
            + Add Person
          </button>
        </div>
      </div>

      {/* Search & Filters */}
      <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-4">
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search dishes (e.g. karhai, biryani, seekh kebab, کڑاہی)..."
            className="flex-1 rounded-xl border border-zinc-300 px-3.5 py-2.5 text-sm text-zinc-900"
          />
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setVegOnly((v) => !v)}
              className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
                vegOnly
                  ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                  : "border-zinc-300 text-zinc-700"
              }`}
            >
              Veg Only
            </button>
            <button
              type="button"
              onClick={() => setHalalOnly((h) => !h)}
              className={`rounded-xl border px-3 py-2 text-xs font-semibold ${
                halalOnly
                  ? "border-emerald-600 bg-emerald-50 text-emerald-800"
                  : "border-zinc-300 text-zinc-700"
              }`}
            >
              Halal
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setSelectedCategory(cat)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                selectedCategory === cat
                  ? "bg-zinc-900 text-white"
                  : "bg-zinc-100 text-zinc-700 hover:bg-zinc-200"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Menu Grid */}
      {menuLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div
              key={n}
              className="h-44 animate-pulse rounded-2xl border border-zinc-200 bg-white p-5"
            />
          ))}
        </div>
      ) : menuError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-8 text-center">
          <p className="text-sm font-bold text-red-800">
            Unable to load menu: {menuError}
          </p>
          <button
            type="button"
            onClick={refreshMenu}
            className="mt-3 rounded-xl bg-red-600 px-5 py-2 text-xs font-bold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      ) : filteredMenu.length === 0 ? (
        <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center text-sm text-zinc-600">
          No dishes matched &ldquo;{search}&rdquo;. Try clearing filters or ask
          our{" "}
          <Link href="/chat" className="font-bold text-amber-700 underline">
            Order Chat Assistant
          </Link>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredMenu.map((item) => {
            const raw = item as unknown as Record<string, unknown>;
            const soldOut = item.available === false;
            const urduName =
              typeof raw.urdu_name === "string"
                ? raw.urdu_name
                : typeof raw.name_ur === "string"
                ? raw.name_ur
                : null;
            const prepTime =
              typeof raw.prep_time_minutes === "number"
                ? raw.prep_time_minutes
                : null;
            const allergens = Array.isArray(raw.allergens)
              ? (raw.allergens as string[])
              : [];
            const isDeal =
              Boolean(raw.is_deal) ||
              Boolean(raw.deal_slots) ||
              item.name.toLowerCase().includes("deal");

            return (
              <div
                key={item.id}
                className={`flex flex-col justify-between rounded-2xl border p-5 transition ${
                  soldOut
                    ? "border-zinc-200 bg-zinc-100 opacity-65"
                    : "border-zinc-200 bg-white shadow-xs"
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[11px] font-semibold uppercase tracking-wide text-zinc-400">
                        {item.category}
                      </span>
                      <h2 className="text-base font-bold text-zinc-900">
                        {item.name}
                      </h2>
                      {urduName && (
                        <p className="text-xs font-medium text-zinc-600">
                          {urduName}
                        </p>
                      )}
                    </div>
                    <span className="rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-extrabold text-amber-900">
                      Rs {item.price.toLocaleString()}
                    </span>
                  </div>

                  {typeof raw.description === "string" && (
                    <p className="mt-2 text-xs text-zinc-600">
                      {raw.description}
                    </p>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {prepTime !== null && (
                      <span className="rounded-md bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600">
                        ~{prepTime} mins
                      </span>
                    )}
                    {Boolean(raw.is_veg || raw.vegetarian) && (
                      <span className="rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                        Veg
                      </span>
                    )}
                    {raw.is_halal !== false && (
                      <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
                        Halal
                      </span>
                    )}
                    {soldOut && (
                      <span className="rounded-md bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">
                        Sold Out
                      </span>
                    )}
                  </div>

                  {allergens.length > 0 && (
                    <p className="mt-2 rounded-lg bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-900">
                      Allergy warning: {allergens.join(", ")}
                    </p>
                  )}
                </div>

                <div className="mt-4 flex gap-2">
                  <button
                    type="button"
                    disabled={soldOut || chatLoading}
                    onClick={() =>
                      isDeal ? openCustomize(item) : handleQuickAdd(item)
                    }
                    className="flex-1 rounded-xl bg-amber-600 py-2 text-xs font-bold text-white hover:bg-amber-700 disabled:cursor-not-allowed disabled:bg-zinc-300 disabled:text-zinc-600"
                  >
                    {soldOut
                      ? "Sold Out"
                      : isDeal
                      ? "Customize Deal"
                      : "Add to Cart"}
                  </button>
                  {!soldOut && !isDeal && (
                    <button
                      type="button"
                      onClick={() => openCustomize(item)}
                      className="rounded-xl border border-zinc-300 px-3 py-2 text-xs font-semibold text-zinc-700 hover:bg-zinc-50"
                    >
                      Options
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Bottom Sticky Cart Bar */}
      {cart.items.length > 0 && (
        <div className="sticky bottom-4 z-20 flex items-center justify-between rounded-2xl bg-zinc-900 px-5 py-3.5 text-white shadow-lg">
          <div>
            <p className="text-xs text-zinc-300">
              {cart.items.reduce((s, i) => s + (i.qty || 1), 0)} item(s) in cart
            </p>
            <p className="text-sm font-extrabold">
              Total: Rs {cart.total.toLocaleString()}
            </p>
          </div>
          <div className="flex gap-2">
            <Link
              href="/chat"
              className="rounded-xl border border-zinc-600 px-3.5 py-2 text-xs font-semibold hover:bg-zinc-800"
            >
              Chat
            </Link>
            <Link
              href="/checkout"
              className="rounded-xl bg-amber-500 px-4 py-2 text-xs font-extrabold text-zinc-950 hover:bg-amber-400"
            >
              Checkout &rarr;
            </Link>
          </div>
        </div>
      )}

      {/* Customize Modal */}
      {customizingItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <form
            onSubmit={handleCustomSubmit}
            className="w-full max-w-md space-y-4 rounded-2xl bg-white p-6 shadow-xl"
          >
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-lg font-bold text-zinc-900">
                  {customizingItem.name}
                </h3>
                <p className="text-xs text-zinc-500">
                  Base price: Rs {customizingItem.price.toLocaleString()}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCustomizingItem(null)}
                className="rounded-lg px-2 py-1 text-sm font-bold text-zinc-500 hover:bg-zinc-100"
              >
                &times;
              </button>
            </div>

            {(() => {
              const raw = customizingItem as unknown as Record<string, unknown>;
              const slots = (raw.deal_slots || raw.slots || {}) as Record<
                string,
                unknown
              >;
              return Object.entries(slots).map(([slotName, opts]) => {
                if (!Array.isArray(opts)) return null;
                return (
                  <div key={slotName} className="space-y-1.5">
                    <label className="block text-xs font-bold capitalize text-zinc-800">
                      {slotName}
                    </label>
                    <div className="space-y-1.5">
                      {opts.map((opt, idx) => {
                        const optObj =
                          typeof opt === "string"
                            ? { name: opt, extra: 0 }
                            : (opt as Record<string, unknown>);
                        const label = String(optObj.name || "");
                        const extra = Number(
                          optObj.price_diff || optObj.extra_price || 0
                        );
                        return (
                          <label
                            key={`${slotName}_${idx}`}
                            className="flex cursor-pointer items-center justify-between rounded-xl border border-zinc-200 px-3 py-2 text-xs hover:bg-zinc-50"
                          >
                            <span className="flex items-center gap-2 font-medium text-zinc-900">
                              <input
                                type="radio"
                                name={slotName}
                                checked={slotChoices[slotName] === label}
                                onChange={() =>
                                  setSlotChoices((prev) => ({
                                    ...prev,
                                    [slotName]: label,
                                  }))
                                }
                              />
                              {label}
                            </span>
                            {extra > 0 && (
                              <span className="font-semibold text-amber-700">
                                +Rs {extra}
                              </span>
                            )}
                          </label>
                        );
                      })}
                    </div>
                  </div>
                );
              });
            })()}

            <div className="space-y-1.5">
              <label className="block text-xs font-bold text-zinc-800">
                Spice Level
              </label>
              <div className="grid grid-cols-3 gap-2">
                {["mild", "medium", "spicy"].map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setSpice(lvl)}
                    className={`rounded-xl border py-2 text-xs font-semibold capitalize ${
                      spice === lvl
                        ? "border-amber-600 bg-amber-50 text-amber-900"
                        : "border-zinc-200 text-zinc-700"
                    }`}
                  >
                    {lvl === "mild" ? "Mild (Kam Mirch)" : lvl}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-zinc-800">Quantity</span>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setQty((q) => Math.max(1, q - 1))}
                  className="h-8 w-8 rounded-lg border border-zinc-300 font-bold"
                >
                  -
                </button>
                <span className="text-sm font-bold">{qty}</span>
                <button
                  type="button"
                  onClick={() => setQty((q) => q + 1)}
                  className="h-8 w-8 rounded-lg border border-zinc-300 font-bold"
                >
                  +
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="w-full rounded-xl bg-amber-600 py-3 text-sm font-bold text-white hover:bg-amber-700"
            >
              Add to Order
            </button>
          </form>
        </div>
      )}
    </div>
  );
}