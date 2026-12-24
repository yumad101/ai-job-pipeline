import Link from "next/link";
import { Suspense } from "react";
import { Bars, Stat } from "@/components/bars";
import { getData } from "@/lib/data";
import { appliedDays, dayKey } from "@/lib/game";
import { daysAgo } from "@/lib/time";

export default function Chronicle() {
  return (
    <div>
      <p className="text-engraved text-xs text-ash">Chronicle</p>
      <h1 className="text-engraved mt-1 text-3xl text-silver">The Record</h1>
      <Suspense fallback={<div className="mt-6 h-96 animate-pulse bg-crypt/60" />}>
        <Record />
      </Suspense>
    </div>
  );
}

async function Record() {
  const { jobs, events, runs } = await getData();
  const sent = jobs.filter((j) => ["applied", "interview", "offer", "rejected"].includes(j.status)).length;
  const interviews = jobs.filter((j) => j.status === "interview" || j.status === "offer").length;
  const offers = jobs.filter((j) => j.status === "offer").length;
  const forged = jobs.filter((j) => j.tailored).length;
  const scouted = runs.reduce((s, r) => s + (r.fetched ?? 0), 0);

  const days = appliedDays(events);
  const last28 = Array.from({ length: 28 }, (_, i) => {
    const d = daysAgo(27 - i);
    const k = dayKey(d);
    return { key: k, label: d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "America/Los_Angeles" }), value: days.get(k) ?? 0 };
  });

  const buckets = [40, 50, 60, 70, 80, 90].map((lo) => ({
    key: String(lo), label: `${lo}${lo === 90 ? "+" : `–${lo + 9}`}`,
    value: jobs.filter((j) => j.fit_score != null && j.fit_score >= lo && (lo === 90 || j.fit_score < lo + 10)).length,
  }));

  return (
    <div className="mt-6 space-y-8">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <Stat label="Scouted" value={scouted} sub={`${runs.length} runs`} />
        <Stat label="Forged" value={forged} sub="tailored resumes" />
        <Stat label="Sent" value={sent} sub="applications" />
        <Stat label="Summoned" value={interviews} sub="interviews" />
        <Stat label="Crowned" value={offers} sub="offers" />
        <Stat label="Response" value={sent ? `${Math.round((interviews / sent) * 100)}%` : "–"} sub="interviews ÷ sent" />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="notched border border-edge bg-crypt/70 p-5">
          <h2 className="text-engraved text-sm text-silver">Applications per day</h2>
          <p className="mb-4 text-xs text-dim">Last 28 days, Pacific time</p>
          <Bars data={last28} label="Applications per day, last 28 days" />
        </section>
        <section className="notched border border-edge bg-crypt/70 p-5">
          <h2 className="text-engraved text-sm text-silver">Fit of everything scored</h2>
          <p className="mb-4 text-xs text-dim">Jobs by fit score band</p>
          <Bars data={buckets} label="Scored jobs by fit band" />
        </section>
      </div>
      <section className="notched border border-edge bg-crypt/70 p-5">
        <h2 className="text-engraved text-sm text-silver">Recent runs</h2>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="text-xs text-ash">
              <tr className="border-b border-edge">
                <th className="py-2 font-normal">Run</th><th className="font-normal">Settings</th>
                <th className="text-right font-normal">Scouted</th><th className="text-right font-normal">New</th>
                <th className="text-right font-normal">Scored</th><th className="text-right font-normal">Forged</th>
              </tr>
            </thead>
            <tbody>
              {runs.slice(0, 20).map((r) => {
                const st = (r.source_stats?.settings ?? null) as { max?: number; min?: number; mode?: string } | null;
                return (
                  <tr key={r.id} className="border-b border-edge/50">
                    <td className="py-2 font-mono text-xs">
                      <Link href={`/?run=${encodeURIComponent(r.id)}`} className="text-silver underline decoration-edge-hi underline-offset-4 hover:text-violet">{r.id}</Link>
                    </td>
                    <td className="text-xs text-ash">{st ? `${st.mode} · max ${st.max} · min ${st.min}` : "morning"}</td>
                    <td className="text-right font-mono">{r.fetched}</td>
                    <td className="text-right font-mono">{r.deduped}</td>
                    <td className="text-right font-mono">{r.scored}</td>
                    <td className="text-right font-mono text-violet">{r.tailored}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
