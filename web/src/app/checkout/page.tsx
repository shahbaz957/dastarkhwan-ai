"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";

const PK_PHONE_REGEX = /^(?:\+92|0)3\d{2}-?\d{7}$/;

function CheckoutContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const isPickupQuery = searchParams.get("mode") === "pickup";

  const {
    cart,
    needsConfirmation,
    etaMinutes,
    scheduledFor,
    scheduledPickerValue,
    setScheduledPickerValue,
    clearScheduledPicker,
    confirmCurrentOrder,
    confirmLoading,
    confirmError,
  } = useCustomer();

  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [orderMode, setOrderMode] = useState<"now" | "pickup">(
    isPickupQuery || scheduledFor || scheduledPickerValue ? "pickup" : "now"
  );
  const [validationError, setValidationError] = useState<string | null>(null);

  const effectivePickupTime =
    orderMode === "pickup"
      ? scheduledFor ||
        (scheduledPickerValue
          ? new Date(scheduledPickerValue).toISOString()
          : null)
      : null;

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    if (!customerName.trim()) {
      setValidationError("Please enter your name.");
      return;
    }

    const normalizedPhone = customerPhone.replace(/\s+/g, "");
    if (!PK_PHONE_REGEX.test(normalizedPhone)) {
      setValidationError(
        "Invalid Pakistani phone format. Use 0300-1234567 or +923001234567."
      );
      return;
    }

    if (orderMode === "pickup" && !effectivePickupTime) {
      setValidationError("Please select your advance pickup date and time.");
      return;
    }

    const res = await confirmCurrentOrder();
    if (res?.order_id) {
      router.push(`/orders/${encodeURIComponent(res.order_id)}`);
    }
  };

  if (cart.items.length === 0) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 rounded-md border border-border-warm bg-surface p-8 text-center">
        <h1 className="text-xl font-bold text-ink">
          {orderMode === "pickup"
            ? "Schedule an Advance Pickup"
            : "Nothing to Checkout"}
        </h1>
        <p className="text-xs text-ink-muted">
          {orderMode === "pickup"
            ? "Pick your preferred pickup time below, then choose your dishes from the Menu or Order Chat."
            : "Add items from the Menu or Order Chat first."}
        </p>

        {orderMode === "pickup" && (
          <div className="mx-auto max-w-md space-y-2 rounded-md border border-indigo-200 bg-indigo-50/50 p-4 text-left">
            <label className="block text-xs font-semibold text-indigo-950">
              Pickup Date &amp; Time
            </label>
            <input
              type="datetime-local"
              value={scheduledPickerValue}
              onChange={(e) => setScheduledPickerValue(e.target.value)}
              className="w-full rounded-md border border-indigo-300 bg-surface px-3 py-2 text-xs text-ink"
            />
            {effectivePickupTime && (
              <p className="text-xs font-semibold text-indigo-900">
                Saved Pickup Time:{" "}
                {new Date(effectivePickupTime).toLocaleString()}
              </p>
            )}
          </div>
        )}

        <div className="flex justify-center gap-3 pt-2">
          <Link
            href="/menu"
            className="rounded-md bg-terracotta px-5 py-2.5 text-xs font-bold text-white hover:bg-terracotta-dark"
          >
            Go to Menu
          </Link>
          <Link
            href="/chat"
            className="rounded-md border border-border-warm px-5 py-2.5 text-xs font-bold text-zinc-800 hover:bg-canvas"
          >
            Go to Chat
          </Link>
        </div>
      </div>
    );
  }

  return (
    <form
      onSubmit={handleConfirm}
      className="mx-auto max-w-3xl space-y-6 rounded-md border border-border-warm bg-surface p-6 shadow-xs"
    >
      <div>
        <h1 className="text-2xl font-bold text-ink">
          Order Read-Back &amp; Confirmation
        </h1>
        <p className="text-xs text-ink-muted">
          Verify your dishes, contact details, and pickup time before confirming.
        </p>
      </div>

      {/* Full Read-Back Summary */}
      <section className="space-y-2 rounded-md border border-border-warm bg-canvas p-4">
        <h2 className="text-xs font-bold uppercase tracking-wider text-ink-muted">
          Order Read-Back
        </h2>
        <ul className="divide-y divide-zinc-200 text-xs">
          {cart.items.map((item, idx) => (
            <li
              key={`${item.name}_${idx}`}
              className="flex items-center justify-between py-2"
            >
              <div>
                <span className="font-bold text-ink">
                  {item.qty} &times; {item.name}
                </span>
                {item.person_label && (
                  <span className="ml-2 rounded bg-warn-soft px-1.5 py-0.5 text-[10px] font-semibold text-warn-text">
                    {item.person_label}
                  </span>
                )}
              </div>
              <span className="font-bold text-ink">
                Rs{" "}
                {(item.line_total ?? item.unit_price * item.qty).toLocaleString()}
              </span>
            </li>
          ))}
        </ul>

        <div className="space-y-1 border-t border-border-warm pt-2 text-xs">
          <div className="flex justify-between text-ink-muted">
            <span>Subtotal</span>
            <span>Rs {cart.subtotal.toLocaleString()}</span>
          </div>
          <div className="flex justify-between text-ink-muted">
            <span>Tax</span>
            <span>Rs {cart.tax.toLocaleString()}</span>
          </div>
          <div className="flex justify-between text-sm font-extrabold text-ink">
            <span>Total Payable</span>
            <span>Rs {cart.total.toLocaleString()}</span>
          </div>
        </div>
      </section>

      {/* Customer Details */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div>
          <label className="mb-1 block text-xs font-bold text-zinc-800">
            Full Name
          </label>
          <input
            type="text"
            required
            value={customerName}
            onChange={(e) => setCustomerName(e.target.value)}
            placeholder="e.g. Faizan Asif"
            className="w-full rounded-md border border-border-warm px-3.5 py-2.5 text-sm text-ink"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-bold text-zinc-800">
            Mobile Number (PK Format)
          </label>
          <input
            type="tel"
            required
            value={customerPhone}
            onChange={(e) => setCustomerPhone(e.target.value)}
            placeholder="0300-1234567 or +923001234567"
            className="w-full rounded-md border border-border-warm px-3.5 py-2.5 text-sm text-ink"
          />
        </div>
      </section>

      {/* Order Type: Now vs Advance Pickup */}
      <section className="space-y-3">
        <label className="block text-xs font-bold text-zinc-800">
          Order Type
        </label>
        <div className="grid grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => {
              setOrderMode("now");
              clearScheduledPicker();
            }}
            className={`rounded-md border p-3 text-left text-xs ${
              orderMode === "now"
                ? "border-terracotta bg-brand-soft font-bold text-warn-text"
                : "border-border-warm text-ink-muted"
            }`}
          >
            <p>Order Now</p>
            <p className="mt-0.5 text-[11px] font-normal text-ink-muted">
              {etaMinutes
                ? `Ready in ~${etaMinutes} mins`
                : "Immediate kitchen prep"}
            </p>
          </button>

          <button
            type="button"
            onClick={() => setOrderMode("pickup")}
            className={`rounded-md border p-3 text-left text-xs ${
              orderMode === "pickup"
                ? "border-indigo-600 bg-indigo-50 font-bold text-indigo-950"
                : "border-border-warm text-ink-muted"
            }`}
          >
            <p>Advance Pickup</p>
            <p className="mt-0.5 text-[11px] font-normal text-ink-muted">
              Schedule date &amp; time
            </p>
          </button>
        </div>

        {orderMode === "pickup" && (
          <div className="space-y-2 rounded-md border border-indigo-200 bg-indigo-50/50 p-3.5">
            <label className="block text-xs font-semibold text-indigo-950">
              Pickup Date &amp; Time
            </label>
            <input
              type="datetime-local"
              value={scheduledPickerValue}
              onChange={(e) => setScheduledPickerValue(e.target.value)}
              className="rounded-md border border-indigo-300 bg-surface px-3 py-2 text-xs text-ink"
            />
            {effectivePickupTime && (
              <p className="text-xs font-semibold text-indigo-900">
                Scheduled Pickup Read-Back:{" "}
                {new Date(effectivePickupTime).toLocaleString()}
              </p>
            )}
          </div>
        )}
      </section>

      {!needsConfirmation && (
        <div className="rounded-md border border-warn-border bg-brand-soft p-3.5 text-xs text-warn-text">
          <p className="font-bold">Clarification Needed Before Confirming</p>
          <p className="mt-0.5">
            The assistant has not marked this order ready for confirmation yet.
            Please finish any pending dish/deal options in{" "}
            <Link href="/chat" className="font-bold underline">
              Order Chat
            </Link>{" "}
            first.
          </p>
        </div>
      )}

      {(validationError || confirmError) && (
        <p className="rounded-md bg-danger-soft px-3.5 py-2.5 text-xs font-semibold text-danger">
          {validationError || confirmError}
        </p>
      )}

      <button
        type="submit"
        disabled={!needsConfirmation || confirmLoading}
        className="w-full rounded-md bg-terracotta py-3.5 text-sm font-extrabold text-white hover:bg-terracotta-dark disabled:cursor-not-allowed disabled:bg-zinc-300 disabled:text-ink-muted"
      >
        {confirmLoading
          ? "Confirming Order..."
          : `Confirm Order (Rs ${cart.total.toLocaleString()})`}
      </button>
    </form>
  );
}

export default function CheckoutPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-3xl rounded-md border border-border-warm bg-surface p-8 text-center text-sm text-ink-muted">
          Loading checkout...
        </div>
      }
    >
      <CheckoutContent />
    </Suspense>
  );
}