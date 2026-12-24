// XP, ranks, streaks, daily quest and sigils. XP is derived from each job's *current* status (so toggling a
// status can't farm points); streaks and "today" counts come from the status-change event history.
import type { Job, JobEvent } from "./types";

export const TZ = "America/Los_Angeles";
export const DAILY_GOAL = 5;

export const RANKS = [
  { xp: 0, title: "Wanderer" },
  { xp: 100, title: "Initiate" },
  { xp: 300, title: "Shadowblade" },
  { xp: 700, title: "Knight of the Order" },
  { xp: 1500, title: "Dark Knight" },
  { xp: 3000, title: "Warlord" },
  { xp: 6000, title: "One-Winged Angel" },
];

export const dayKey = (iso: string | Date) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: TZ }).format(typeof iso === "string" ? new Date(iso) : iso);

export function applyXp(fit: number | null) {
  return 10 + Math.floor((fit ?? 0) / 10);
}

export function jobXp(j: Job): number {
  const base = applyXp(j.fit_score);
  switch (j.status) {
    case "applied":
    case "rejected":
      return base;
    case "interview":
      return base + 50;
    case "offer":
      return base + 250;
    case "skipped":
    case "closed":
      return 1;
    default:
      return 0;
  }
}

export function rankFor(xp: number) {
  let i = 0;
  while (i + 1 < RANKS.length && xp >= RANKS[i + 1].xp) i++;
  const cur = RANKS[i];
  const next = RANKS[i + 1];
  const progress = next ? (xp - cur.xp) / (next.xp - cur.xp) : 1;
  return { index: i, title: cur.title, floor: cur.xp, next: next ?? null, progress };
}

/** First "applied" event per job, as day keys (PT). */
export function appliedDays(events: JobEvent[]): Map<string, number> {
  const seen = new Set<string>();
  const days = new Map<string, number>();
  for (const e of events) {
    if (e.event !== "applied" || seen.has(e.job_id)) continue;
    seen.add(e.job_id);
    const k = dayKey(e.at);
    days.set(k, (days.get(k) ?? 0) + 1);
  }
  return days;
}

export function streak(days: Map<string, number>, now = new Date()): { current: number; best: number; activeToday: boolean } {
  const key = (d: Date) => dayKey(d);
  const back = (d: Date, n: number) => new Date(d.getTime() - n * 864e5);
  const activeToday = days.has(key(now));
  let current = 0;
  let cursor = activeToday ? now : back(now, 1);
  while (days.has(key(cursor))) {
    current++;
    cursor = back(cursor, 1);
  }
  const sorted = [...days.keys()].sort();
  let best = 0;
  let run = 0;
  let prev: string | null = null;
  for (const k of sorted) {
    const isNext = prev && dayKey(new Date(new Date(prev + "T12:00:00Z").getTime() + 864e5)) === k;
    run = isNext ? run + 1 : 1;
    best = Math.max(best, run);
    prev = k;
  }
  return { current, best: Math.max(best, current), activeToday };
}

export type Sigil = { id: string; name: string; desc: string; earned: boolean };

export function sigils(jobs: Job[], events: JobEvent[], days: Map<string, number>, best: number): Sigil[] {
  const applied = jobs.filter((j) => ["applied", "interview", "offer", "rejected"].includes(j.status));
  const weekAgo = Date.now() - 7 * 864e5;
  const fitById = new Map(jobs.map((j) => [j.id, j.fit_score ?? 0]));
  const strongThisWeek = new Set(
    events.filter((e) => e.event === "applied" && new Date(e.at).getTime() >= weekAgo && (fitById.get(e.job_id) ?? 0) >= 85)
      .map((e) => e.job_id),
  ).size;
  return [
    { id: "first", name: "First Blood", desc: "Send your first application", earned: applied.length >= 1 },
    { id: "five", name: "Five in a Night", desc: "Apply to 5 roles in one day", earned: [...days.values()].some((n) => n >= 5) },
    { id: "sharp", name: "Sharpshooter", desc: "3 strong-fit (85+) applications in a week", earned: strongThisWeek >= 3 },
    { id: "relentless", name: "Relentless", desc: "Hold a 7-day streak", earned: best >= 7 },
    { id: "summoned", name: "Summoned", desc: "Land your first interview", earned: jobs.some((j) => j.status === "interview" || j.status === "offer") },
    { id: "crowned", name: "Crowned", desc: "Receive an offer", earned: jobs.some((j) => j.status === "offer") },
    { id: "fifty", name: "Legion", desc: "50 applications sent", earned: applied.length >= 50 },
  ];
}

export function summarize(jobs: Job[], events: JobEvent[]) {
  const xp = jobs.reduce((s, j) => s + jobXp(j), 0);
  const days = appliedDays(events);
  const st = streak(days);
  const today = days.get(dayKey(new Date())) ?? 0;
  return { xp, rank: rankFor(xp), days, streak: st, today, goal: DAILY_GOAL, sigils: sigils(jobs, events, days, st.best) };
}

export function fitTier(fit: number | null): "strong" | "good" | "stretch" | "weak" {
  const f = fit ?? 0;
  return f >= 85 ? "strong" : f >= 70 ? "good" : f >= 50 ? "stretch" : "weak";
}
