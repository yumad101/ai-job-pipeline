"use client";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import type { Filters } from "@/lib/filters";

type Props = { filters: Filters; runs: { id: string; label: string }[]; places: string[]; shown: number; total: number };

export function FilterBar({ filters, runs, places, shown, total }: Props) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [pending, start] = useTransition();
  const [loc, setLoc] = useState(filters.loc);

  const set = (key: keyof Filters, value: string) => {
    const next = new URLSearchParams(params.toString());
    if (value && !(key === "sort" && value === "fit")) next.set(key, value);
    else next.delete(key);
    start(() => router.replace(`${pathname}${next.size ? `?${next}` : ""}`, { scroll: false }));
  };

  // debounce the location box so each keystroke doesn't refetch
  useEffect(() => {
    if (loc === filters.loc) return;
    const t = setTimeout(() => set("loc", loc.trim()), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loc]);

  const field = "notched-sm h-9 border border-edge bg-abyss px-2.5 text-sm text-silver focus:border-violet";
  const chip = (value: Filters["fit"], label: string, tone: string) => (
    <button
      key={label}
      onClick={() => set("fit", filters.fit === value ? "" : value)}
      aria-pressed={filters.fit === value}
      className={`notched-sm h-9 border px-3 text-xs uppercase tracking-wider transition ${
        filters.fit === value ? tone : "border-edge text-ash hover:text-silver"
      }`}
    >
      {label}
    </button>
  );
  const active = Boolean(filters.run || filters.fit || filters.loc || filters.sort !== "fit");

  return (
    <div className={`notched sticky top-16 z-20 flex flex-wrap items-center gap-2 border border-edge bg-crypt/95 p-3 backdrop-blur transition ${pending ? "opacity-70" : ""}`}>
      <label className="sr-only" htmlFor="f-run">Run</label>
      <select id="f-run" className={`${field} min-w-0 max-w-full sm:max-w-80`} value={filters.run} onChange={(e) => set("run", e.target.value)}>
        <option value="">All runs</option>
        {runs.map((r) => <option key={r.id} value={r.id}>{r.label}</option>)}
      </select>
      <div className="flex gap-1" role="group" aria-label="Fit strength">
        {chip("strong", "Strong", "border-mako/50 bg-mako/10 text-mako")}
        {chip("good", "Good", "border-violet/50 bg-violet/10 text-violet")}
        {chip("stretch", "Stretch", "border-gold/50 bg-gold/10 text-gold")}
      </div>
      <label className="sr-only" htmlFor="f-loc">Location</label>
      <input id="f-loc" list="f-places" className={`${field} w-48`} placeholder="Location: SF, remote…" value={loc}
        onChange={(e) => setLoc(e.target.value)} />
      <datalist id="f-places">{places.map((p) => <option key={p} value={p} />)}</datalist>
      <label className="sr-only" htmlFor="f-sort">Sort</label>
      <select id="f-sort" className={field} value={filters.sort} onChange={(e) => set("sort", e.target.value)}>
        <option value="fit">Best fit first</option>
        <option value="newest">Newest first</option>
      </select>
      <span className="ml-auto text-xs text-ash">
        {shown} of {total}
        {active && (
          <button className="ml-3 text-violet hover:text-silver" onClick={() => { setLoc(""); start(() => router.replace(pathname, { scroll: false })); }}>
            Clear
          </button>
        )}
      </span>
    </div>
  );
}
