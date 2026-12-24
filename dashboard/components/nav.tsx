"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "War Room", icon: "M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5z" },
  { href: "/campaign", label: "Campaign", icon: "M4 5h4v14H4zM10 5h4v9h-4zM16 5h4v6h-4z" },
  { href: "/chronicle", label: "Chronicle", icon: "M4 19V9M10 19V5M16 19v-7M22 19H2" },
  { href: "/sigils", label: "Sigils", icon: "M12 2l3 6 6 .9-4.5 4.3 1 6.3L12 16.6 6.5 19.5l1-6.3L3 8.9 9 8z" },
];

function useItem() {
  const path = usePathname();
  const item = (l: (typeof LINKS)[number], mobile = false) => {
    const active = l.href === "/" ? path === "/" : path.startsWith(l.href);
    return (
      <Link
        key={l.href}
        href={l.href}
        aria-current={active ? "page" : undefined}
        className={
          mobile
            ? `flex flex-1 flex-col items-center gap-1 py-2 text-[11px] ${active ? "text-violet" : "text-ash"}`
            : `notched-sm px-3 py-1.5 text-sm transition-colors ${active ? "bg-crypt-3 text-silver shadow-glow" : "text-ash hover:text-silver"}`
        }
      >
        {mobile && (
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
            <path d={l.icon} />
          </svg>
        )}
        {l.label}
      </Link>
    );
  };
  return item;
}

export function Nav() {
  const item = useItem();
  return <nav className="hidden items-center gap-1 md:flex" aria-label="Main">{LINKS.map((l) => item(l))}</nav>;
}

// Rendered outside the header: the header's backdrop blur would otherwise trap this fixed bar at the top.
export function MobileNav() {
  const item = useItem();
  return (
    <nav className="fixed inset-x-0 bottom-0 z-40 flex border-t border-edge bg-crypt/95 backdrop-blur md:hidden" aria-label="Main">
      {LINKS.map((l) => item(l, true))}
    </nav>
  );
}
