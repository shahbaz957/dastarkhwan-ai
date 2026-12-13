"use client";

import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { adminLogout, getAdminSession } from "@/lib/admin-api";
import { AdminCopilotWidget } from "./_components/AdminCopilotWidget";
import { AdminNotificationBell } from "./_components/AdminNotificationBell";
import { LoadingState } from "./_components/AdminUI";

const NAV_ITEMS = [
  { href: "/admin", label: "Dashboard" },
  { href: "/admin/agent", label: "AI Copilot" },
  { href: "/admin/kitchen", label: "Kitchen Queue" },
  { href: "/admin/pickups", label: "Advance Pickups" },
  { href: "/admin/menu", label: "Menu" },
  { href: "/admin/reservations", label: "Reservations" },
  { href: "/admin/handoffs", label: "Handoffs" },
  { href: "/admin/inventory", label: "Inventory" },
  { href: "/admin/purchase-orders", label: "Purchase Orders" },
  { href: "/admin/analytics", label: "Analytics" },
  { href: "/admin/traces", label: "Agent Traces" },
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
  const pathname = usePathname();
  const router = useRouter();
  const isLoginPage = pathname === "/admin/login" || pathname.startsWith("/admin/login/");
  const isMock = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

  const [checkingAuth, setCheckingAuth] = useState(!isLoginPage);
  const [adminUser, setAdminUser] = useState<string | null>(null);

  useEffect(() => {
    if (isLoginPage) {
      setCheckingAuth(false);
      return;
    }
    if (adminUser) {
      setCheckingAuth(false);
      return;
    }
    let active = true;
    setCheckingAuth(true);
    getAdminSession()
      .then((session) => {
        if (!active) return;
        if (session?.ok) {
          setAdminUser(session.username);
          setCheckingAuth(false);
        } else {
          const next = encodeURIComponent(pathname || "/admin");
          router.replace(`/admin/login?next=${next}`);
        }
      })
      .catch(() => {
        if (!active) return;
        const next = encodeURIComponent(pathname || "/admin");
        router.replace(`/admin/login?next=${next}`);
      });
    return () => {
      active = false;
    };
  }, [adminUser, isLoginPage, pathname, router]);

  async function handleLogout() {
    await adminLogout();
    setAdminUser(null);
    router.replace("/admin/login");
  }

  if (isLoginPage) {
    return <>{children}</>;
  }

  return (
    <div className="admin-shell flex flex-col lg:flex-row">
      {!checkingAuth && (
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

          <div className="p-4 border-t border-admin-border space-y-3 text-xs text-admin-text-muted">
            <div className="hidden lg:block">
              <p className="font-semibold text-admin-text">Kitchen Display</p>
              <p className="mt-0.5">Queue polls every 3s</p>
            </div>
            {adminUser && (
              <p className="text-xs text-admin-text-muted truncate">
                Signed in as{" "}
                <span className="font-semibold text-admin-text">{adminUser}</span>
              </p>
            )}
            <button
              type="button"
              onClick={handleLogout}
              className="admin-btn-secondary w-full text-sm py-2"
            >
              Sign Out
            </button>
          </div>
        </aside>
      )}

      <main className="mx-auto w-full max-w-[min(100%,90rem)] flex-1 px-2.5 py-5 sm:px-3.5 sm:py-7 lg:px-4">
        {!checkingAuth && (
          <div className="mb-3 flex justify-end">
            <AdminNotificationBell />
          </div>
        )}
        {checkingAuth && (
          <div className="py-6">
            <LoadingState label="Checking admin access..." />
          </div>
        )}
        <div className={checkingAuth ? "hidden" : ""}>{children}</div>
      </main>
      {!checkingAuth && <AdminCopilotWidget />}
    </div>
  );
}
