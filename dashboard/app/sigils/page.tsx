import { Suspense } from "react";
import { getData } from "@/lib/data";
import { RANKS, dayKey, summarize } from "@/lib/game";
import { daysAgo } from "@/lib/time";

export default function Sigils() {
  return (
    <div>
      <p className="text-engraved text-xs text-ash">Sigils</p>
      <h1 className="text-engraved mt-1 text-3xl text-silver">Rank &amp; Renown</h1>
      <Suspense fallback={<div className="mt-6 h-96 animate-pulse bg-crypt/60" />}>
        <Renown />
      </Suspense>
    </div>
  );
}

const shade = (n: number) =>
  n === 0 ? "bg-crypt-3" : n === 1 ? "bg-violet/35" : n <= 3 ? "bg-violet/65" : "bg-violet";

async function Renown() {
  const { jobs, events } = await getData();
  const s = summarize(jobs, events);
  const weeks = 12;
  const cells = Array.from({ length: weeks * 7 }, (_, i) => {
    const d = daysAgo(weeks * 7 - 1 - i);
    const k = dayKey(d);
    return { k, n: s.days.get(k) ?? 0 };
  });

  return (
    <div className="mt-6 grid items-start gap-6 lg:grid-cols-[1.1fr_1fr]">
      <section className="notched border border-edge bg-crypt/70 p-6">
        <div className="flex items-end justify-between">
          <div>
            <p className="text-engraved text-[11px] text-gold">Current rank</p>
            <p className="text-engraved mt-1 text-2xl text-silver">{s.rank.title}</p>
          </div>
          <p className="font-mono text-sm text-ash">{s.xp} XP</p>
        </div>
        <ol className="mt-6 space-y-2">
          {RANKS.map((r, i) => {
            const state = i < s.rank.index ? "past" : i === s.rank.index ? "now" : "ahead";
            return (
              <li key={r.title} className={`notched-sm flex items-center justify-between border px-4 py-2.5 ${
                state === "now" ? "border-gold/60 bg-gold/10 text-gold shadow-glow" : state === "past" ? "border-edge text-silver" : "border-edge/60 text-dim"}`}>
                <span className="text-engraved text-sm">{r.title}</span>
                <span className="font-mono text-xs">{r.xp} XP</span>
              </li>
            );
          })}
        </ol>
        <p className="mt-4 text-xs text-dim">
          XP: apply = 10 + fit ÷ 10 · interview +50 · offer +250 · skip or closed +1 · hold +0. Points follow each job&apos;s current status.
        </p>
        <form action="/auth/signout" method="post" className="mt-6">
          <button className="text-xs text-dim underline-offset-4 hover:text-ember hover:underline">Sign out</button>
        </form>
      </section>

      <div className="space-y-6">
        <section className="notched border border-edge bg-crypt/70 p-6">
          <div className="flex items-baseline justify-between">
            <h2 className="text-engraved text-sm text-silver">Streak</h2>
            <p className="font-mono text-xs text-ash">now {s.streak.current} · best {s.streak.best}</p>
          </div>
          <div className="mt-4 grid w-fit grid-flow-col grid-rows-7 auto-cols-[16px] gap-[3px]" role="img" aria-label={`Applications per day for the last ${weeks} weeks`}>
            {cells.map((c) => (
              <div key={c.k} title={`${c.k}: ${c.n} applied`} className={`h-4 w-4 rounded-[2px] ${shade(c.n)}`} />
            ))}
          </div>
          <div className="mt-3 flex items-center gap-2 text-[10px] text-dim">
            less {[0, 1, 2, 4].map((n) => <span key={n} className={`h-3 w-3 rounded-[2px] ${shade(n)}`} />)} more
          </div>
        </section>
        <section className="notched border border-edge bg-crypt/70 p-6">
          <h2 className="text-engraved text-sm text-silver">Sigils</h2>
          <ul className="mt-4 grid grid-cols-2 gap-3">
            {s.sigils.map((g) => (
              <li key={g.id} className={`notched-sm border p-3 ${g.earned ? "border-violet/60 bg-violet/10 shadow-glow" : "border-edge/70 opacity-60"}`}>
                <p className={`text-engraved text-xs ${g.earned ? "text-silver" : "text-ash"}`}>{g.earned ? "✦ " : "◇ "}{g.name}</p>
                <p className="mt-1 text-xs text-ash">{g.desc}</p>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
