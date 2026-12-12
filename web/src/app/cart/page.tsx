"use client";

import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";

export default function CartPage() {
  const {
    cart,
    menu,
    etaMinutes,
    people,
    addPerson,
    sendChatMessage,
    chatLoading,
  } = useCustomer();

  const resolveName = (id: string) =>
    menu.find((m) => m.id === id)?.name || id.replaceAll("_", " ");

  // Group items by person_label so editing one person never affects another
  const groupedItems = cart.items.reduce<Record<string, typeof cart.items>>(
    (acc, item) => {
      const label = item.person_label || "Person 1";
      if (!acc[label]) acc[label] = [];
      acc[label].push(item);
      return acc;
    },
    {}
  );

  const personNames = Array.from(
    new Set([...Object.keys(groupedItems), ...people])
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-[11px] font-bold tracking-widest uppercase text-[#C2410C]">
            Group &amp; Single Ordering
          </p>
          <h1 className="mt-1 font-serif text-3xl font-bold text-[#1C1917]">
            Your cart
          </h1>
          <p className="mt-1 text-xs text-[#6B6258]">
            Group items by person, adjust quantities, and proceed to checkout.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => addPerson()}
            className="rounded-full border border-[#EAE2D6] bg-white px-4 py-2 text-xs font-semibold text-[#1C1917] transition-colors hover:border-[#C2410C]"
          >
            + Add Person
          </button>
          <Link
            href="/menu"
            className="rounded-full bg-[#1C1917] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#332E2A]"
          >
            + Add Dishes
          </Link>
        </div>
      </div>

      {cart.items.length === 0 ? (
        <div className="space-y-4 rounded-3xl border border-[#EAE2D6] bg-white p-12 text-center shadow-2xs">
          <p className="font-serif text-xl font-bold text-[#1C1917]">
            Your cart is empty
          </p>
          <p className="text-xs text-[#6B6258]">
            Browse our menu or order in Urdu &amp; English through chat.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link
              href="/menu"
              className="rounded-full bg-[#C2410C] px-6 py-2.5 text-xs font-bold text-white transition-colors hover:bg-[#9A3412]"
            >
              Browse Menu
            </Link>
            <Link
              href="/chat"
              className="rounded-full border border-[#EAE2D6] bg-white px-6 py-2.5 text-xs font-bold text-[#1C1917] transition-colors hover:bg-[#FAF7F2]"
            >
              Order via Chat
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Grouped Cart Items */}
          <div className="space-y-4 lg:col-span-8">
            {personNames.map((person) => {
              const items = groupedItems[person] || [];
              if (items.length === 0) return null;

              return (
                <section
                  key={person}
                  className="space-y-3 rounded-3xl border border-[#EAE2D6] bg-white p-5 shadow-2xs"
                >
                  <div className="flex items-center justify-between border-b border-[#F2ECE3] pb-3">
                    <h2 className="font-serif text-base font-bold text-[#C2410C]">
                      {person}
                    </h2>
                    <span className="rounded-full bg-[#F6F2EB] px-3 py-0.5 text-xs font-semibold text-[#6B6258]">
                      {items.reduce((s, i) => s + i.qty, 0)} item(s)
                    </span>
                  </div>

                  {items.map((item, idx) => {
                    const modifierEntries = Object.entries(item.modifiers || {});
                    const selectionEntries = Object.entries(
                      item.selections || {}
                    );

                    return (
                      <div
                        key={`${person}_${item.name}_${idx}`}
                        className="flex flex-col justify-between gap-3 rounded-2xl border border-[#F0E9DE] bg-[#FAF7F2] p-4 sm:flex-row sm:items-center"
                      >
                        <div>
                          <p className="text-sm font-bold text-[#1C1917]">
                            {item.name}
                          </p>
                          {(modifierEntries.length > 0 ||
                            selectionEntries.length > 0) && (
                            <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px]">
                              {modifierEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded-full bg-[#FAF2EA] px-2.5 py-0.5 font-semibold text-[#9A3412]"
                                >
                                  {k}: {v}
                                </span>
                              ))}
                              {selectionEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded-full bg-white px-2.5 py-0.5 font-medium text-[#6B6258]"
                                >
                                  {k}: {resolveName(v)}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>

                        <div className="flex items-center justify-between gap-3 sm:justify-end">
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              disabled={chatLoading}
                              onClick={() =>
                                sendChatMessage(
                                  `remove 1 ${item.name} for ${person}`,
                                  "text"
                                )
                              }
                              className="h-8 w-8 rounded-full border border-[#EAE2D6] bg-white text-xs font-bold text-[#1C1917] transition-colors hover:bg-[#F6F2EB] disabled:opacity-50"
                            >
                              -
                            </button>
                            <span className="w-5 text-center text-xs font-bold tabular-nums">
                              {item.qty}
                            </span>
                            <button
                              type="button"
                              disabled={chatLoading}
                              onClick={() =>
                                sendChatMessage(
                                  `add 1 ${item.name} for ${person}`,
                                  "text"
                                )
                              }
                              className="h-8 w-8 rounded-full border border-[#EAE2D6] bg-white text-xs font-bold text-[#1C1917] transition-colors hover:bg-[#F6F2EB] disabled:opacity-50"
                            >
                              +
                            </button>
                          </div>

                          <span className="min-w-18 text-right text-xs font-extrabold tabular-nums text-[#1C1917]">
                            Rs{" "}
                            {(
                              item.line_total ?? item.unit_price * item.qty
                            ).toLocaleString()}
                          </span>

                          <button
                            type="button"
                            disabled={chatLoading}
                            onClick={() =>
                              sendChatMessage(
                                `remove ${item.name} from cart for ${person}`,
                                "text"
                              )
                            }
                            className="text-xs font-semibold text-[#B91C1C] hover:underline disabled:opacity-50"
                          >
                            Remove
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </section>
              );
            })}
          </div>

          {/* Totals & Checkout Box */}
          <aside className="h-fit space-y-4 rounded-3xl border border-[#EAE2D6] bg-white p-6 shadow-sm lg:col-span-4">
            <h2 className="font-serif text-xl font-bold text-[#1C1917]">
              Order summary
            </h2>

            <div className="space-y-2 text-sm text-[#6B6258]">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span className="tabular-nums text-[#1C1917]">
                  Rs {cart.subtotal.toLocaleString()}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Tax</span>
                <span className="tabular-nums text-[#1C1917]">
                  Rs {cart.tax.toLocaleString()}
                </span>
              </div>
              {etaMinutes && (
                <div className="flex justify-between text-xs font-semibold text-[#0F5132]">
                  <span>Estimated Prep Time</span>
                  <span>~{etaMinutes} mins</span>
                </div>
              )}
              <div className="flex items-baseline justify-between border-t border-[#EAE2D6] pt-3 text-base font-bold text-[#1C1917]">
                <span>Total</span>
                <span className="text-xl font-extrabold tabular-nums text-[#C2410C]">
                  Rs {cart.total.toLocaleString()}
                </span>
              </div>
            </div>

            <Link
              href="/checkout"
              className="block w-full rounded-full bg-[#C2410C] py-3 text-center text-xs font-bold text-white shadow-xs transition-colors hover:bg-[#9A3412]"
            >
              Proceed to Checkout &rarr;
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}