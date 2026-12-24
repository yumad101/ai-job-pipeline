"use client";
import { useState } from "react";
import { ApplyPanel, CLOSED_HINT, HoldPanel, useStatus } from "./job-card";
import { applyXp } from "@/lib/game";
import { fileUrl } from "@/lib/format";
import type { Job, JobStatus } from "@/lib/types";

const CLOSE: { to: JobStatus; label: string; tone: string } = { to: "closed", label: "Closed", tone: "text-dim hover:text-ember" };
const FALLEN_TAG: Partial<Record<JobStatus, string>> = { rejected: "Rejected", skipped: "Skipped", closed: "Closed" };

const MOVES: Record<string, { to: JobStatus; label: string; tone?: string }[]> = {
  queued: [{ to: "applied", label: "Applied" }, { to: "hold", label: "Hold", tone: "text-ash hover:text-gold" }, { to: "skipped", label: "Skip", tone: "text-dim hover:text-ember" }, CLOSE],
  hold: [{ to: "applied", label: "Applied" }, { to: "queued", label: "Release", tone: "text-ash hover:text-silver" }, { to: "skipped", label: "Skip", tone: "text-dim hover:text-ember" }, CLOSE],
  applied: [{ to: "interview", label: "Interview" }, { to: "rejected", label: "Rejected", tone: "text-dim hover:text-ember" }],
  interview: [{ to: "offer", label: "Offer" }, { to: "rejected", label: "Rejected", tone: "text-dim hover:text-ember" }],
  offer: [],
  rejected: [{ to: "applied", label: "Undo" }],
  skipped: [{ to: "queued", label: "Restore" }],
  closed: [{ to: "queued", label: "Restore" }],
};

export function CampaignCard({ job }: { job: Job }) {
  const { pending, set } = useStatus(job);
  const [holding, setHolding] = useState(false);
  const [applying, setApplying] = useState(false);
  const move = (to: JobStatus) => {
    if (to === "hold") { setApplying(false); return setHolding(!holding); }
    // A first "Applied" asks for the sheet's referral/notes; "Undo" from rejected goes straight back.
    if (to === "applied" && job.status !== "rejected") { setHolding(false); return setApplying(!applying); }
    // Release sends an untailored job back to the scored pool rather than to Forged.
    if (job.status === "hold" && to === "queued" && !job.tailored) return set("new", `Released ${job.company}`);
    set(to, to === "applied" ? `+${applyXp(job.fit_score)} XP · ${job.company}` : to === "interview" ? "+50 XP · Summoned!" : to === "offer" ? "+250 XP · Crowned" : to === "closed" ? `Marked closed · ${job.company}` : undefined);
  };
  return (
    <li className={`notched-sm border border-edge bg-crypt-2 p-3 ${pending ? "opacity-50" : ""}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-silver">{job.company}</p>
          <p className="truncate text-xs text-ash">{job.title}</p>
          {job.status === "hold" && <p className="truncate text-xs text-gold/90">{job.hold_note || "On hold"}</p>}
          {FALLEN_TAG[job.status] && <p className="text-[10px] uppercase tracking-wider text-dim">{FALLEN_TAG[job.status]}</p>}
        </div>
        <span className="font-mono text-xs text-gold">{job.fit_score ?? "–"}</span>
      </div>
      <div className="mt-2 flex flex-wrap gap-1 text-xs">
        {job.resume_path && <a className="px-1.5 py-1 text-ash hover:text-silver" href={fileUrl(job.resume_path)} target="_blank" rel="noreferrer">Resume</a>}
        {(MOVES[job.status] ?? []).map((m) => (
          <button key={m.to} disabled={pending} title={m.to === "closed" ? CLOSED_HINT : undefined} className={`px-1.5 py-1 ${m.tone ?? "text-violet hover:text-silver"}`}
            onClick={() => move(m.to)}>
            {m.label}
          </button>
        ))}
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
