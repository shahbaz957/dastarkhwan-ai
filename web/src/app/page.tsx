"use client";

import { useState } from "react";
import Link from "next/link";
import { useCustomer } from "@/context/CustomerContext";
import {
  Alert,
  ButtonLink,
  CardTitle,
  Eyebrow,
  IconBox,
  Muted,
  PageTitle,
  SectionHeader,
  Skeleton,
} from "@/components/ui";
import { cn } from "@/lib/cn";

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
      <div className="flex h-24 w-24 shrink-0 items-center justify-center rounded-md bg-linear-to-br from-brand-soft to-warn-border text-xl font-bold text-terracotta-dark">
        د
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={name}
      onError={() => setFailed(true)}
      className="h-24 w-24 shrink-0 rounded-md object-cover"
    />
  );
}

const actionCardClass =
  "group flex flex-col justify-between rounded-md border border-border-warm bg-surface p-6 text-ink shadow-2xs transition-colors hover:border-border-hover hover:shadow-sm";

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
      <section className="grid grid-cols-1 items-center gap-8 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-7">
          <span className="inline-flex items-center gap-2 rounded-md border border-border-warm bg-surface px-3.5 py-1.5 text-caption font-bold tracking-wider uppercase text-ink-muted shadow-2xs">
            <span className="h-2 w-2 rounded-full bg-emerald-brand" />
            Lahore · Open Today 12 PM – 12 AM
          </span>

          <PageTitle className="lg:text-[54px]">
            A table full of Pakistani warmth.
          </PageTitle>

          <Muted className="max-w-xl text-base leading-relaxed">
            Big-hearted classics, slow-cooked with care. Order in English or
            Urdu, with your own AI dining companion.
          </Muted>

          <div className="flex flex-wrap items-center gap-2.5">
            <span className="rounded-md border border-emerald-brand/25 bg-success-soft px-3.5 py-1.5 text-xs font-semibold text-emerald-brand">
              100% Halal
            </span>
            <span className="rounded-md border border-border-warm bg-surface px-3.5 py-1.5 text-xs font-medium text-ink-muted">
              English voice / chat + اردو
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <ButtonLink href="/menu" size="lg">
              <span>Start an order</span>
              <span aria-hidden>&rarr;</span>
            </ButtonLink>
            <ButtonLink href="/chat" variant="agent" size="lg">
              Talk or Chat with AI
            </ButtonLink>
          </div>
        </div>

        <div className="relative lg:col-span-5">
          <div className="relative overflow-hidden rounded-md border border-border-warm bg-ink shadow-md">
            {!heroImgFailed ? (
              <img
                src="/images/karahi.jpg"
                alt="Signature Pakistani Chicken Karahi"
                onError={() => setHeroImgFailed(true)}
                className="h-72 w-full object-cover sm:h-88"
              />
            ) : (
              <div className="flex h-72 flex-col items-center justify-center p-8 text-center text-white sm:h-88">
                <span className="text-5xl font-bold opacity-90">دسترخوان</span>
                <p className="mt-2 text-xs tracking-widest uppercase text-brand-soft/90">
                  Signature Karahi · Biryani · Charcoal BBQ
                </p>
              </div>
            )}

            <div className="absolute bottom-4 left-4 right-4 rounded-md bg-surface/95 px-4 py-2.5 text-xs font-semibold text-ink shadow-sm backdrop-blur-xs">
              <span className="text-terracotta">✦</span> The Karahi, our way
            </div>
          </div>
        </div>
      </section>

      <section className="space-y-5">
        <SectionHeader
          eyebrow="A good meal starts here"
          title="Your table, your way"
          description="Choose a moment. We'll take care of the rest."
        />

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Link href="/menu" className={actionCardClass}>
            <div className="flex items-center justify-between">
              <IconBox tone="brand">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 7h12l-1 13H7L6 7zm3-3a3 3 0 016 0v3H9V4z" />
                </svg>
              </IconBox>
              <span className="text-base text-terracotta transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <CardTitle>Order Now</CardTitle>
              <Muted className="mt-1 text-xs">
                Fresh from the kitchen, right when you are.
              </Muted>
              <span className="mt-4 inline-flex rounded-md bg-terracotta px-4 py-2 text-xs font-bold text-white">
                Browse menu
              </span>
            </div>
          </Link>

          <Link href="/checkout?mode=pickup" className={actionCardClass}>
            <div className="flex items-center justify-between">
              <IconBox tone="brand">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <circle cx="12" cy="12" r="9" />
                  <path strokeLinecap="round" strokeLinejoin="round" d="M12 7v5l3 2" />
                </svg>
              </IconBox>
              <span className="text-base text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <CardTitle>Pickup Later</CardTitle>
              <Muted className="mt-1 text-xs">
                Choose a time that works for you &amp; get a pickup code.
              </Muted>
            </div>
          </Link>

          <Link href="/reservations" className={actionCardClass}>
            <div className="flex items-center justify-between">
              <IconBox tone="brand">
                <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M8 3v3m8-3v3M4 9h16M5 5h14a1 1 0 011 1v14a1 1 0 01-1 1H5a1 1 0 01-1-1V6a1 1 0 011-1z" />
                </svg>
              </IconBox>
              <span className="text-base text-ink-muted transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">
                ↗
              </span>
            </div>
            <div className="mt-8">
              <CardTitle>Book a Table</CardTitle>
              <Muted className="mt-1 text-xs">
                Save a seat for the people you love.
              </Muted>
            </div>
          </Link>
        </div>
      </section>

      <section className="space-y-5">
        <SectionHeader
          eyebrow="Made for sharing"
          title="Featured deals"
          action={
            <ButtonLink href="/menu" variant="outline" size="sm">
              View all deals &rarr;
            </ButtonLink>
          }
        />

        {menuLoading ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="customer-card h-32 animate-pulse p-4"
              >
                <Skeleton className="h-full w-full" />
              </div>
            ))}
          </div>
        ) : menuError ? (
          <Alert
            tone="error"
            title="Unable to load featured deals"
            onRetry={refreshMenu}
          >
            {menuError}
          </Alert>
        ) : featuredDeals.length === 0 ? (
          <div className="customer-card p-6 text-center text-sm text-ink-muted">
            Explore our fresh karahis, biryanis, and BBQ platters on the{" "}
            <Link href="/menu" className="font-bold text-terracotta underline">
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
                  className="customer-card flex items-center gap-4 p-4 transition-colors hover:border-border-hover"
                >
                  <DealThumb name={deal.name} category={deal.category} />

                  <div className="flex min-w-0 flex-1 flex-col justify-between self-stretch">
                    <div>
                      <Eyebrow className="text-micro">Chef&apos;s Pick</Eyebrow>
                      <CardTitle className="truncate text-base">
                        {deal.name}
                      </CardTitle>
                      <Muted className="mt-0.5 line-clamp-1 text-xs">
                        {desc}
                      </Muted>
                    </div>

                    <div className="mt-3 flex items-center justify-between gap-2">
                      <span className="text-sm font-extrabold tabular-nums text-ink">
                        Rs {deal.price.toLocaleString()}
                      </span>
                      <ButtonLink
                        href="/menu"
                        size="sm"
                        className={cn(
                          "text-[11px]",
                          soldOut &&
                            "pointer-events-none bg-border-warm text-ink-faint hover:bg-border-warm"
                        )}
                        variant={soldOut ? "secondary" : "primary"}
                      >
                        {soldOut ? "Sold Out" : "Customize Deal"}
                      </ButtonLink>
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