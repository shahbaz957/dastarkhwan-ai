"use client";

import { usePathname } from "next/navigation";
import { CustomerProvider } from "@/context/CustomerContext";
import { Navbar } from "./Navbar";
import { SessionBanner } from "./SessionBanner";
import { CartDrawer } from "./CartDrawer";

export function CustomerShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  if (pathname?.startsWith("/admin")) {
    return <>{children}</>;
  }

  return (
    <CustomerProvider>
      <Navbar />
      <SessionBanner />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5">
        {children}
      </main>
      <CartDrawer />
    </CustomerProvider>
  );
}