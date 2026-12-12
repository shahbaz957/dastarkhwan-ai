"use client";

import { useCustomer } from "@/context/CustomerContext";

export function SessionBanner() {
  const {
    recoveredSession,
    cart,
    dismissRecoveredBanner,
    startFreshSession,
    setCartOpen,
  } = useCustomer();

  if (!recoveredSession) return null;

  return (
    <div className="border-b border-amber-200 bg-amber-50 px-4 py-3">
      <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-2 sm:flex-row sm:items-center">
        <div className="text-sm text-amber-950">
          <span className="font-semibold">
            Welcome back! Continue your previous order?
          </span>{" "}
          {cart.items.length > 0 && (
            <span className="text-amber-800">
              ({cart.items.length} item{cart.items.length > 1 ? "s" : ""} saved
              — Total Rs {cart.total.toLocaleString()})
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => {
              dismissRecoveredBanner();
              setCartOpen(true);
            }}
            className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
          >
            View Saved Cart
          </button>
          <button
            type="button"
            onClick={dismissRecoveredBanner}
            className="rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs font-medium text-amber-900 hover:bg-amber-100"
          >
            Continue
          </button>
          <button
            type="button"
            onClick={startFreshSession}
            className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-amber-800 underline hover:text-amber-950"
          >
            Start Fresh
          </button>
        </div>
      </div>
    </div>
  );
}