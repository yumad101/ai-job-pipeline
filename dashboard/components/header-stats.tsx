import { getData } from "@/lib/data";
import { summarize } from "@/lib/game";
import { ManualSprintButton } from "./manual-sprint-dialog";
import { SprintButton } from "./sprint-dialog";

export function HeaderStatsSkeleton() {
  return <div className="h-9 w-64 animate-pulse rounded bg-crypt-2" aria-hidden />;
}

export async function HeaderStats() {
  const data = await getData();
  if (!data.signedIn) return null;
  const s = summarize(data.jobs, data.events);
  const pct = Math.round(s.rank.progress * 100);
  return (
    <div className="flex items-center gap-3 md:gap-5">
      <div className="hidden min-w-48 sm:block">
        <div className="flex items-baseline justify-between gap-3 text-xs">
          <span className="text-engraved text-[11px] text-gold">{s.rank.title}</span>
          <span className="font-mono text-ash">
            {s.xp} XP{s.rank.next ? <span className="text-dim"> / {s.rank.next.xp}</span> : null}
          </span>
        </div>
        <div className="mt-1.5 h-1.5 overflow-hidden bg-crypt-3" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Progress to next rank">
          <div className="h-full bg-gradient-to-r from-violet-deep via-violet to-gold" style={{ width: `${pct}%` }} />
        </div>
      </div>
      <div className="flex items-center gap-1.5" title={`Streak: ${s.streak.current} day(s), best ${s.streak.best}`}>
        <svg viewBox="0 0 24 24" className={`h-5 w-5 ${s.streak.current ? "flame" : ""}`} aria-hidden>
          <path d="M12 2c1 4 5 5.5 5 10a5 5 0 0 1-10 0c0-2 1-3.5 2-4.5.3 1.6 1.2 2.6 2.3 2.8C10.8 7.6 11 4.6 12 2z"
            fill={s.streak.current ? "var(--color-ember)" : "var(--color-dim)"} />
        </svg>
        <span className="font-mono text-sm text-silver">{s.streak.current}</span>
      </div>
      <div className="hidden items-center gap-2 lg:flex" title={`Daily quest: apply to ${s.goal} today`}>
        <QuestRing done={s.today} goal={s.goal} />
        <span className="text-xs text-ash">today</span>
      </div>
      <div className="flex items-center gap-2">
        <ManualSprintButton />
        <SprintButton />
      </div>
    </div>
  );
}

export function QuestRing({ done, goal, size = 30 }: { done: number; goal: number; size?: number }) {
  const r = 12;
  const c = 2 * Math.PI * r;
  const p = Math.min(1, done / goal);
  return (
    <svg viewBox="0 0 30 30" width={size} height={size} role="img" aria-label={`${done} of ${goal} applications today`}>
      <circle cx="15" cy="15" r={r} fill="none" stroke="var(--color-crypt-3)" strokeWidth="3" />
      <circle cx="15" cy="15" r={r} fill="none" stroke={p >= 1 ? "var(--color-mako)" : "var(--color-violet)"} strokeWidth="3"
        strokeDasharray={`${c * p} ${c}`} strokeLinecap="round" transform="rotate(-90 15 15)" />
      <text x="15" y="18.5" textAnchor="middle" fontSize="9" fontFamily="var(--font-jbm)" fill="var(--color-silver)">{done}</text>
    </svg>
  );
}
