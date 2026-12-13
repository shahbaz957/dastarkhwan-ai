"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCustomer } from "@/context/CustomerContext";
import { Badge, Button } from "@/components/ui";
import { cn } from "@/lib/cn";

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

function NavLink({
  link,
  active,
  mobile,
  ordersCount,
}: {
  link: (typeof NAV_LINKS)[number];
  active: boolean;
  mobile?: boolean;
  ordersCount: number;
}) {
  return (
    <Link
      href={link.href}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-md px-3.5 py-2 text-xs font-semibold transition-colors",
        mobile
          ? active
            ? "bg-brand-soft text-terracotta"
            : "bg-canvas text-ink-muted"
          : active
            ? "bg-brand-soft text-terracotta"
            : "text-ink-muted hover:bg-canvas hover:text-ink",
        mobile && "py-1.5 px-3"
      )}
    >
      <NavIcon name={link.icon} />
      <span>{link.label}</span>
      {link.href === "/orders" && ordersCount > 0 && (
        <span
          className={cn(
            "rounded-md px-1.5 text-[10px] font-bold",
            mobile
              ? active
                ? "bg-white/25 text-white"
                : "bg-border-warm text-ink"
              : "bg-terracotta/15 text-terracotta"
          )}
        >
          {ordersCount}
        </span>
      )}
    </Link>
  );
}

export function Navbar() {
  const pathname = usePathname();
  const { cart, trackedOrders, setCartOpen } = useCustomer();
  const isMock = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

  const itemCount = cart.items.reduce((sum, item) => sum + (item.qty || 1), 0);

  return (
    <header className="sticky top-0 z-30 border-b border-border-warm bg-surface/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-md bg-terracotta text-lg font-bold text-white shadow-xs">
              د
            </span>
            <div>
              <p className="text-base font-bold leading-tight text-ink">
                Dastarkhwan
              </p>
              <p className="text-micro font-semibold tracking-widest uppercase text-ink-muted">
                AI · Lahore
              </p>
            </div>
          </Link>

          <Badge
            tone={isMock ? "mock" : "live"}
            dot
            className="hidden sm:inline-flex normal-case tracking-normal"
          >
            {isMock ? "Mock" : "Live"}
          </Badge>
        </div>

        <nav className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/"
                : pathname?.startsWith(link.href);
            return (
              <NavLink
                key={link.href}
                link={link}
                active={!!active}
                ordersCount={trackedOrders.length}
              />
            );
          })}
        </nav>

        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => setCartOpen(true)}
          className="font-bold"
        >
          <svg
            className="h-4 w-4 text-terracotta"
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
        </Button>
      </div>

      <nav className="flex items-center gap-1.5 overflow-x-auto border-t border-border-subtle px-4 py-2 md:hidden">
        {NAV_LINKS.map((link) => {
          const active =
            link.href === "/"
              ? pathname === "/"
              : pathname?.startsWith(link.href);
          return (
            <NavLink
              key={link.href}
              link={link}
              active={!!active}
              mobile
              ordersCount={trackedOrders.length}
            />
          );
        })}
      </nav>
    </header>
  );
}