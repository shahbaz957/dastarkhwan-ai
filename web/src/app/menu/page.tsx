"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";
import type { DealSlot, MenuItem } from "@/types/customer";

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

const DRINK_IMAGE_PATHS = new Set([
  "/images/pepsi.jpg",
  "/images/coke.jpg",
  "/images/7up.jpg",
  "/images/drink.jpg",
]);

function pickDishImage(name: string, category?: string): string | null {
  const key = `${name} ${category || ""}`.toLowerCase();

  // Specific drinks
  if (key.includes("pepsi")) return "/images/pepsi.jpg";
  if (key.includes("7up") || key.includes("7-up") || key.includes("seven up")) {
    return "/images/7up.jpg";
  }
  if (
    key.includes("coke") ||
    key.includes("coca-cola") ||
    key.includes("coca cola") ||
    key.includes("cola")
  ) {
    return "/images/coke.jpg";
  }

  // Other beverages
  if (
    key.includes("drink") ||
    key.includes("beverage") ||
    key.includes("sprite") ||
    key.includes("fanta") ||
    key.includes("water") ||
    key.includes("lassi") ||
    key.includes("chai") ||
    key.includes("tea") ||
    key.includes("soda") ||
    key.includes("margarita") ||
    key.includes("juice")
  ) {
    return "/images/drink.jpg";
  }

  // Desserts & sides
  if (key.includes("kheer") || key.includes("dessert") || key.includes("sweet")) {
    return "/images/kheer.jpg";
  }
  if (key.includes("raita") || key.includes("yogurt")) {
    return "/images/raita.jpg";
  }
  if (key.includes("salad") || key.includes("kachumber")) {
    return "/images/salad.jpg";
  }

  // Mains & breads
  if (key.includes("daal") || key.includes("dal")) {
  return "/images/daal.jpg";
  }
  if (key.includes("biryani") || key.includes("pulao")) {
    return "/images/biryani.jpg";
  }
  if (
    key.includes("kebab") ||
    key.includes("kabab") ||
    key.includes("bbq") ||
    key.includes("tikka") ||
    key.includes("boti")
  ) {
    return "/images/kebab.jpg";
  }
  if (
    key.includes("naan") ||
    key.includes("roti") ||
    key.includes("paratha") ||
    key.includes("bread")
  ) {
    return "/images/naan.jpg";
  }
  if (
    key.includes("karahi") ||
    key.includes("karhai") ||
    key.includes("handi") ||
    key.includes("deal")
  ) {
    return "/images/karahi.jpg";
  }

  return null;
}

function extractUrduSubtitle(item: MenuItem): string | null {
  const raw = item as unknown as Record<string, unknown>;
  if (typeof raw.urdu_name === "string" && raw.urdu_name.trim()) {
    return raw.urdu_name;
  }
  if (typeof raw.name_ur === "string" && raw.name_ur.trim()) {
    return raw.name_ur;
  }
  const urduAlias = (item.aliases || []).find((a) => /[\u0600-\u06FF]/.test(a));
  return urduAlias || null;
}

interface NormalizedSlotOption {
  label: string;
  priceDiff: number;
}

interface NormalizedSlot {
  key: string;
  label: string;
  options: NormalizedSlotOption[];
}

function extractSlots(item: MenuItem, allMenu: MenuItem[]): NormalizedSlot[] {
  const resolveName = (id: string) =>
    allMenu.find((m) => m.id === id)?.name || id.replaceAll("_", " ");

  if (Array.isArray(item.slots) && item.slots.length > 0) {
    return (item.slots as DealSlot[]).map((s) => ({
      key: s.slot_id || s.label,
      label: s.label || s.slot_id,
      options: (s.choices || []).map((c) => ({
        label: resolveName(c.item_id),
        priceDiff: Number(c.price_delta || 0),
      })),
    }));
  }

  const raw = item as unknown as Record<string, unknown>;
  const legacy = (raw.deal_slots || raw.slots) as
    | Record<string, unknown>
    | undefined;
  if (!legacy || typeof legacy !== "object" || Array.isArray(legacy)) {
    return [];
  }

  return Object.entries(legacy)
    .filter(([, opts]) => Array.isArray(opts))
    .map(([slotName, opts]) => ({
      key: slotName,
      label: slotName,
      options: (opts as unknown[]).map((opt) => {
        if (typeof opt === "string") {
          return { label: opt, priceDiff: 0 };
        }
        const obj = opt as Record<string, unknown>;
        return {
          label: String(obj.name || obj.item_id || ""),
          priceDiff: Number(
            obj.price_delta || obj.price_diff || obj.extra_price || 0
          ),
        };
      }),
    }));
}

