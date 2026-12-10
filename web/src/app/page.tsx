"use client";

import { useState } from "react";
import { MenuSection } from "@/components/MenuSection";
import { ChatPanel } from "@/components/ChatPanel";

export default function HomePage() {
  const [mobileTab, setMobileTab] = useState<"menu" | "chat">("menu");

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-2 rounded-xl bg-zinc-200/70 p-1 lg:hidden">
        <button
          type="button"
          onClick={() => setMobileTab("menu")}
          className={`rounded-lg py-2 text-sm font-semibold ${
            mobileTab === "menu" ? "bg-white text-zinc-900 shadow-xs" : "text-zinc-600"
          }`}
        >
          Menu &amp; Deals
        </button>
        <button
          type="button"
          onClick={() => setMobileTab("chat")}
          className={`rounded-lg py-2 text-sm font-semibold ${
            mobileTab === "chat" ? "bg-white text-zinc-900 shadow-xs" : "text-zinc-600"
          }`}
        >
          Chat &amp; Voice
        </button>
      </div>

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
        <div className={`lg:col-span-7 ${mobileTab === "chat" ? "hidden lg:block" : "block"}`}>
          <MenuSection />
        </div>
        <div className={`lg:sticky lg:top-20 lg:col-span-5 ${mobileTab === "menu" ? "hidden lg:block" : "block"}`}>
          <ChatPanel />
        </div>
      </div>
    </div>
  );
}