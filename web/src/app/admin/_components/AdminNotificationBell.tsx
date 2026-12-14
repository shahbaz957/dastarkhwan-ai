"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { DailyBriefing, getDailyBriefing } from "@/lib/admin-api";

type NoticeItem = {
  id: string;
  title: string;
  detail: string;
  href: string;
  tone: "warn" | "danger" | "info";
};

function buildNotices(b: DailyBriefing | null): NoticeItem[] {
  if (!b) return [];
  const items: NoticeItem[] = [];
  if (b.pending_handoffs > 0) {
    items.push({
      id: "handoffs",
      title: `${b.pending_handoffs} Pending Handoff(s)`,
      detail: "Customers waiting for staff approval or cart review",
      href: "/admin/handoffs",
      tone: "danger",
    });
  }
  if (b.draft_purchase_orders > 0) {
    items.push({
      id: "pos",
      title: `${b.draft_purchase_orders} Draft Purchase Order(s)`,
      detail: "Agent-drafted restock orders awaiting your approval",
      href: "/admin/purchase-orders",
      tone: "warn",
    });
  }
  if (b.expired_count > 0) {
    items.push({
      id: "expired",
      title: `${b.expired_count} Expired Ingredient(s)`,
      detail: "Review expired stock in Inventory",
      href: "/admin/inventory",
      tone: "danger",
    });
  }
  if (b.low_stock_count > 0) {
    items.push({
      id: "low_stock",
      title: `${b.low_stock_count} Low-Stock Ingredient(s)`,
      detail: "Check stock levels or draft a purchase order",
      href: "/admin/inventory",
      tone: "warn",
    });
  }
  if (b.failed_traces_count > 0) {
    items.push({
      id: "traces",
      title: `${b.failed_traces_count} Failed AI Trace(s)`,
      detail: "Inspect failed chats and approve alias fixes",
      href: "/admin/traces",
      tone: "info",
    });
  }
  return items;
}

export function AdminNotificationBell() {
  const [open, setOpen] = useState(false);
  const [briefing, setBriefing] = useState<DailyBriefing | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const load = useCallback(async () => {
    try {
      const data = await getDailyBriefing();
      setBriefing(data);
    } catch {
      // non-fatal
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, [load]);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    if (open) document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  const notices = buildNotices(briefing);

  return (
    <div ref={containerRef} className="relative flex justify-end">
      <button
        type="button"
        onClick={() => {
          setOpen((v) => !v);
          load();
        }}
        aria-label="Admin Notifications"
        className="cursor-pointer relative inline-flex items-center gap-2 rounded-md border border-admin-border bg-admin-surface px-3 py-1.5 text-sm font-semibold text-admin-text hover:bg-admin-surface-muted transition-colors"
      >
        <svg
          className="h-4 w-4 text-admin-text"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        <span className="hidden sm:inline">Notifications</span>
        {notices.length > 0 && (
          <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-admin-brand px-1.5 text-xs font-bold text-white">
            {notices.length}
          </span>
        )}
      </button>

      {open && (
        <div className="admin-card absolute right-0 top-full mt-2 w-[min(90vw,22rem)] z-50 shadow-xl overflow-hidden">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-admin-border bg-admin-surface-muted">
            <span className="text-sm font-bold text-admin-text">
              Notifications ({notices.length})
            </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="cursor-pointer text-sm font-bold text-admin-text-muted hover:text-admin-text"
            >
              ×
            </button>
          </div>
          {notices.length === 0 ? (
            <div className="p-4 text-sm text-admin-text-muted">
              All clear — no pending notifications.
            </div>
          ) : (
            <ul className="divide-y divide-admin-border max-h-80 overflow-y-auto">
              {notices.map((n) => (
                <li key={n.id}>
                  <Link
                    href={n.href}
                    onClick={() => setOpen(false)}
                    className="block px-4 py-3 hover:bg-admin-surface-muted transition-colors"
                  >
                    <p
                      className={`text-sm font-bold ${
                        n.tone === "danger"
                          ? "text-admin-danger-text"
                          : n.tone === "warn"
                            ? "text-admin-warn-text"
                            : "text-admin-info-text"
                      }`}
                    >
                      {n.title}
                    </p>
                    <p className="text-xs text-admin-text-muted mt-0.5">
                      {n.detail} →
                    </p>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
