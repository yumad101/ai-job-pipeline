import type { Metadata, Viewport } from "next";
import { Cinzel, Inter, JetBrains_Mono } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";
import { HeaderStats, HeaderStatsSkeleton } from "@/components/header-stats";
import { MobileNav, Nav } from "@/components/nav";
import { ToastHost } from "@/components/toast";
import { DEMO_SAMPLE } from "@/lib/demo";
import "./globals.css";

const cinzel = Cinzel({ subsets: ["latin"], weight: ["500", "700"], variable: "--font-cinzel" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const jbm = JetBrains_Mono({ subsets: ["latin"], weight: ["400", "600"], variable: "--font-jbm" });

export const metadata: Metadata = {
  title: "Job Quest",
  description: "A daily job hunt: tailored resumes, fit scores and the grind, made visible.",
};

export const viewport: Viewport = { themeColor: "#05060a" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${cinzel.variable} ${inter.variable} ${jbm.variable}`}>
      <body>
        <div className="relative mx-auto flex min-h-dvh max-w-[1400px] flex-col px-4 pb-24 md:px-8 md:pb-10">
          <header className="sticky top-0 z-30 -mx-4 border-b border-edge/70 bg-abyss/85 px-4 backdrop-blur md:-mx-8 md:px-8">
            <div className="flex h-16 items-center gap-6">
              <Link href="/" className="flex items-center gap-2.5">
                <svg viewBox="0 0 64 64" className="h-7 w-7" aria-hidden>
                  <path d="M32 6 L38 26 L58 32 L38 38 L32 58 L26 38 L6 32 L26 26 Z" fill="none" stroke="var(--color-violet)" strokeWidth="3" />
                  <circle cx="32" cy="32" r="5" fill="var(--color-mako)" />
                </svg>
                <span className="text-engraved text-lg text-silver">Job Quest</span>
              </Link>
              {DEMO_SAMPLE && (
                <span className="rounded border border-gold/50 bg-gold/10 px-2 py-0.5 text-[11px] uppercase tracking-wider text-gold">Demo data</span>
              )}
              <Nav />
              <div className="ml-auto">
                <Suspense fallback={<HeaderStatsSkeleton />}>
                  <HeaderStats />
                </Suspense>
              </div>
            </div>
          </header>
          <main className="flex-1 pt-6">{children}</main>
          <ToastHost />
          <MobileNav />
        </div>
      </body>
    </html>
  );
}
