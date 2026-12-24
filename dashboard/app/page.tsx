import { Suspense } from "react";
import { FilterBar } from "@/components/filter-bar";
import { QuestRing } from "@/components/header-stats";
import { HeldRow, JobCard, PreyRow } from "@/components/job-card";
import { getData } from "@/lib/data";
import { summarize } from "@/lib/game";
import { ago } from "@/lib/format";
import { isFiltered, matches, parseFilters, placeSuggestions, runLabel, sortJobs } from "@/lib/filters";
import { nowMs } from "@/lib/time";

type SP = Record<string, string | string[] | undefined>;

export default function WarRoom({ searchParams }: { searchParams: Promise<SP> }) {
  return (
    <Suspense fallback={<div className="h-64 animate-pulse bg-crypt/60" />}>
      <WarRoomContent searchParams={searchParams} />
    </Suspense>
  );
}

async function WarRoomContent({ searchParams }: { searchParams: Promise<SP> }) {
  const [data, sp] = await Promise.all([getData(), searchParams]);
  const f = parseFilters(sp);
  const s = summarize(data.jobs, data.events);
  const waiting = data.jobs.filter((j) => j.tailored && j.status === "queued");
  const quarry = sortJobs(waiting.filter((j) => matches(j, f)), f.sort);
  const week = nowMs() - 7 * 864e5;
  const prey = sortJobs(
    data.jobs.filter((j) => !j.tailored && j.status === "new" && (j.fit_score ?? 0) >= 50 && matches(j, f)
      && (f.run || new Date(j.first_seen_at).getTime() >= week)),
    f.sort,
  ).slice(0, 30);
  const runIds = new Set(waiting.map((j) => j.run_id).concat(data.jobs.filter((j) => j.tailored).map((j) => j.run_id)));
  const runOptions = data.runs.filter((r) => runIds.has(r.id)).map((r) => ({ id: r.id, label: runLabel(r) }));
  if (f.run && !runOptions.some((r) => r.id === f.run)) runOptions.unshift({ id: f.run, label: f.run });
  const last = data.runs[0];
  // On hold: oldest hold first; age comes from the latest 'hold' event (the status trigger logs one per change).
  const heldAt = new Map<string, string>();
  for (const e of data.events) if (e.event === "hold") heldAt.set(e.job_id, e.at);
  const held = data.jobs.filter((j) => j.status === "hold" && matches(j, f))
    .sort((a, b) => (heldAt.get(a.id) ?? "").localeCompare(heldAt.get(b.id) ?? ""));
  const heldDays = (id: string) => {
    const at = heldAt.get(id);
    return at ? Math.max(0, Math.floor((nowMs() - new Date(at).getTime()) / 864e5)) : null;
  };

  return (
    <div className="space-y-10">
      {data.demo && (
        <p className="notched-sm border border-gold/40 bg-gold/10 px-3 py-2 text-xs text-gold">
          {data.demoSample
            ? "Demo data: invented jobs for a made-up sample profile (Alex Rivera). Actions are kept in memory only."
            : "Local preview: reading the repo's run files; actions are kept in memory only."}
        </p>
      )}
      <section className="grid gap-4 md:grid-cols-[1fr_auto] md:items-end">
        <div>
          <p className="text-engraved text-xs text-ash">War Room</p>
          <h1 className="text-engraved mt-1 text-3xl text-silver md:text-4xl">Today&apos;s Quarry</h1>
          <p className="mt-2 text-sm text-ash">
            {quarry.length} tailored resume{quarry.length === 1 ? "" : "s"} waiting
            {held.length ? <> · {held.length} on hold</> : null}
            {last ? <> · last run {ago(last.finished_at ?? last.started_at)}: {last.tailored} forged, {last.fetched} scouted</> : null}
          </p>
        </div>
        <div className="notched flex items-center gap-4 border border-edge bg-crypt/80 px-5 py-3">
          <QuestRing done={s.today} goal={s.goal} size={46} />
          <div>
            <p className="text-engraved text-[11px] text-gold">Daily quest</p>
            <p className="text-sm text-silver">
              {s.today >= s.goal ? "Complete. The hunt rests." : `Apply to ${s.goal - s.today} more today`}
            </p>
          </div>
        </div>
      </section>

      <FilterBar filters={f} runs={runOptions} places={placeSuggestions(waiting)} shown={quarry.length} total={waiting.length} />

      {quarry.length ? (
        <section className="grid items-start gap-4 xl:grid-cols-2">
          {quarry.map((j) => <JobCard key={j.id} job={j} />)}
        </section>
      ) : (
        <section className="notched border border-edge bg-crypt/70 p-10 text-center">
          <p className="text-engraved text-silver">{isFiltered(f) ? "Nothing matches these filters" : "The board is clear"}</p>
          <p className="mt-2 text-sm text-ash">
            {isFiltered(f) ? "Loosen a filter or clear them." : "Every tailored resume has been used or set aside. Summon a sprint for more."}
          </p>
        </section>
      )}

      {held.length > 0 && (
        <section>
          <div className="flex items-baseline justify-between">
            <h2 className="text-engraved text-lg text-gold">On Hold</h2>
            <p className="text-xs text-ash">Waiting on a referral or follow-up · oldest first</p>
          </div>
          <div className="rune-rule mt-3" />
          <ul>{held.map((j) => <HeldRow key={j.id} job={j} days={heldDays(j.id)} />)}</ul>
        </section>
      )}

      {prey.length > 0 && (
        <section>
          <div className="flex items-baseline justify-between">
            <h2 className="text-engraved text-lg text-silver">Lesser Prey</h2>
            <p className="text-xs text-ash">Scored, not tailored · {f.run ? "this run" : "last 7 days"} · fit 50+</p>
          </div>
          <div className="rune-rule mt-3" />
          <ul>{prey.map((j) => <PreyRow key={j.id} job={j} />)}</ul>
        </section>
      )}
    </div>
  );
}
