"use client";

import { useState } from "react";
import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";

function pickDishImage(name: string, category?: string): string {
  const key = `${name} ${category || ""}`.toLowerCase();
  if (key.includes("biryani")) return "/images/biryani.jpg";
  if (key.includes("kebab") || key.includes("bbq") || key.includes("tikka")) {
    return "/images/kebab.jpg";
  }
  if (key.includes("naan") || key.includes("roti") || key.includes("bread")) {
    return "/images/naan.jpg";
  }
  return "/images/karahi.jpg";
}

function DealThumb({ name, category }: { name: string; category?: string }) {
  const [failed, setFailed] = useState(false);
  const src = pickDishImage(name, category);

  if (failed) {
    return (
      <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-2xl bg-linear-to-br from-[#F4DFC8] to-[#E6B892] font-serif text-xl font-bold text-[#9A3412]">
        د
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={name}
      onError={() => setFailed(true)}
      className="h-24 w-24 shrink-0 rounded-2xl object-cover"
    />
  );
}

export default function HomePage() {
  const { menu, menuLoading, menuError, refreshMenu } = useCustomer();
  const [heroImgFailed, setHeroImgFailed] = useState(false);

  const featuredDeals = menu.filter((item) => {
    const raw = item as unknown as Record<string, unknown>;
    return (
      item.type === "deal" ||
      Boolean(raw.is_deal) ||
      item.category?.toLowerCase().includes("deal") ||
      item.name.toLowerCase().includes("deal")
    );
  });

  return (
    <div className="mx-auto max-w-6xl space-y-12 pb-6">
      {/* Editorial Hero */}
      <section className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#EAE2D6] bg-white px-3.5 py-1.5 text-[11px] font-bold tracking-wider uppercase text-[#6B6258] shadow-2xs">
            <span className="h-2 w-2 rounded-full bg-[#0F5132]" />
            <span>Lahore · Open Today 12 PM – 12 AM</span>
          </div>

          <h1 className="font-serif text-4xl font-bold leading-[1.1] tracking-tight text-[#1C1917] sm:text-5xl lg:text-[54px]">
            A table full of Pakistani warmth.
          </h1>

          <p className="max-w-xl text-sm leading-relaxed text-[#6B6258] sm:text-base">
            Big-hearted classics, slow-cooked with care. Order in English or
            Urdu, with your own AI dining companion.
          </p>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded-full border border-[#EAE2D6] bg-white px-3.5 py-1.5 text-xs font-semibold text-[#0F5132]">
              100% Halal
            </span>
            <span className="rounded-full border border-[#EAE2D6] bg-white px-3.5 py-1.5 text-xs font-medium text-[#6B6258]">
              English voice / chat + اردو
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href="/menu"
              className="inline-flex items-center gap-2 rounded-full bg-[#C2410C] px-6 py-3 text-xs font-bold text-white shadow-sm transition-colors hover:bg-[#9A3412]"
            >
              <span>Start an order</span>
              <span aria-hidden>&rarr;</span>
            </Link>

            <Link
              href="/chat"
              className="inline-flex items-center gap-2 rounded-full bg-[#1C1917] px-6 py-3 text-xs font-bold text-white shadow-sm transition-colors hover:bg-[#332E2A]"
            >
              <span>Talk or Chat with AI</span>
            </Link>
          </div>
        </div>

        {/* Right Showcase Image */}
        <div className="relative lg:col-span-5">
          <div className="relative overflow-hidden rounded-3xl border border-[#EAE2D6] bg-linear-to-br from-[#3B1E12] via-[#7C2D12] to-[#C2410C] shadow-md">
            {!heroImgFailed ? (
              <img
                src="/images/karahi.jpg"
                alt="Signature Pakistani Chicken Karahi"
                onError={() => setHeroImgFailed(true)}
                className="h-72 w-full object-cover sm:h-88"
              />
            ) : (
              <div className="flex h-72 flex-col items-center justify-center p-8 text-center text-white sm:h-88">
                <span className="font-serif text-5xl font-bold opacity-90">
                  دسترخوان
                </span>
                <p className="mt-2 text-xs tracking-widest uppercase text-amber-100/80">
                  Signature Karahi · Biryani · Charcoal BBQ
                </p>
              </div>
            )}

            <div className="absolute bottom-4 left-4 right-4 rounded-full bg-white/95 px-4 py-2.5 text-xs font-semibold text-[#1C1917] shadow-sm backdrop-blur-xs">
              <span className="text-[#C2410C]">✦</span> The Karahi, our way
            </div>
          </div>
        </div>
      </section>

      {/* Your Table, Your Way */}
      <section className="space-y-5">
        <div>
          <p className="text-[11px] font-bold tracking-widest uppercase text-[#C2410C]">
            A good meal starts here
          </p>
          <h2 className="mt-1 font-serif text-3xl font-bold text-[#1C1917]">
            Your table, your way
          </h2>
          <p className="mt-1 text-sm text-[#6B6258]">
            Choose a moment. We&apos;ll take care of the rest.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Link
            href="/menu"
            className="group flex flex-col justify-between rounded-3xl bg-[#C2410C] p-6 text-white shadow-sm transition-colors hover:bg-[#9A3412]"
          >
            <div className="flex items-center justify-between">
              <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-white/15">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 7h12l-1 13H7L6 7zm3-3a3 3 0 016 0v3H9V4z" />
                </svg>
              </span>
              <span className="text-base transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <h3 className="font-serif text-xl font-bold">Order Now</h3>
              <p className="mt-1 text-xs text-orange-100">
                Fresh from the kitchen, right when you are.
              </p>
            </div>
          </Link>

          <Link
            href="/checkout?mode=pickup"
            className="group flex flex-col justify-between rounded-3xl border border-[#EAE2D6] bg-white p-6 text-[#1C1917] shadow-2xs transition-colors hover:border-[#C2410C]"
          >
            <div className="flex items-center justify-between">
              <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#FAF2EA] text-[#C2410C]">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <circle cx="12" cy="12" r="9" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 7v5l3 2" />
                </svg>
              </span>
              <span className="text-base text-[#6B6258] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <h3 className="font-serif text-xl font-bold">Pickup Later</h3>
              <p className="mt-1 text-xs text-[#6B6258]">
                Choose a time that works for you &amp; get a pickup code.
              </p>
            </div>
          </Link>

          <Link
            href="/reservations"
            className="group flex flex-col justify-between rounded-3xl border border-[#EAE2D6] bg-white p-6 text-[#1C1917] shadow-2xs transition-colors hover:border-[#C2410C]"
          >
            <div className="flex items-center justify-between">
              <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#FAF2EA] text-[#C2410C]">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 3v3m8-3v3M4 9h16M5 5h14a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V6a1 1 0 011-1z" />
                </svg>
              </span>
              <span className="text-base text-[#6B6258] transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <h3 className="font-serif text-xl font-bold">Book a Table</h3>
              <p className="mt-1 text-xs text-[#6B6258]">
                Save a seat for the people you love.
              </p>
            </div>
          </Link>
        </div>
      </section>

      {/* Featured Deals */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[11px] font-bold tracking-widest uppercase text-[#C2410C]">
              Made for sharing
            </p>
            <h2 className="mt-1 font-serif text-3xl font-bold text-[#1C1917]">
              Featured deals
            </h2>
          </div>

          <Link
            href="/menu"
            className="rounded-full border border-[#EAE2D6] bg-white px-4 py-2 text-xs font-bold text-[#1C1917] transition-colors hover:border-[#C2410C] hover:text-[#C2410C]"
          >
            View all deals &rarr;
          </Link>
        </div>

        {menuLoading ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-32 animate-pulse rounded-3xl border border-[#EAE2D6] bg-white p-4"
              />
            ))}
          </div>
        ) : menuError ? (
          <div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-center">
            <p className="text-sm font-semibold text-red-800">
              Unable to load featured deals: {menuError}
            </p>
            <button
              type="button"
              onClick={refreshMenu}
              className="mt-3 rounded-full bg-red-600 px-5 py-2 text-xs font-bold text-white hover:bg-red-700"
            >
              Retry
            </button>
          </div>
        ) : featuredDeals.length === 0 ? (
          <div className="rounded-3xl border border-[#EAE2D6] bg-white p-6 text-center text-sm text-[#6B6258]">
            Explore our fresh karahis, biryanis, and BBQ platters on the{" "}
            <Link href="/menu" className="font-bold text-[#C2410C] underline">
              Menu page
            </Link>
            .
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {featuredDeals.map((deal) => {
              const raw = deal as unknown as Record<string, unknown>;
              const soldOut = deal.available === false;
              const desc =
                typeof raw.description === "string"
                  ? raw.description
                  : "Customizable main, drink, side & spice level";

              return (
                <div
                  key={deal.id}
                  className="flex items-center gap-4 rounded-3xl border border-[#EAE2D6] bg-white p-4 shadow-2xs transition-colors hover:border-[#D9CBB9]"
                >
                  <DealThumb name={deal.name} category={deal.category} />

                  <div className="flex min-w-0 flex-1 flex-col justify-between self-stretch">
                    <div>
                      <p className="text-[10px] font-bold tracking-wider uppercase text-[#C2410C]">
                        Chef&apos;s Pick
                      </p>
                      <h3 className="truncate font-serif text-base font-bold text-[#1C1917]">
                        {deal.name}
                      </h3>
                      <p className="mt-0.5 line-clamp-1 text-xs text-[#6B6258]">
                        {desc}
                      </p>
                    </div>

                    <div className="mt-3 flex items-center justify-between gap-2">
                      <span className="text-sm font-extrabold tabular-nums text-[#1C1917]">
                        Rs {deal.price.toLocaleString()}
                      </span>
                      <Link
                        href="/menu"
                        className={`rounded-full px-3.5 py-1.5 text-[11px] font-bold transition-colors ${
                          soldOut
                            ? "pointer-events-none bg-[#EAE2D6] text-[#8C8277]"
                            : "bg-[#C2410C] text-white hover:bg-[#9A3412]"
                        }`}
                      >
                        {soldOut ? "Sold Out" : "Customize Deal"}
                      </Link>
                    </div>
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