"use client";

import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";

export default function HomePage() {
  const { menu, menuLoading, menuError, refreshMenu } = useCustomer();

  const featuredDeals = menu.filter((item) => {
    const raw = item as unknown as Record<string, unknown>;
    return (
      Boolean(raw.is_deal) ||
      item.category?.toLowerCase().includes("deal") ||
      item.name.toLowerCase().includes("deal")
    );
  });

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      {/* Hero Banner */}
      <section className="rounded-3xl border border-amber-200 bg-gradient-to-br from-amber-50 via-white to-orange-50 p-6 shadow-xs sm:p-10">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
            Open Daily: 12:00 PM – 12:00 AM
          </span>
          <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-semibold text-amber-900">
            100% Halal &bull; Urdu &amp; English Voice/Chat
          </span>
        </div>

        <h1 className="mt-4 text-3xl font-extrabold tracking-tight text-zinc-900 sm:text-4xl">
          Dastarkhwan AI
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-zinc-600 sm:text-base">
          Authentic Pakistani cuisine ordered your way — browse the menu, speak or
          type in Urdu &amp; English, schedule an advance pickup, or reserve a table.
        </p>

        {/* Primary 3 Actions */}
        <div className="mt-6 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Link
            href="/menu"
            className="flex flex-col justify-between rounded-2xl bg-amber-600 p-5 text-white shadow-xs transition hover:bg-amber-700"
          >
            <span className="text-base font-extrabold">Order Now</span>
            <span className="mt-1 text-xs text-amber-100">
              Browse menu, customize deals &amp; order fast &rarr;
            </span>
          </Link>

          <Link
            href="/checkout?mode=pickup"
            className="flex flex-col justify-between rounded-2xl border border-zinc-300 bg-white p-5 text-zinc-900 shadow-xs transition hover:border-amber-500"
          >
            <span className="text-base font-extrabold">Pickup Later</span>
            <span className="mt-1 text-xs text-zinc-500">
              Schedule an advance pickup time &amp; get a pickup code &rarr;
            </span>
          </Link>

          <Link
            href="/reservations"
            className="flex flex-col justify-between rounded-2xl border border-zinc-300 bg-white p-5 text-zinc-900 shadow-xs transition hover:border-amber-500"
          >
            <span className="text-base font-extrabold">Book a Table</span>
            <span className="mt-1 text-xs text-zinc-500">
              Reserve dine-in seating for family or guests &rarr;
            </span>
          </Link>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Link
            href="/chat"
            className="rounded-xl bg-zinc-900 px-4 py-2 text-xs font-bold text-white hover:bg-zinc-800"
          >
            Open Urdu / English AI Chat Assistant &rarr;
          </Link>
        </div>
      </section>

      {/* Featured Deals */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-zinc-900">Featured Deals</h2>
            <p className="text-xs text-zinc-500">
              Tap any deal to customize main, drink, side &amp; spice level.
            </p>
          </div>
          <Link
            href="/menu"
            className="text-xs font-bold text-amber-700 hover:underline"
          >
            View Full Menu &rarr;
          </Link>
        </div>

        {menuLoading ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {[1, 2].map((n) => (
              <div
                key={n}
                className="h-36 animate-pulse rounded-2xl border border-zinc-200 bg-white p-5"
              />
            ))}
          </div>
        ) : menuError ? (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
            <p className="text-sm font-semibold text-red-800">
              Unable to load featured deals: {menuError}
            </p>
            <button
              type="button"
              onClick={refreshMenu}
              className="mt-3 rounded-xl bg-red-600 px-4 py-2 text-xs font-bold text-white hover:bg-red-700"
            >
              Retry
            </button>
          </div>
        ) : featuredDeals.length === 0 ? (
          <div className="rounded-2xl border border-zinc-200 bg-white p-6 text-center text-sm text-zinc-600">
            Explore our fresh karahis, biryanis, and BBQ platters on the{" "}
            <Link href="/menu" className="font-bold text-amber-700 underline">
              Menu page
            </Link>
            .
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            {featuredDeals.map((deal) => {
              const raw = deal as unknown as Record<string, unknown>;
              const soldOut = deal.available === false;
              return (
                <div
                  key={deal.id}
                  className="flex flex-col justify-between rounded-2xl border border-zinc-200 bg-white p-5 shadow-xs"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-base font-bold text-zinc-900">
                        {deal.name}
                      </h3>
                      <span className="rounded-lg bg-amber-100 px-2.5 py-1 text-xs font-extrabold text-amber-900">
                        Rs {deal.price.toLocaleString()}
                      </span>
                    </div>
                    {typeof raw.description === "string" && (
                      <p className="mt-1.5 text-xs text-zinc-600">
                        {raw.description}
                      </p>
                    )}
                  </div>
                  <div className="mt-4 flex items-center justify-between">
                    <span className="text-[11px] text-zinc-500">
                      {soldOut ? "Sold Out" : "Customizable slots"}
                    </span>
                    <Link
                      href="/menu"
                      className={`rounded-xl px-4 py-2 text-xs font-bold ${
                        soldOut
                          ? "pointer-events-none bg-zinc-200 text-zinc-500"
                          : "bg-amber-600 text-white hover:bg-amber-700"
                      }`}
                    >
                      {soldOut ? "Unavailable" : "Customize Deal"}
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}