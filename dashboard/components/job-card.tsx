"use client";
import { useState, useTransition, type KeyboardEvent } from "react";
import { setStatus } from "@/app/actions";
import { applyXp } from "@/lib/game";
import { ago, fileUrl, pay } from "@/lib/format";
import type { ApplyInfo, Job, JobStatus } from "@/lib/types";
import { FitGauge, TierPill } from "./fit-gauge";
import { toast } from "./toast";

export function useStatus(job: Pick<Job, "id" | "fit_score">) {
  const [pending, start] = useTransition();
  const set = (status: JobStatus, msg?: string, note?: string, apply?: ApplyInfo) =>
    start(async () => {
      const r = await setStatus(job.id, status, note, apply);
      if (!r.ok) toast(r.message ?? "Could not update", "error");
      else if (msg) toast(msg, status === "applied" ? "xp" : "info");
    });
  return { pending, set };
}

/** "Closed" = the posting closed before the owner applied; "Skip" = they passed on it. */
export const CLOSED_HINT = "Posting closed before I applied";

const HOLD_REASONS = ["Waiting for referral", "Following up", "Other"] as const;

/** Inline hold form: a preset reason plus an optional note (e.g. who the referral is from). */
export function HoldPanel({ onConfirm, onCancel }: { onConfirm: (note: string) => void; onCancel: () => void }) {
  const [reason, setReason] = useState<(typeof HOLD_REASONS)[number]>(HOLD_REASONS[0]);
  const [detail, setDetail] = useState("");
  const submit = () => {
    const d = detail.trim();
    onConfirm(reason === "Other" ? d || "On hold" : d ? `${reason}: ${d}` : reason);
  };
  return (
    <div className="mt-3 w-full border-t border-edge pt-3">
      <p className="text-engraved text-[10px] text-gold">Hold this quarry</p>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {HOLD_REASONS.map((r) => (
          <button key={r} type="button" onClick={() => setReason(r)} aria-pressed={reason === r}
            className={`notched-sm border px-2.5 py-1 text-xs ${reason === r ? "border-gold/70 bg-gold/10 text-gold" : "border-edge text-ash hover:text-silver"}`}>
            {r}
          </button>
        ))}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <input value={detail} onChange={(e) => setDetail(e.target.value)} maxLength={160}
          onKeyDown={(e) => { if (e.key === "Enter") submit(); if (e.key === "Escape") onCancel(); }}
          placeholder={reason === "Waiting for referral" ? "Who? (optional)" : "Note (optional)"}
          aria-label="Hold note"
          className="min-w-0 flex-1 border border-edge bg-abyss/60 px-2.5 py-1.5 text-sm text-silver placeholder:text-dim focus:border-gold/60 focus:outline-none" />
        <button type="button" onClick={submit} className="notched-sm bg-gold/15 px-3 py-1.5 text-sm text-gold hover:bg-gold/25">Hold</button>
        <button type="button" onClick={onCancel} className="px-2 py-1.5 text-sm text-dim hover:text-silver">Cancel</button>
      </div>
    </div>
  );
}

/** "Waiting for referral: Jordan" → "Jordan" (prefills the Apply form's referral field). */
export function referralFromHold(note: string | null): string {
  return note?.match(/^Waiting for referral:\s*(.+)$/)?.[1]?.trim() ?? "";
}

/** Inline form after Apply opens the posting: optional referral + notes for the application sheet.
 * Nothing is marked applied until "Log it". */
export function ApplyPanel({ job, onConfirm, onCancel }: {
  job: Pick<Job, "hold_note">; onConfirm: (info: ApplyInfo) => void; onCancel: () => void;
}) {
  const [referral, setReferral] = useState(() => referralFromHold(job.hold_note));
  const [note, setNote] = useState("");
  const submit = () => onConfirm({ referral: referral.trim(), note: note.trim() });
  const keys = (e: KeyboardEvent) => { if (e.key === "Enter") submit(); if (e.key === "Escape") onCancel(); };
  const field = "min-w-0 flex-1 border border-edge bg-abyss/60 px-2.5 py-1.5 text-sm text-silver placeholder:text-dim focus:border-violet/60 focus:outline-none";
  return (
    <div className="mt-3 w-full border-t border-edge pt-3">
      <p className="text-engraved text-[10px] text-violet">Log the application</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <input value={referral} onChange={(e) => setReferral(e.target.value)} onKeyDown={keys} maxLength={120}
          placeholder="Referral contact (optional)" aria-label="Referral contact" className={field} />
        <input value={note} onChange={(e) => setNote(e.target.value)} onKeyDown={keys} maxLength={200}
          placeholder="Notes (optional)" aria-label="Application notes" className={field} />
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <button type="button" onClick={submit} className="notched-sm bg-violet-deep px-3 py-1.5 text-sm text-silver hover:bg-violet">Log it</button>
        <button type="button" onClick={onCancel} className="px-2 py-1.5 text-sm text-dim hover:text-silver">Cancel</button>
        <span className="text-xs text-dim">Didn&apos;t apply? Cancel; nothing is marked yet.</span>
      </div>
    </div>
  );
}

