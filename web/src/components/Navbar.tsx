"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";
import { USE_MOCKS } from "@/lib/api";

export function Navbar() {
  const pathname = usePathname();
  const { cart, setCartOpen, trackedOrders, needsConfirmation } = useCustomer();

  const totalQty = cart.items.reduce((acc, item) => acc + item.qty, 0);
  const activeOrdersCount = trackedOrders.filter(
    (o) => !["picked_up", "completed", "cancelled", "no_show"].includes(o.status)
  ).length;

  const navLinkClass = (href: string) =>
    `px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
      pathname === href
        ? "bg-amber-600 text-white"
        : "text-zinc-700 hover:bg-amber-50 hover:text-amber-800"
    }`;

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-3">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-600 text-lg font-bold text-white shadow-sm">
              D
            </span>
            <div>
              <span className="block text-base font-bold leading-tight text-zinc-900">
                Dastarkhwan AI
              </span>
              <span className="block text-[11px] text-zinc-500">
                Urdu–English Smart Ordering
              </span>
            </div>
          </Link>
          <span
            className={`hidden rounded-full px-2 py-0.5 text-[11px] font-medium sm:inline-block ${
              USE_MOCKS
                ? "bg-amber-100 text-amber-800"
                : "bg-emerald-100 text-emerald-800"
            }`}
          >
            {USE_MOCKS ? "Mock Mode" : "Live API"}
          </span>
        </div>

        <nav className="flex items-center gap-1 sm:gap-2">
          <Link href="/" className={navLinkClass("/")}>
            Menu &amp; Chat
          </Link>
          <Link href="/orders" className={navLinkClass("/orders")}>
            My Orders
            {activeOrdersCount > 0 && (
              <span className="ml-1.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-emerald-600 px-1.5 text-[11px] font-semibold text-white">
                {activeOrdersCount}
              </span>
            )}
          </Link>
          <Link href="/reservations" className={navLinkClass("/reservations")}>
            Reserve
          </Link>

          <button
            type="button"
            onClick={() => setCartOpen(true)}
            className={`relative ml-1 flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-semibold shadow-sm transition-colors ${
              needsConfirmation
                ? "bg-emerald-600 text-white hover:bg-emerald-700"
                : "bg-zinc-900 text-white hover:bg-zinc-800"
            }`}
          >
            <svg
              className="h-4 w-4"
              fill="none"
              viewBox="0 0 24 24"
              stroke="currentColor"
              strokeWidth={2}
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M3 3h2l.4 2M7 13h10l4-8H5.4M7 13L5.4 5M7 13l-2.293 2.293c-.63.63-.184 1.707.707 1.707H17m0 0a2 2 0 100 4 2 2 0 000-4zm-8 2a2 2 0 11-4 0 2 2 0 014 0z"
              />
            </svg>
            <span>Cart ({totalQty})</span>
            {cart.total > 0 && (
              <span className="hidden border-l border-white/25 pl-2 sm:inline">
                Rs {cart.total.toLocaleString()}
              </span>
            )}
            {needsConfirmation && (
              <span className="absolute -right-1 -top-1 flex h-3 w-3">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-300 opacity-75" />
                <span className="relative inline-flex h-3 w-3 rounded-full bg-emerald-400" />
              </span>
            )}
          </button>
        </nav>
      </div>
    </header>
  );
}