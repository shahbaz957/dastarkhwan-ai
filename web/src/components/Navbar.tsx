"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";

const NAV_LINKS = [
  { href: "/", label: "Home" },
  { href: "/menu", label: "Menu" },
  { href: "/chat", label: "Order Chat" },
  { href: "/cart", label: "Cart" },
  { href: "/orders", label: "My Orders" },
  { href: "/reservations", label: "Reserve" },
];

export function Navbar() {
  const pathname = usePathname();
  const { cart, trackedOrders, setCartOpen } = useCustomer();
  const isMock = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

  const itemCount = cart.items.reduce((sum, item) => sum + (item.qty || 1), 0);

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200 bg-white/95 backdrop-blur-xs">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-600 text-base font-extrabold text-white">
              D
            </span>
            <div>
              <p className="text-sm font-bold leading-tight text-zinc-900">
                Dastarkhwan AI
              </p>
              <p className="text-[11px] text-zinc-500">
                Urdu–English Smart Ordering
              </p>
            </div>
          </Link>

          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
              isMock
                ? "bg-amber-100 text-amber-800"
                : "bg-emerald-100 text-emerald-800"
            }`}
          >
            {isMock ? "Mock Mode" : "Live API"}
          </span>
        </div>

        <nav className="flex flex-wrap items-center gap-1.5">
          {NAV_LINKS.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/"
                : pathname?.startsWith(link.href);

            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  active
                    ? "bg-amber-600 text-white"
                    : "text-zinc-700 hover:bg-zinc-100"
                }`}
              >
                {link.label}
                {link.href === "/orders" && trackedOrders.length > 0 && (
                  <span className="ml-1.5 rounded-full bg-zinc-900/15 px-1.5 py-0.5 text-[10px]">
                    {trackedOrders.length}
                  </span>
                )}
              </Link>
            );
          })}

          <button
            type="button"
            onClick={() => setCartOpen(true)}
            className="ml-1 rounded-xl bg-zinc-900 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-zinc-800"
          >
            Cart ({itemCount})
          </button>
        </nav>
      </div>
    </header>
  );
}