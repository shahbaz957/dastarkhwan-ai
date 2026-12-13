"use client";

import { Suspense } from "react";
import { usePathname } from "next/navigation";
import { CustomerProvider } from "@/context/CustomerContext";
import { Navbar } from "./Navbar";
import { SessionBanner } from "./SessionBanner";
import { CartDrawer } from "./CartDrawer";
import { PAGE_MAIN_CLASS } from "@/lib/layout";

function CustomerShellInner({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname?.startsWith("/admin")) {
    return <>{children}</>;
  }

  return (
    <CustomerProvider>
      <div className="min-h-screen bg-canvas text-ink">
        <Navbar />
        <SessionBanner />
        <main className={PAGE_MAIN_CLASS}>
          {children}
        </main>
        <CartDrawer />
      </div>
    </CustomerProvider>
  );
}

export function CustomerShell({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-canvas">
          <div className="h-16 border-b border-border-warm bg-white" />
        </div>
      }
    >
      <CustomerShellInner>{children}</CustomerShellInner>
    </Suspense>
  );
}