"use client";

import { useCustomer } from "@/context/CustomerContext";
import { Button } from "@/components/ui";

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
    <div className="border-b border-warn-border bg-warn-soft py-3">
      <div className="mx-auto flex w-full max-w-[min(100%,90rem)] flex-col items-start justify-between gap-2 px-2.5 sm:flex-row sm:items-center sm:px-3.5 lg:px-4">
        <div className="text-sm text-warn-text">
          <span className="font-semibold">
            Welcome back! Continue your previous order?
          </span>{" "}
          {cart.items.length > 0 && (
            <span className="text-warn-text/80">
              ({cart.items.length} item{cart.items.length > 1 ? "s" : ""} saved
              — Total Rs {cart.total.toLocaleString()})
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            size="sm"
            pill={false}
            onClick={() => {
              dismissRecoveredBanner();
              setCartOpen(true);
            }}
          >
            View Saved Cart
          </Button>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            pill={false}
            onClick={dismissRecoveredBanner}
          >
            Continue
          </Button>
          <button
            type="button"
            onClick={startFreshSession}
            className="rounded-md px-2.5 py-1.5 text-xs font-medium text-warn-text underline hover:text-terracotta-dark"
          >
            Start Fresh
          </button>
        </div>
      </div>
    </div>
  );
}