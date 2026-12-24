// Local-only preview mode: reads the pipeline's own run files from the repo so the UI can be developed and
// screenshotted without signing in. Disabled in production builds regardless of the env var.
import "server-only";
import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import type { DashboardData, Job, JobEvent, JobStatus, Run } from "./types";

export const DEMO = process.env.NODE_ENV !== "production" && process.env.JOBQUEST_DEMO === "1";
export const REPO = path.resolve(process.cwd(), "..");

type ApplyFields = { referral_contact?: string | null; apply_note?: string | null };
type Store = { status: Map<string, JobStatus>; notes: Map<string, string>; apply: Map<string, ApplyFields>; events: JobEvent[] };
const g = globalThis as unknown as { __jqDemo?: Store };
const store: Store = (g.__jqDemo ??= { status: new Map(), notes: new Map(), apply: new Map(), events: [] });
store.notes ??= new Map();
store.apply ??= new Map();

function walkJobsJson(dir: string, out: string[] = []): string[] {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    const p = path.join(dir, name);
    if (statSync(p).isDirectory()) walkJobsJson(p, out);
    else if (name === "jobs.json") out.push(p);
  }
  return out;
}

export function demoData(): DashboardData {
  const jobs = new Map<string, Job>();
  const runs: Run[] = [];
  const ledger = path.join(REPO, "state", "jobs.jsonl");
  if (existsSync(ledger)) {
    for (const line of readFileSync(ledger, "utf8").split("\n")) {
      if (!line.trim()) continue;
      const r = JSON.parse(line);
      jobs.set(r.id, { fit_reasons: null, caveats: null, ...r, status: r.status ?? "new" } as Job);
    }
  }
  // Run files add detail (reasons, caveats, JD); the ledger stays authoritative for status/tailored/paths.
  const files = walkJobsJson(path.join(REPO, "out"))
    .map((f) => JSON.parse(readFileSync(f, "utf8")))
    .sort((a, b) => String(a.run?.started_at).localeCompare(String(b.run?.started_at)));
  const LEDGER_KEYS = ["status", "tailored", "resume_path", "cover_letter_path", "tailoring_notes", "run_id", "first_seen_at"];
  for (const d of files) {
    if (d.run) runs.push({ ...d.run });
    for (const r of d.all ?? []) {
      const prev = jobs.get(r.id);
      const merged = { ...(prev ?? {}), ...r, jd_excerpt: (r.jd_text ?? r.jd_excerpt ?? prev?.jd_excerpt ?? "").slice(0, 1500) };
      if (prev) for (const k of LEDGER_KEYS) (merged as Record<string, unknown>)[k] = (prev as Record<string, unknown>)[k] ?? (r as Record<string, unknown>)[k];
      jobs.set(r.id, merged as Job);
    }
  }
  for (const [id, s] of store.status) {
    const j = jobs.get(id);
    if (j) j.status = s;
  }
  for (const [id, n] of store.notes) {
    const j = jobs.get(id);
    if (j) j.hold_note = n;
  }
  for (const [id, a] of store.apply) {
    const j = jobs.get(id);
    if (j) Object.assign(j, a);
  }
  return { jobs: [...jobs.values()], events: [...store.events], runs: runs.reverse(), demo: true, signedIn: true };
}

export function demoSetStatus(id: string, status: JobStatus, note?: string, apply: ApplyFields = {}) {
  store.status.set(id, status);
  if (note !== undefined) store.notes.set(id, note);
  if (Object.keys(apply).length) store.apply.set(id, apply);
  store.events.push({ id: store.events.length + 1, job_id: id, event: status, at: new Date().toISOString(), note: null });
}