function MenuCardPhoto({
  name,
  category,
  soldOut,
}: {
  name: string;
  category?: string;
  soldOut: boolean;
}) {
  const [failed, setFailed] = useState(false);
  const src = pickDishImage(name, category);
  const isDrink = src !== null && DRINK_IMAGE_PATHS.has(src);

  return (
    <div
      className={`relative h-44 w-full overflow-hidden ${
        isDrink
          ? "bg-linear-to-br from-[#EAF5EE] via-[#D8EDE1] to-[#C2E2D0]"
          : "bg-linear-to-br from-[#F4DFC8] via-[#EAC6A4] to-[#D99B66]"
      }`}
    >
      {src && !failed ? (
        <img
          src={src}
          alt={name}
          onError={() => setFailed(true)}
          className={`h-full w-full object-cover transition-transform duration-300 ${
            soldOut ? "grayscale opacity-60" : "group-hover:scale-105"
          }`}
        />
      ) : (
        <div
          className={`flex h-full w-full flex-col items-center justify-center p-4 text-center ${
            soldOut ? "grayscale opacity-60" : ""
          }`}
        >
          <span
            className={`font-serif text-2xl font-bold ${
              isDrink ? "text-[#0F5132]" : "text-[#7C2D12]"
            }`}
          >
            {name}
          </span>
          {category && (
            <span
              className={`mt-1 text-[10px] font-bold tracking-widest uppercase ${
                isDrink ? "text-[#0F5132]/75" : "text-[#9A3412]/80"
              }`}
            >
              {category}
            </span>
          )}
        </div>
      )}

      {soldOut && (
        <span className="absolute top-3 left-3 rounded-full bg-white/95 px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-[#6B6258] shadow-xs">
          Sold Out
        </span>
      )}
    </div>
  );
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
      const tags = (item.tags || []).map((t) => t.toLowerCase());
      const isVeg =
        Boolean(raw.is_veg || raw.vegetarian) ||
        tags.some((t) => t === "veg" || t === "vegetarian");
      const isHalal = raw.is_halal !== false;

      if (selectedCategory !== "All" && item.category !== selectedCategory) {
        return false;
      }
      if (vegOnly && !isVeg) return false;
      if (halalOnly && !isHalal) return false;
      if (!q) return true;

      const haystack = normalizeSearch(
        [
          item.name,
          raw.urdu_name,
          raw.name_ur,
          item.category,
          raw.description,
          ...(item.aliases || []),
        ]
          .filter((v): v is string => typeof v === "string")
          .join(" ")
      );
      return haystack.includes(q);
    });
  }, [menu, search, selectedCategory, vegOnly, halalOnly]);

  const openCustomize = (item: MenuItem) => {
    const slots = extractSlots(item, menu);
    const defaults: Record<string, string> = {};
    slots.forEach((slot) => {
      if (slot.options.length > 0) {
        defaults[slot.key] = slot.options[0].label;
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

  const activeSlots = useMemo(
    () => (customizingItem ? extractSlots(customizingItem, menu) : []),
    [customizingItem, menu]
  );

  const totalCartItems = cart.items.reduce((s, i) => s + (i.qty || 1), 0);

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-20">
      {/* Group Ordering Strip */}
      <div className="flex flex-wrap items-center gap-2 rounded-2xl border border-[#EAE2D6] bg-white px-4 py-2.5 shadow-2xs">
        <span className="rounded-full bg-[#1C1917] px-3 py-1 text-[10px] font-bold tracking-wider uppercase text-white">
          Group Ordering
        </span>
        <span className="text-xs text-[#6B6258]">Ordering for:</span>

        {people.map((p) => {
          const isActive = activePerson === p;
          return (
            <button
              key={p}
              type="button"
              onClick={() => setActivePerson(isActive ? null : p)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
                isActive
                  ? "bg-[#C2410C] text-white"
                  : "bg-[#F6F2EB] text-[#1C1917] hover:bg-[#EAE2D6]"
              }`}
            >
              {p}
            </button>
          );
        })}

        <button
          type="button"
          onClick={() => addPerson()}
          className="rounded-full px-3 py-1 text-xs font-bold text-[#C2410C] transition-colors hover:bg-[#FAF2EA]"
        >
          + Add Person
        </button>
      </div>

      {/* Editorial Heading */}
      <div>
        <p className="text-[11px] font-bold tracking-widest uppercase text-[#C2410C]">
          Fresh from our kitchen
        </p>
        <h1 className="mt-1 font-serif text-3xl font-bold text-[#1C1917] sm:text-4xl">
          The menu
        </h1>
        <p className="mt-1 text-sm text-[#6B6258]">
          Real flavour, generous portions, and a little something for everyone.
        </p>
      </div>

      {/* Search Bar & Toggles */}
      <div className="space-y-3">
        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <svg
              className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-[#8C8277]"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <circle cx="11" cy="11" r="7" />
              <path strokeLinecap="round" d="M20 20l-3.5-3.5" />
            </svg>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder='Search English, "karhai" or اردو...'
              className="w-full rounded-full border border-[#EAE2D6] bg-white py-2.5 pr-4 pl-11 text-sm text-[#1C1917] placeholder:text-[#8C8277] focus:border-[#C2410C] focus:outline-none"
            />
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setVegOnly((v) => !v)}
              className={`rounded-full border px-4 py-2 text-xs font-semibold transition-colors ${
                vegOnly
                  ? "border-[#0F5132] bg-[#EDF7F0] text-[#0F5132]"
                  : "border-[#EAE2D6] bg-white text-[#6B6258] hover:border-[#C2410C]"
              }`}
            >
              Veg Only
            </button>
            <button
              type="button"
              onClick={() => setHalalOnly((h) => !h)}
              className={`rounded-full border px-4 py-2 text-xs font-semibold transition-colors ${
                halalOnly
                  ? "border-[#0F5132] bg-[#EDF7F0] text-[#0F5132]"
                  : "border-[#EAE2D6] bg-white text-[#6B6258] hover:border-[#C2410C]"
              }`}
            >
              Halal
            </button>
          </div>
        </div>

        {/* Category Pills */}
        <div className="flex flex-wrap gap-2">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setSelectedCategory(cat)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-colors ${
                selectedCategory === cat
                  ? "bg-[#C2410C] text-white shadow-2xs"
                  : "border border-[#EAE2D6] bg-white text-[#6B6258] hover:border-[#C2410C] hover:text-[#1C1917]"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Menu Grid */}
      {menuLoading ? (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div
              key={n}
              className="h-80 animate-pulse rounded-3xl border border-[#EAE2D6] bg-white"
            />
          ))}
        </div>
      ) : menuError ? (
        <div className="rounded-3xl border border-red-200 bg-red-50 p-8 text-center">
          <p className="text-sm font-bold text-red-800">
            Unable to load menu: {menuError}
          </p>
          <button
            type="button"
            onClick={refreshMenu}
            className="mt-3 rounded-full bg-red-600 px-5 py-2 text-xs font-bold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      ) : filteredMenu.length === 0 ? (
        <div className="rounded-3xl border border-[#EAE2D6] bg-white p-10 text-center text-sm text-[#6B6258]">
          No dishes matched &ldquo;{search}&rdquo;. Try clearing filters or ask
          our{" "}
          <Link href="/chat" className="font-bold text-[#C2410C] underline">
            Order Chat Assistant
          </Link>
          .
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {filteredMenu.map((item) => {
            const raw = item as unknown as Record<string, unknown>;
            const soldOut = item.available === false;
            const urduName = extractUrduSubtitle(item);
            const prepTime =
              typeof item.prep_time_minutes === "number"
                ? item.prep_time_minutes
                : null;
            const allergens = Array.isArray(item.allergens)
              ? item.allergens
              : [];
            const isDeal =
              item.type === "deal" ||
              Boolean(item.slots?.length) ||
              Boolean(raw.is_deal) ||
              Boolean(raw.deal_slots) ||
              item.name.toLowerCase().includes("deal");

            return (
              <article
                key={item.id}
                className={`group flex flex-col overflow-hidden rounded-3xl border bg-white transition-all ${
                  soldOut
                    ? "border-[#EAE2D6] opacity-75"
                    : "border-[#EAE2D6] shadow-2xs hover:border-[#D6C6B2] hover:shadow-sm"
                }`}
              >
                <MenuCardPhoto
                  name={item.name}
                  category={item.category}
                  soldOut={soldOut}
                />

                <div className="flex flex-1 flex-col justify-between p-5">
                  <div>
                    <div className="flex items-center justify-between text-[11px] font-semibold text-[#8C8277]">
                      <span className="tracking-wider uppercase">
                        {item.category}
                      </span>
                      {prepTime !== null && <span>{prepTime} min</span>}
                    </div>

                    <h2 className="mt-1 font-serif text-lg font-bold text-[#1C1917]">
                      {item.name}
                    </h2>

                    {urduName && (
                      <p className="mt-0.5 text-sm text-[#6B6258]">
                        {urduName}
                      </p>
                    )}

                    <div className="mt-3 flex flex-wrap items-center gap-1.5">
                      {raw.is_halal !== false && (
                        <span className="rounded-full bg-[#EDF7F0] px-2.5 py-0.5 text-[10px] font-semibold text-[#0F5132]">
                          100% Halal
                        </span>
                      )}
                      {allergens.length > 0 && (
                        <span className="rounded-full bg-[#FAF2EA] px-2.5 py-0.5 text-[10px] font-semibold text-[#9A3412]">
                          Allergy: {allergens.join(", ")}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="mt-5 flex items-center justify-between gap-2 border-t border-[#F2ECE3] pt-3.5">
                    <span className="text-base font-extrabold tabular-nums text-[#1C1917]">
                      Rs {item.price.toLocaleString()}
                    </span>

                    <div className="flex items-center gap-1.5">
                      {!soldOut && !isDeal && (
                        <button
                          type="button"
                          onClick={() => openCustomize(item)}
                          className="rounded-full border border-[#EAE2D6] px-3 py-1.5 text-[11px] font-semibold text-[#6B6258] transition-colors hover:border-[#C2410C] hover:text-[#1C1917]"
                        >
                          Options
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={soldOut || chatLoading}
                        onClick={() =>
                          isDeal ? openCustomize(item) : handleQuickAdd(item)
                        }
                        className={`rounded-full px-4 py-1.5 text-xs font-bold transition-colors ${
                          soldOut
                            ? "cursor-not-allowed bg-[#F6F2EB] text-[#8C8277]"
                            : "bg-[#C2410C] text-white hover:bg-[#9A3412] disabled:opacity-50"
                        }`}
                      >
                        {soldOut
                          ? "Sold Out"
                          : isDeal
                          ? "Customize Deal"
                          : "Add to Cart"}
                      </button>
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Floating Dark Cart Bar */}
      {cart.items.length > 0 && (
        <div className="fixed right-4 bottom-5 left-4 z-20 mx-auto flex max-w-md items-center justify-between gap-4 rounded-full bg-[#1C1917] px-5 py-3 text-white shadow-xl">
          <div className="flex items-center gap-3">
            <span className="text-xs text-[#D6CFC7]">
              {totalCartItems} {totalCartItems === 1 ? "item" : "items"}
            </span>
            <span className="text-sm font-extrabold tabular-nums">
              Rs {cart.total.toLocaleString()}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <Link
              href="/chat"
              className="rounded-full border border-white/20 px-3 py-1.5 text-xs font-semibold text-white hover:bg-white/10"
            >
              Chat
            </Link>
            <Link
              href="/checkout"
              className="rounded-full bg-[#C2410C] px-4 py-1.5 text-xs font-bold text-white hover:bg-[#9A3412]"
            >
              Checkout &rarr;
            </Link>
          </div>
        </div>
      )}

      {/* Deal / Item Customize Modal */}
      {customizingItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#1C1917]/55 p-4 backdrop-blur-xs">
          <form
            onSubmit={handleCustomSubmit}
            className="max-h-[90vh] w-full max-w-md space-y-5 overflow-y-auto rounded-3xl border border-[#EAE2D6] bg-white p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[10px] font-bold tracking-widest uppercase text-[#C2410C]">
                  Customize
                </p>
                <h3 className="font-serif text-xl font-bold text-[#1C1917]">
                  {customizingItem.name}
                </h3>
                <p className="text-xs text-[#6B6258]">
                  Base price: Rs {customizingItem.price.toLocaleString()}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setCustomizingItem(null)}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-[#F6F2EB] text-sm font-bold text-[#6B6258] hover:bg-[#EAE2D6]"
              >
                &times;
              </button>
            </div>

            {customizingItem.allergens?.length > 0 && (
              <div className="rounded-2xl bg-[#FAF2EA] px-3.5 py-2.5 text-xs font-semibold text-[#9A3412]">
                Allergy notice: Contains {customizingItem.allergens.join(", ")}
              </div>
            )}

            {activeSlots.map((slot) => (
              <div key={slot.key} className="space-y-2">
                <label className="block text-xs font-bold capitalize text-[#1C1917]">
                  {slot.label}
                </label>
                <div className="space-y-1.5">
                  {slot.options.map((opt, idx) => {
                    const checked = slotChoices[slot.key] === opt.label;
                    return (
                      <label
                        key={`${slot.key}_${idx}`}
                        className={`flex cursor-pointer items-center justify-between rounded-2xl border px-3.5 py-2.5 text-xs transition-colors ${
                          checked
                            ? "border-[#C2410C] bg-[#FAF2EA]/60"
                            : "border-[#EAE2D6] hover:bg-[#FAF7F2]"
                        }`}
                      >
                        <span className="flex items-center gap-2.5 font-medium text-[#1C1917]">
                          <input
                            type="radio"
                            name={slot.key}
                            checked={checked}
                            onChange={() =>
                              setSlotChoices((prev) => ({
                                ...prev,
                                [slot.key]: opt.label,
                              }))
                            }
                            className="accent-[#C2410C]"
                          />
                          {opt.label}
                        </span>
                        {opt.priceDiff > 0 && (
                          <span className="rounded-full bg-[#FAF2EA] px-2 py-0.5 text-[11px] font-bold text-[#C2410C]">
                            +Rs {opt.priceDiff}
                          </span>
                        )}
                      </label>
                    );
                  })}
                </div>
              </div>
            ))}

            <div className="space-y-2">
              <label className="block text-xs font-bold text-[#1C1917]">
                Spice Level
              </label>
              <div className="grid grid-cols-3 gap-2">
                {[
                  { id: "mild", label: "Mild (Kam Mirch)" },
                  { id: "medium", label: "Medium" },
                  { id: "spicy", label: "Spicy" },
                ].map((lvl) => (
                  <button
                    key={lvl.id}
                    type="button"
                    onClick={() => setSpice(lvl.id)}
                    className={`rounded-2xl border py-2 text-xs font-semibold transition-colors ${
                      spice === lvl.id
                        ? "border-[#C2410C] bg-[#FAF2EA] text-[#9A3412]"
                        : "border-[#EAE2D6] text-[#6B6258] hover:bg-[#FAF7F2]"
                    }`}
                  >
                    {lvl.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center justify-between rounded-2xl bg-[#FAF7F2] px-4 py-3">
              <span className="text-xs font-bold text-[#1C1917]">Quantity</span>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setQty((q) => Math.max(1, q - 1))}
                  className="h-8 w-8 rounded-full border border-[#EAE2D6] bg-white font-bold text-[#1C1917] hover:bg-[#F6F2EB]"
                >
                  -
                </button>
                <span className="w-5 text-center text-sm font-bold tabular-nums">
                  {qty}
                </span>
                <button
                  type="button"
                  onClick={() => setQty((q) => q + 1)}
                  className="h-8 w-8 rounded-full border border-[#EAE2D6] bg-white font-bold text-[#1C1917] hover:bg-[#F6F2EB]"
                >
                  +
                </button>
              </div>
            </div>

            <button
              type="submit"
              className="w-full rounded-full bg-[#C2410C] py-3 text-sm font-bold text-white shadow-xs transition-colors hover:bg-[#9A3412]"
            >
              Add to Order
            </button>
          </form>
        </div>
      )}
    </div>
  );
}