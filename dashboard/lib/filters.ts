import { fitTier } from "./game";
import type { Job, Run } from "./types";

export type Filters = { run: string; fit: "" | "strong" | "good" | "stretch"; loc: string; sort: "fit" | "newest" };

type SP = Record<string, string | string[] | undefined>;
const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";

export function parseFilters(sp: SP): Filters {
  const fit = one(sp.fit);
  return {
    run: one(sp.run).slice(0, 80),
    fit: fit === "strong" || fit === "good" || fit === "stretch" ? fit : "",
    loc: one(sp.loc).slice(0, 60),
    sort: one(sp.sort) === "newest" ? "newest" : "fit",
  };
}

export const isFiltered = (f: Filters) => Boolean(f.run || f.fit || f.loc);

export function matches(j: Job, f: Filters): boolean {
  if (f.run && j.run_id !== f.run) return false;
  if (f.fit && fitTier(j.fit_score) !== f.fit) return false;
  if (f.loc) {
    const terms = f.loc.toLowerCase().split(",").map((t) => t.trim()).filter(Boolean);
    const loc = (j.location ?? "").toLowerCase();
    const ok = terms.some((t) => loc.includes(t) || (t === "remote" && Boolean(j.remote)));
    if (!ok) return false;
  }
  return true;
}

export function sortJobs(jobs: Job[], sort: Filters["sort"]): Job[] {
  return [...jobs].sort((a, b) =>
    sort === "newest"
      ? (b.first_seen_at ?? "").localeCompare(a.first_seen_at ?? "") || (b.fit_score ?? 0) - (a.fit_score ?? 0)
      : (b.fit_score ?? 0) - (a.fit_score ?? 0),
  );
}

const PT = { timeZone: "America/Los_Angeles" } as const;

/** Human label for a run, e.g. "Oct 27, 2:11 PM · sprint (backlog, max 3)" or "Manual sprint Nov 6 · 3:05 PM · 2 forged". */
export function runLabel(r: Pick<Run, "id" | "started_at" | "tailored" | "source_stats">): string {
  const d = new Date(r.started_at);
  const ok = !Number.isNaN(d.getTime());
  const day = ok ? d.toLocaleDateString("en-US", { month: "short", day: "numeric", ...PT }) : r.id;
  const time = ok ? d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", ...PT }) : "";
  const when = ok ? `${day}, ${time}` : r.id;
  const st = (r.source_stats?.settings ?? null) as { mode?: string; max?: number; min?: number; manual?: string } | null;
  if (st?.manual) return `Manual sprint ${day}${time ? ` · ${time}` : ""} · ${r.tailored} forged`;
  const note = (r.source_stats as { note?: string } | null)?.note;
  const kind = note ? "hand-made" : st && (st.mode !== "fresh" || st.min) ? `sprint (${st.mode}, max ${st.max}${st.min ? `, min ${st.min}` : ""})` : "regular run";
  return `${when} · ${kind} · ${r.tailored} forged`;
}

/** Distinct place names for the location suggestions (first segment before a comma). */
export function placeSuggestions(jobs: Job[]): string[] {
  const counts = new Map<string, number>();
  for (const j of jobs) {
    const first = (j.location ?? "").split(/[,/(|]/)[0].trim();
    if (first) counts.set(first, (counts.get(first) ?? 0) + 1);
    if (j.remote) counts.set("Remote", (counts.get("Remote") ?? 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 25).map(([k]) => k);
}