export function JobCard({ job }: { job: Job }) {
  const [open, setOpen] = useState(false);
  const [holding, setHolding] = useState(false);
  const [applying, setApplying] = useState(false);
  const { pending, set } = useStatus(job);
  const salary = pay(job.salary_min, job.salary_max);
  const backlog = job.tailoring_notes?.startsWith("from backlog");
  const notes = (job.tailoring_notes ?? "").replace(/^from backlog \([^)]*\) \| /, "");
  const apply = () => {
    if (job.apply_url ?? job.url) window.open((job.apply_url ?? job.url)!, "_blank", "noopener");
    setHolding(false);
    setApplying(true);
  };
  return (
    <article className={`notched group relative border border-edge bg-crypt/90 p-5 transition hover:border-edge-hi ${pending ? "opacity-60" : ""}`}>
      <div className="flex gap-4">
        <FitGauge fit={job.fit_score} />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-medium text-silver">{job.company}</span>
            <TierPill fit={job.fit_score} />
            {backlog && <span className="text-[11px] uppercase tracking-wider text-dim">from backlog</span>}
          </div>
          <h3 className="mt-1 text-lg leading-snug text-silver">{job.title}</h3>
          <p className="mt-1 text-sm text-ash">
            {[job.location, salary, ago(job.posted_at ?? job.first_seen_at), job.applicants].filter(Boolean).join(" · ")}
          </p>
        </div>
      </div>

      {(job.fit_reasons?.length || job.caveats?.length) ? (
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {job.fit_reasons?.length ? (
            <div>
              <p className="text-engraved text-[10px] text-mako">Why it fits</p>
              <ul className="mt-1.5 space-y-1 text-sm text-silver/90">
                {job.fit_reasons.slice(0, 4).map((r) => <li key={r} className="flex gap-2"><span className="text-mako">›</span>{r}</li>)}
              </ul>
            </div>
          ) : null}
          {job.caveats?.length ? (
            <div>
              <p className="text-engraved text-[10px] text-ember">Watch out</p>
              <ul className="mt-1.5 space-y-1 text-sm text-silver/90">
                {job.caveats.slice(0, 4).map((r) => <li key={r} className="flex gap-2"><span className="text-ember">!</span>{r}</li>)}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}

      {open && (
        <div className="mt-4 space-y-3 border-t border-edge pt-4 text-sm text-ash">
          {notes && <p><span className="text-silver">Tailoring:</span> {notes}</p>}
          {job.jd_excerpt && <p className="line-clamp-[12] whitespace-pre-line text-ash/90">{job.jd_excerpt}</p>}
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <button onClick={apply} disabled={pending}
          className="notched-sm bg-violet-deep px-4 py-2 text-sm font-medium text-silver shadow-glow transition hover:bg-violet">
          Apply ⟶
        </button>
        {job.resume_path && (
          <a href={fileUrl(job.resume_path)} target="_blank" rel="noreferrer"
            className="notched-sm border border-edge px-3 py-2 text-sm text-silver hover:border-violet">Resume</a>
        )}
        {job.cover_letter_path && (
          <a href={fileUrl(job.cover_letter_path)} target="_blank" rel="noreferrer"
            className="notched-sm border border-edge px-3 py-2 text-sm text-silver hover:border-violet">Cover letter</a>
        )}
        {job.url && (
          <a href={job.url} target="_blank" rel="noreferrer" className="px-2 py-2 text-sm text-ash hover:text-silver">Posting</a>
        )}
        <button onClick={() => setOpen(!open)} className="px-2 py-2 text-sm text-ash hover:text-silver" aria-expanded={open}>
          {open ? "Hide dossier" : "Dossier"}
        </button>
        <div className="ml-auto flex">
          <button onClick={() => { setApplying(false); setHolding(!holding); }} disabled={pending} aria-expanded={holding}
            className="px-2 py-2 text-sm text-ash hover:text-gold">Hold</button>
          <button onClick={() => set("skipped", `Skipped ${job.company}`)} disabled={pending}
            className="px-2 py-2 text-sm text-dim hover:text-ember">Skip</button>
          <button onClick={() => set("closed", `Marked closed · ${job.company}`)} disabled={pending} title={CLOSED_HINT}
            className="px-2 py-2 text-sm text-dim hover:text-ember">Closed</button>
        </div>
      </div>
      {holding && (
        <HoldPanel onCancel={() => setHolding(false)}
          onConfirm={(note) => { setHolding(false); set("hold", `On hold · ${job.company}`, note); }} />
      )}
      {applying && (
        <ApplyPanel job={job} onCancel={() => setApplying(false)}
          onConfirm={(info) => { setApplying(false); set("applied", `+${applyXp(job.fit_score)} XP · ${job.company}`, undefined, info); }} />
      )}
    </article>
  );
}

export function PreyRow({ job }: { job: Job }) {
  const { pending, set } = useStatus(job);
  const [holding, setHolding] = useState(false);
  const [applying, setApplying] = useState(false);
  return (
    <li className={`flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-edge/60 py-3 ${pending ? "opacity-50" : ""}`}>
      <span className="w-8 font-mono text-sm text-gold">{job.fit_score}</span>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm text-silver"><span className="font-medium">{job.company}</span> · {job.title}</p>
        <p className="truncate text-xs text-dim">{[job.location, pay(job.salary_min, job.salary_max), ago(job.first_seen_at)].filter(Boolean).join(" · ")}</p>
      </div>
      <div className="flex gap-1 text-sm">
        {(job.apply_url ?? job.url) && (
          <a className="px-2 py-1 text-ash hover:text-silver" href={(job.apply_url ?? job.url)!} target="_blank" rel="noreferrer">Open</a>
        )}
        <button className="px-2 py-1 text-violet hover:text-silver" onClick={() => { setHolding(false); setApplying(!applying); }} aria-expanded={applying}>Applied</button>
        <button className="px-2 py-1 text-ash hover:text-gold" onClick={() => { setApplying(false); setHolding(!holding); }} aria-expanded={holding}>Hold</button>
        <button className="px-2 py-1 text-dim hover:text-ember" onClick={() => set("skipped")}>Skip</button>
        <button className="px-2 py-1 text-dim hover:text-ember" title={CLOSED_HINT} onClick={() => set("closed", `Marked closed · ${job.company}`)}>Closed</button>
      </div>
      {holding && (
        <HoldPanel onCancel={() => setHolding(false)}
          onConfirm={(note) => { setHolding(false); set("hold", `On hold · ${job.company}`, note); }} />
      )}
      {applying && (
        <ApplyPanel job={job} onCancel={() => setApplying(false)}
          onConfirm={(info) => { setApplying(false); set("applied", `+${applyXp(job.fit_score)} XP · ${job.company}`, undefined, info); }} />
      )}
    </li>
  );
}

/** A parked job (e.g. waiting for a referral). `days` is how long it has been on hold. */
export function HeldRow({ job, days }: { job: Job; days: number | null }) {
  const { pending, set } = useStatus(job);
  const [applying, setApplying] = useState(false);
  const stale = (days ?? 0) >= 7;
  const link = job.apply_url ?? job.url;
  const apply = () => {
    if (link) window.open(link, "_blank", "noopener");
    setApplying(true);
  };
  return (
    <li className={`flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-edge/60 py-3 ${pending ? "opacity-50" : ""}`}>
      <span className="w-8 font-mono text-sm text-gold">{job.fit_score ?? "–"}</span>
      <div className="min-w-[14rem] flex-1">
        <p className="truncate text-sm text-silver"><span className="font-medium">{job.company}</span> · {job.title}</p>
        <p className="text-xs">
          <span className="text-gold/90">{job.hold_note || "On hold"}</span>
          {days !== null && (
            <span className={stale ? "text-ember" : "text-dim"}> · held {days}d{stale ? " · nudge your contact?" : ""}</span>
          )}
        </p>
      </div>
      <div className="flex gap-1 text-sm">
        {job.resume_path && (
          <a className="px-2 py-1 text-ash hover:text-silver" href={fileUrl(job.resume_path)} target="_blank" rel="noreferrer">Resume</a>
        )}
        <button className="px-2 py-1 text-violet hover:text-silver" disabled={pending} onClick={apply}>Apply ⟶</button>
        <button className="px-2 py-1 text-ash hover:text-silver" disabled={pending}
          onClick={() => set(job.tailored ? "queued" : "new", `Released ${job.company}`)}>Release</button>
        <button className="px-2 py-1 text-dim hover:text-ember" disabled={pending} onClick={() => set("skipped")}>Skip</button>
        <button className="px-2 py-1 text-dim hover:text-ember" disabled={pending} title={CLOSED_HINT}
          onClick={() => set("closed", `Marked closed · ${job.company}`)}>Closed</button>
      </div>
      {applying && (
        <ApplyPanel job={job} onCancel={() => setApplying(false)}
          onConfirm={(info) => { setApplying(false); set("applied", `+${applyXp(job.fit_score)} XP · ${job.company}`, undefined, info); }} />
      )}
    </li>
  );
}
