import type { Metadata } from "next";
import { Montserrat } from "next/font/google";
import "./globals.css";
import { DASTARKHWAN_ICON } from "@/components/BrandLogo";
import { CustomerShell } from "@/components/CustomerShell";

const montserrat = Montserrat({
  variable: "--font-montserrat",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
});

export const metadata: Metadata = {
  title: "Dastarkhwan AI — Urdu–English Smart Ordering",
  description:
    "Authentic Pakistani cuisine with English and Urdu voice & chat ordering.",
  icons: {
    icon: [{ url: DASTARKHWAN_ICON, type: "image/svg+xml" }],
    apple: [{ url: DASTARKHWAN_ICON, type: "image/svg+xml" }],
  },
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${montserrat.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col bg-canvas text-ink font-sans">
        <CustomerShell>{children}</CustomerShell>
      </body>
    </html>
  );
}