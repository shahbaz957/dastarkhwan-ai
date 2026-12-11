"use client";

import { Suspense } from "react";
import { usePathname } from "next/navigation";
import { CustomerProvider } from "@/context/CustomerContext";
import { Navbar } from "./Navbar";
import { SessionBanner } from "./SessionBanner";
import { CartDrawer } from "./CartDrawer";

function CustomerShellInner({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname?.startsWith("/admin")) {
    return <>{children}</>;
  }

  return (
    <CustomerProvider>
      <Navbar />
      <SessionBanner />
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      <CartDrawer />
    </CustomerProvider>
  );
}

export function CustomerShell({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-zinc-50">
          <div className="h-16 border-b border-zinc-200 bg-white" />
        </div>
      }
    >
      <CustomerShellInner>{children}</CustomerShellInner>
    </Suspense>
  );
}