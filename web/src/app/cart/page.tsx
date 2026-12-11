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
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-zinc-900">Your Cart</h1>
          <p className="text-xs text-zinc-500">
            Group items by person, adjust quantities, and proceed to checkout.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => addPerson()}
            className="rounded-xl border border-zinc-300 bg-white px-3.5 py-2 text-xs font-semibold text-zinc-800 hover:bg-zinc-50"
          >
            + Add Person
          </button>
          <Link
            href="/menu"
            className="rounded-xl bg-zinc-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-zinc-800"
          >
            + Add Dishes
          </Link>
        </div>
      </div>

      {cart.items.length === 0 ? (
        <div className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-10 text-center">
          <p className="text-base font-bold text-zinc-900">Your cart is empty</p>
          <p className="text-xs text-zinc-500">
            Browse our menu or order in Urdu &amp; English through chat.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link
              href="/menu"
              className="rounded-xl bg-amber-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-amber-700"
            >
              Browse Menu
            </Link>
            <Link
              href="/chat"
              className="rounded-xl border border-zinc-300 px-5 py-2.5 text-xs font-bold text-zinc-800 hover:bg-zinc-50"
            >
              Order via Chat
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Grouped Cart Items */}
          <div className="space-y-4 lg:col-span-2">
            {personNames.map((person) => {
              const items = groupedItems[person] || [];
              if (items.length === 0) return null;

              return (
                <section
                  key={person}
                  className="space-y-3 rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs"
                >
                  <div className="flex items-center justify-between border-b border-zinc-100 pb-2">
                    <h2 className="text-sm font-extrabold text-amber-900">
                      {person}
                    </h2>
                    <span className="text-xs text-zinc-500">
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
                        className="flex flex-col justify-between gap-3 rounded-xl border border-zinc-100 bg-zinc-50 p-3.5 sm:flex-row sm:items-center"
                      >
                        <div>
                          <p className="text-sm font-bold text-zinc-900">
                            {item.name}
                          </p>
                          {(modifierEntries.length > 0 ||
                            selectionEntries.length > 0) && (
                            <div className="mt-1 flex flex-wrap gap-1.5 text-[11px] text-zinc-600">
                              {modifierEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded bg-amber-100 px-2 py-0.5 font-semibold text-amber-900"
                                >
                                  {k}: {v}
                                </span>
                              ))}
                              {selectionEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded bg-zinc-200 px-2 py-0.5 font-medium text-zinc-800"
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
                              className="h-7 w-7 rounded-lg border border-zinc-300 bg-white text-xs font-bold hover:bg-zinc-100 disabled:opacity-50"
                            >
                              -
                            </button>
                            <span className="w-5 text-center text-xs font-bold">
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
                              className="h-7 w-7 rounded-lg border border-zinc-300 bg-white text-xs font-bold hover:bg-zinc-100 disabled:opacity-50"
                            >
                              +
                            </button>
                          </div>

                          <span className="min-w-18 text-right text-xs font-extrabold text-zinc-900">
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
                                `remove ${item.name} for ${person} from cart`,
                                "text"
                              )
                            }
                            className="text-xs font-semibold text-red-600 hover:underline disabled:opacity-50"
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
          <aside className="h-fit space-y-4 rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-bold text-zinc-900">Order Summary</h2>

            <div className="space-y-2 text-xs text-zinc-700">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>Rs {cart.subtotal.toLocaleString()}</span>
              </div>
              <div className="flex justify-between">
                <span>Tax</span>
                <span>Rs {cart.tax.toLocaleString()}</span>
              </div>
              {etaMinutes && (
                <div className="flex justify-between text-emerald-700">
                  <span>Estimated Prep Time</span>
                  <span className="font-bold">~{etaMinutes} mins</span>
                </div>
              )}
              <div className="flex justify-between border-t border-zinc-200 pt-2 text-sm font-extrabold text-zinc-900">
                <span>Total</span>
                <span>Rs {cart.total.toLocaleString()}</span>
              </div>
            </div>

            <Link
              href="/checkout"
              className="block w-full rounded-xl bg-amber-600 py-3 text-center text-sm font-extrabold text-white hover:bg-amber-700"
            >
              Proceed to Checkout &rarr;
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}