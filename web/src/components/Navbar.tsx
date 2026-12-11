"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";

const NAV_LINKS = [
  { href: "/", label: "Home", icon: "home" },
  { href: "/menu", label: "Menu", icon: "menu" },
  { href: "/chat", label: "Order Chat", icon: "chat" },
  { href: "/orders", label: "My Orders", icon: "orders" },
  { href: "/reservations", label: "Reserve", icon: "reserve" },
] as const;

function NavIcon({ name }: { name: (typeof NAV_LINKS)[number]["icon"] }) {
  const cls = "h-3.5 w-3.5 shrink-0";
  switch (name) {
    case "home":
      return (
        <svg className={cls} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M3 10.5L12 3l9 7.5V20a1 1 0 01-1 1h-5v-6H9v6H4a1 1 0 01-1-1v-9.5z" />
        </svg>
      );
    case "menu":
      return (
        <svg className={cls} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M8 3v7a2 2 0 01-2 2H5m3-9v18M5 3v4a2 2 0 002 2m9-6v18m0-18c2 0 3 2 3 5s-1 5-3 5" />
        </svg>
      );
    case "chat":
      return (
        <svg className={cls} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M8 10h8M8 14h5m-9 6l1.5-4.5A8 8 0 1112 20a7.9 7.9 0 01-3.5-.8L4 20z" />
        </svg>
      );
    case "orders":
      return (
        <svg className={cls} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M9 5h6m-6 4h6m-6 4h4M6 3h12a1 1 0 011 1v17l-3-2-3 2-3-2-3 2V4a1 1 0 011-1z" />
        </svg>
      );
    case "reserve":
      return (
        <svg className={cls} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M8 3v3m8-3v3M4 9h16M5 5h14a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V6a1 1 0 011-1z" />
        </svg>
      );
  }
}

export function Navbar() {
  const pathname = usePathname();
  const { cart, trackedOrders, setCartOpen } = useCustomer();
  const isMock = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

  const itemCount = cart.items.reduce((sum, item) => sum + (item.qty || 1), 0);

  return (
    <header className="sticky top-0 z-30 border-b border-[#EAE2D6] bg-white/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#C2410C] font-serif text-lg font-bold text-white shadow-xs">
              د
            </span>
            <div>
              <p className="font-serif text-base font-bold leading-tight text-[#1C1917]">
                Dastarkhwan
              </p>
              <p className="text-[10px] font-semibold tracking-widest uppercase text-[#6B6258]">
                AI · Lahore
              </p>
            </div>
          </Link>

          <span
            className={`hidden items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-semibold sm:inline-flex ${
              isMock
                ? "bg-[#FAF2EA] text-[#C2410C]"
                : "bg-[#EDF7F0] text-[#0F5132]"
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                isMock ? "bg-[#C2410C]" : "bg-[#0F5132]"
              }`}
            />
            {isMock ? "Mock" : "Live"}
          </span>
        </div>

        {/* Desktop Nav */}
        <nav className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/"
                : pathname?.startsWith(link.href);

            return (
              <Link
                key={link.href}
                href={link.href}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-[#FAF2EA] text-[#C2410C]"
                    : "text-[#6B6258] hover:bg-[#FAF7F2] hover:text-[#1C1917]"
                }`}
              >
                <NavIcon name={link.icon} />
                <span>{link.label}</span>
                {link.href === "/orders" && trackedOrders.length > 0 && (
                  <span className="rounded-full bg-[#C2410C]/15 px-1.5 py-0.5 text-[10px] font-bold text-[#C2410C]">
                    {trackedOrders.length}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        {/* Cart Pill */}
        <button
          type="button"
          onClick={() => setCartOpen(true)}
          className="inline-flex items-center gap-2 rounded-full border border-[#EAE2D6] bg-white px-4 py-2 text-xs font-bold text-[#1C1917] shadow-2xs transition-colors hover:border-[#C2410C] hover:bg-[#FAF7F2]"
        >
          <svg
            className="h-4 w-4 text-[#C2410C]"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={2}
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M3 4h2l2.4 11.2a1 1 0 001 .8h9.8a1 1 0 001-.8L21 7H6"
            />
            <circle cx="9.5" cy="20" r="1.25" fill="currentColor" />
            <circle cx="17.5" cy="20" r="1.25" fill="currentColor" />
          </svg>
          <span>Cart ({itemCount})</span>
        </button>
      </div>

      {/* Mobile Scrollable Pill Bar */}
      <nav className="flex items-center gap-1.5 overflow-x-auto border-t border-[#F0E9DE] px-4 py-2 md:hidden">
        {NAV_LINKS.map((link) => {
          const active =
            link.href === "/"
              ? pathname === "/"
              : pathname?.startsWith(link.href);

          return (
            <Link
              key={link.href}
              href={link.href}
              className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "bg-[#C2410C] text-white"
                  : "bg-[#FAF7F2] text-[#6B6258]"
              }`}
            >
              <NavIcon name={link.icon} />
              <span>{link.label}</span>
              {link.href === "/orders" && trackedOrders.length > 0 && (
                <span
                  className={`rounded-full px-1.5 text-[10px] font-bold ${
                    active ? "bg-white/25 text-white" : "bg-[#EAE2D6] text-[#1C1917]"
                  }`}
                >
                  {trackedOrders.length}
                </span>
              )}
            </Link>
          );
        })}
      </nav>
    </header>
  );
}