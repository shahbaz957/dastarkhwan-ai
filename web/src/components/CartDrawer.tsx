"use client";

import { useMemo } from "react";
import { useRouter } from "next/navigation";
import type { CartItem } from "@/types/customer";
import { useCustomer } from "@/context/CustomerContext";

export function CartDrawer() {
  const router = useRouter();
  const {
    cartOpen,
    setCartOpen,
    cart,
    menu,
    needsConfirmation,
    etaMinutes,
    scheduledFor,
    pickupCode,
    scheduledPickerValue,
    setScheduledPickerValue,
    clearScheduledPicker,
    sendChatMessage,
    confirmCurrentOrder,
    confirmLoading,
    confirmError,
    chatLoading,
  } = useCustomer();

  // Group cart lines by person_label (Module 5: Group Ordering)
  const groupedItems = useMemo(() => {
    const groups = new Map<string, CartItem[]>();
    for (const item of cart.items) {
      const key = item.person_label || "Shared / Order";
      const list = groups.get(key) || [];
      list.push(item);
      groups.set(key, list);
    }
    return Array.from(groups.entries());
  }, [cart.items]);

  if (!cartOpen) return null;

  const resolveName = (id: string) =>
    menu.find((m) => m.id === id)?.name || id.replaceAll("_", " ");

  const handleEditItem = async (item: CartItem, action: "plus" | "remove") => {
    const personPrefix = item.person_label ? `For ${item.person_label}, ` : "";
    const msg =
      action === "plus"
        ? `${personPrefix}increase quantity of ${item.name} by 1`
        : `${personPrefix}remove ${item.name} from cart`;
    await sendChatMessage(msg, "text");
  };

  const handleApplyPickupTime = async () => {
    if (!scheduledPickerValue) return;
    const readable = new Date(scheduledPickerValue).toLocaleString();
    await sendChatMessage(`Schedule this order for pickup at ${readable}`, "text");
  };

  const handleConfirm = async () => {
    const res = await confirmCurrentOrder();
    if (res?.order_id) {
      router.push("/orders");
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/50"
      role="dialog"
      aria-modal="true"
      aria-label="Your Cart"
    >
      <div className="flex h-full w-full max-w-md flex-col bg-surface shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-border-warm px-5 py-4">
          <div>
            <h2 className="text-lg font-bold text-ink">Your Cart</h2>
            <p className="text-xs text-ink-muted">
              All prices &amp; totals verified by server
            </p>
          </div>
          <button
            type="button"
            onClick={() => setCartOpen(false)}
            className="rounded-md p-1.5 text-ink-muted hover:bg-surface-soft hover:text-ink"
            aria-label="Close cart"
          >
            ✕
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {cart.items.length === 0 ? (
            <div className="py-12 text-center">
              <p className="text-sm font-medium text-ink-muted">
                Your cart is empty.
              </p>
              <p className="mt-1 text-xs text-zinc-400">
                Add items from the menu or order via chat/voice.
              </p>
            </div>
          ) : (
            groupedItems.map(([groupLabel, items]) => (
              <div key={groupLabel} className="space-y-2.5">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-warn-soft px-2.5 py-0.5 text-xs font-bold text-warn-text">
                    {groupLabel}
                  </span>
                  <div className="h-px flex-1 bg-zinc-200" />
                </div>

                {items.map((item, idx) => (
                  <div
                    key={`${item.item_id}-${idx}`}
                    className="rounded-md border border-border-warm p-3.5"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-bold text-ink">
                          {item.qty} × {item.name}
                        </p>
                        <p className="text-xs text-ink-muted">
                          Rs {item.unit_price.toLocaleString()} each
                        </p>
                      </div>
                      <span className="text-sm font-bold text-ink">
                        Rs {item.line_total.toLocaleString()}
                      </span>
                    </div>

                    {/* Modifiers (spice, raita, etc.) */}
                    {Object.keys(item.modifiers || {}).length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {Object.entries(item.modifiers).map(([k, v]) => (
                          <span
                            key={k}
                            className="rounded bg-surface-soft px-2 py-0.5 text-[11px] capitalize text-ink-muted"
                          >
                            {k.replaceAll("_", " ")}: {v.replaceAll("_", " ")}
                          </span>
                        ))}
                      </div>
                    )}

                    {/* Deal Selections */}
                    {Object.keys(item.selections || {}).length > 0 && (
                      <ul className="mt-2 space-y-0.5 border-l-2 border-warn-border pl-2.5 text-xs text-ink-muted">
                        {Object.entries(item.selections).map(([slot, val]) => (
                          <li key={slot}>
                            <span className="font-medium capitalize">
                              {slot}:
                            </span>{" "}
                            {resolveName(val)}
                          </li>
                        ))}
                      </ul>
                    )}

                    {/* Per-person edit actions routed through POST /chat */}
                    <div className="mt-2.5 flex items-center gap-2">
                      <button
                        type="button"
                        disabled={chatLoading}
                        onClick={() => handleEditItem(item, "plus")}
                        className="rounded-md border border-border-warm px-2 py-1 text-[11px] font-medium text-ink-muted hover:bg-canvas disabled:opacity-50"
                      >
                        +1 More
                      </button>
                      <button
                        type="button"
                        disabled={chatLoading}
                        onClick={() => handleEditItem(item, "remove")}
                        className="rounded-md border border-danger-border px-2 py-1 text-[11px] font-medium text-danger hover:bg-danger-soft disabled:opacity-50"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            ))
          )}

          {/* Advance Pickup / Order for Later (Module 6) */}
          {cart.items.length > 0 && (
            <div className="rounded-md border border-border-warm bg-canvas p-3.5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-ink">
                  Order for Later / Advance Pickup
                </span>
                {(scheduledFor || scheduledPickerValue) && (
                  <button
                    type="button"
                    onClick={clearScheduledPicker}
                    className="text-[11px] font-medium text-danger hover:underline"
                  >
                    Switch to Now
                  </button>
                )}
              </div>

              {scheduledFor ? (
                <div className="rounded-md bg-warn-soft/80 px-3 py-2 text-xs text-warn-text">
                  <p className="font-semibold">
                    Pickup scheduled: {new Date(scheduledFor).toLocaleString()}
                  </p>
                  {pickupCode && (
                    <p className="mt-0.5">
                      Pickup Code:{" "}
                      <span className="font-mono font-bold">{pickupCode}</span>
                    </p>
                  )}
                </div>
              ) : (
                <div className="flex gap-2">
                  <input
                    type="datetime-local"
                    value={scheduledPickerValue}
                    onChange={(e) => setScheduledPickerValue(e.target.value)}
                    className="flex-1 rounded-md border border-border-warm bg-surface px-2.5 py-1.5 text-xs text-ink"
                  />
                  <button
                    type="button"
                    disabled={!scheduledPickerValue || chatLoading}
                    onClick={handleApplyPickupTime}
                    className="rounded-md bg-ink px-3 py-1.5 text-xs font-semibold text-white hover:bg-zinc-800 disabled:opacity-40"
                  >
                    Set
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Workload ETA Notice (Module 8) */}
          {etaMinutes !== null && cart.items.length > 0 && (
            <div
              className={`rounded-md border px-3.5 py-2.5 text-xs ${
                etaMinutes >= 35
                  ? "border-warn-border bg-warn-soft text-warn-text"
                  : "border-emerald-brand/30 bg-success-soft text-emerald-brand"
              }`}
            >
              <span className="font-semibold">
                Estimated Prep Time: ~{etaMinutes} minutes
              </span>
              {etaMinutes >= 35 && (
                <p className="mt-0.5">
                  Kitchen is currently busy — thank you for your patience.
                </p>
              )}
            </div>
          )}
        </div>

        {/* Footer Totals (strictly from API) */}
        <div className="border-t border-border-warm bg-canvas p-5 space-y-3">
          <div className="space-y-1 text-sm">
            <div className="flex justify-between text-ink-muted">
              <span>Subtotal</span>
              <span>Rs {cart.subtotal.toLocaleString()}</span>
            </div>
            <div className="flex justify-between text-ink-muted">
              <span>Tax</span>
              <span>Rs {cart.tax.toLocaleString()}</span>
            </div>
            <div className="flex justify-between border-t border-border-warm pt-2 text-base font-bold text-ink">
              <span>Total</span>
              <span>Rs {cart.total.toLocaleString()}</span>
            </div>
          </div>

          {confirmError && (
            <p className="rounded-md bg-danger-soft px-3 py-2 text-xs font-medium text-danger">
              {confirmError}
            </p>
          )}

          {needsConfirmation ? (
            <button
              type="button"
              disabled={confirmLoading || cart.items.length === 0}
              onClick={handleConfirm}
              className="w-full rounded-md bg-terracotta py-3 text-sm font-bold text-white shadow-sm hover:bg-terracotta-dark disabled:opacity-50"
            >
              {confirmLoading
                ? "Placing Order..."
                : `Confirm Order • Rs ${cart.total.toLocaleString()}`}
            </button>
          ) : (
            <p className="text-center text-xs text-ink-muted">
              {cart.items.length > 0
                ? "Complete any pending questions in chat to confirm your order."
                : "Add items to begin your order."}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}