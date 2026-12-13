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
          <p className="text-[11px] font-bold tracking-widest uppercase text-terracotta">
            Group &amp; Single Ordering
          </p>
          <h1 className="mt-1 font-sans text-3xl font-bold text-ink">
            Your cart
          </h1>
          <p className="mt-1 text-xs text-ink-muted">
            Group items by person, adjust quantities, and proceed to checkout.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => addPerson()}
            className="rounded-md border border-border-warm bg-surface px-4 py-2 text-xs font-semibold text-ink transition-colors hover:border-terracotta"
          >
            + Add Person
          </button>
          <Link
            href="/menu"
            className="rounded-md bg-ink px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-ink-hover"
          >
            + Add Dishes
          </Link>
        </div>
      </div>

      {cart.items.length === 0 ? (
        <div className="space-y-4 rounded-md border border-border-warm bg-surface p-12 text-center shadow-2xs">
          <p className="font-sans text-xl font-bold text-ink">
            Your cart is empty
          </p>
          <p className="text-xs text-ink-muted">
            Browse our menu or order in Urdu &amp; English through chat.
          </p>
          <div className="flex justify-center gap-3 pt-2">
            <Link
              href="/menu"
              className="rounded-md bg-terracotta px-6 py-2.5 text-xs font-bold text-white transition-colors hover:bg-terracotta-dark"
            >
              Browse Menu
            </Link>
            <Link
              href="/chat"
              className="rounded-md border border-border-warm bg-surface px-6 py-2.5 text-xs font-bold text-ink transition-colors hover:bg-canvas"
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
                  className="space-y-3 rounded-md border border-border-warm bg-surface p-5 shadow-2xs"
                >
                  <div className="flex items-center justify-between border-b border-border-subtle pb-3">
                    <h2 className="font-sans text-base font-bold text-terracotta">
                      {person}
                    </h2>
                    <span className="rounded-md bg-surface-soft px-3 py-0.5 text-xs font-semibold text-ink-muted">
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
                        className="flex flex-col justify-between gap-3 rounded-md border border-border-subtle bg-canvas p-4 sm:flex-row sm:items-center"
                      >
                        <div>
                          <p className="text-sm font-bold text-ink">
                            {item.name}
                          </p>
                          {(modifierEntries.length > 0 ||
                            selectionEntries.length > 0) && (
                            <div className="mt-1.5 flex flex-wrap gap-1.5 text-[11px]">
                              {modifierEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded-md bg-brand-soft px-2.5 py-0.5 font-semibold text-terracotta-dark"
                                >
                                  {k}: {v}
                                </span>
                              ))}
                              {selectionEntries.map(([k, v]) => (
                                <span
                                  key={k}
                                  className="rounded-md bg-surface px-2.5 py-0.5 font-medium text-ink-muted"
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
                              className="h-8 w-8 rounded-md border border-border-warm bg-surface text-xs font-bold text-ink transition-colors hover:bg-surface-soft disabled:opacity-50"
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
                              className="h-8 w-8 rounded-md border border-border-warm bg-surface text-xs font-bold text-ink transition-colors hover:bg-surface-soft disabled:opacity-50"
                            >
                              +
                            </button>
                          </div>

                          <span className="min-w-18 text-right text-xs font-extrabold tabular-nums text-ink">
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
                            className="text-xs font-semibold text-danger hover:underline disabled:opacity-50"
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
          <aside className="h-fit space-y-4 rounded-md border border-border-warm bg-surface p-6 shadow-sm lg:col-span-4">
            <h2 className="font-sans text-xl font-bold text-ink">
              Order summary
            </h2>

            <div className="space-y-2 text-sm text-ink-muted">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span className="tabular-nums text-ink">
                  Rs {cart.subtotal.toLocaleString()}
                </span>
              </div>
              <div className="flex justify-between">
                <span>Tax</span>
                <span className="tabular-nums text-ink">
                  Rs {cart.tax.toLocaleString()}
                </span>
              </div>
              {etaMinutes && (
                <div className="flex justify-between text-xs font-semibold text-emerald-brand">
                  <span>Estimated Prep Time</span>
                  <span>~{etaMinutes} mins</span>
                </div>
              )}
              <div className="flex items-baseline justify-between border-t border-border-warm pt-3 text-base font-bold text-ink">
                <span>Total</span>
                <span className="text-xl font-extrabold tabular-nums text-terracotta">
                  Rs {cart.total.toLocaleString()}
                </span>
              </div>
            </div>

            <Link
              href="/checkout"
              className="block w-full rounded-md bg-terracotta py-3 text-center text-xs font-bold text-white shadow-xs transition-colors hover:bg-terracotta-dark"
            >
              Proceed to Checkout &rarr;
            </Link>
          </aside>
        </div>
      )}
    </div>
  );
}