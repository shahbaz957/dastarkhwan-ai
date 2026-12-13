"use client";

import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

const NAV_ITEMS = [
  { href: "/admin", label: "Dashboard" },
  { href: "/admin/kitchen", label: "Kitchen Queue" },
  { href: "/admin/pickups", label: "Advance Pickups" },
  { href: "/admin/menu", label: "Menu" },
  { href: "/admin/reservations", label: "Reservations" },
  { href: "/admin/handoffs", label: "Handoffs" },
  { href: "/admin/inventory", label: "Inventory" },
  { href: "/admin/purchase-orders", label: "Purchase Orders" },
  { href: "/admin/analytics", label: "Analytics" },
  { href: "/admin/feedback", label: "Feedback" },
];

function AdminNav() {
  const pathname = usePathname();

  return (
    <nav className="p-3 flex lg:flex-col gap-1.5 overflow-x-auto">
      {NAV_ITEMS.map((item) => {
        const active =
          item.href === "/admin"
            ? pathname === "/admin"
            : pathname.startsWith(item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            className={`whitespace-nowrap rounded-md px-3.5 py-2.5 text-base font-semibold transition-colors ${
              active
                ? "bg-admin-brand text-white"
                : "text-admin-text-muted hover:bg-admin-surface-muted hover:text-admin-text"
            }`}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

export default function AdminLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const isMock = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

  return (
    <div className="admin-shell flex flex-col lg:flex-row">
      <aside className="w-full lg:w-64 shrink-0 border-b lg:border-b-0 lg:border-r border-admin-border bg-admin-surface flex flex-col justify-between">
        <div>
          <div className="p-5 border-b border-admin-border flex items-center justify-between gap-3 lg:block">
            <div className="min-w-0">
              <BrandLogo variant="logo" className="max-w-[280px]" />
              <h1 className="text-lg font-bold text-admin-text mt-2">
                Staff &amp; Kitchen
              </h1>
            </div>
            <span
              className={`mt-0 lg:mt-2.5 inline-flex items-center rounded-md px-2.5 py-0.5 text-xs font-bold border ${
                isMock
                  ? "bg-admin-warn-bg text-admin-warn-text border-admin-warn-border"
                  : "bg-admin-success-bg text-admin-success-text border-admin-success-border"
              }`}
            >
              {isMock ? "Mock Mode" : "Live API"}
            </span>
          </div>
          <Suspense
            fallback={
              <div className="p-3 text-sm text-admin-text-muted">
                Loading menu...
              </div>
            }
          >
            <AdminNav />
          </Suspense>
        </div>

        <div className="hidden lg:block p-4 border-t border-admin-border text-xs text-admin-text-muted">
          <p className="font-semibold text-admin-text">Kitchen Display</p>
          <p className="mt-0.5">Queue polls every 3s</p>
        </div>
      </aside>

      <main className="mx-auto w-full max-w-[min(100%,90rem)] flex-1 px-2.5 py-5 sm:px-3.5 sm:py-7 lg:px-4">
        {children}
      </main>
    </div>
  );
}
