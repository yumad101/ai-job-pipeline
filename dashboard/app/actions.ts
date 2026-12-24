"use server";
import { createHash, randomUUID } from "node:crypto";
import { refresh } from "next/cache";
import { DEMO, demoData, demoSetStatus } from "@/lib/demo";
import { MAX_LINKS, MIN_PASTE, classify, normalizeUrl, type Site } from "@/lib/job-links";
import { createClient } from "@/lib/supabase/server";
import type { ApplyInfo, JobStatus } from "@/lib/types";

const STATUSES: JobStatus[] = ["new", "queued", "hold", "applied", "skipped", "closed", "rejected", "interview", "offer"];
const oneLine = (v: unknown, max: number) => String(v ?? "").replace(/[\r\n]+/g, " ").trim().slice(0, max);

export async function setStatus(id: string, status: JobStatus, note?: string, apply?: ApplyInfo): Promise<{ ok: boolean; message?: string }> {
  if (!STATUSES.includes(status) || typeof id !== "string" || id.length > 200) return { ok: false, message: "Bad request" };
  // The hold reason is only written when holding; other moves keep the last reason on the row.
  const holdNote = status === "hold" ? oneLine(note, 200) : undefined;
  // Referral/notes come from the Apply form; the sheet sync copies them into the application sheet.
  const applyFields = status === "applied" && apply
    ? { referral_contact: oneLine(apply.referral, 120) || null, apply_note: oneLine(apply.note, 200) || null }
    : {};
  if (DEMO) {
    demoSetStatus(id, status, holdNote, applyFields);
  } else {
    const supabase = await createClient();
    const patch = { status, ...(holdNote === undefined ? {} : { hold_note: holdNote }), ...applyFields };
    const { error } = await supabase.from("jobs").update(patch).eq("id", id);
    if (error) return { ok: false, message: error.message };
  }
  refresh();
  return { ok: true };
}

export type SprintInput = { max: number; min: number; mode: "fresh" | "backlog" | "both" | ""; loc: string; lookback: number };

export async function startSprint(input: SprintInput): Promise<{ ok: boolean; message: string; url?: string }> {
  // Demo modes never reach the real routine, even if ROUTINE_FIRE_* happens to be set in the local environment.
  if (DEMO) return { ok: false, message: "Sprints are disabled in demo mode." };
  const clamp = (n: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, Math.round(Number(n) || 0)));
  const max = clamp(input.max, 1, 25);
  const min = clamp(input.min, 0, max);
  const parts = [`max=${max}`, `min=${min}`];
  if (["fresh", "backlog", "both"].includes(input.mode)) parts.push(`mode=${input.mode}`);
  const loc = (input.loc ?? "").replace(/["\n\r]/g, "").trim().slice(0, 200);
  if (loc) parts.push(`loc="${loc}"`);
  if (input.lookback) parts.push(`lookback_hours=${clamp(input.lookback, 6, 168)}`);
  const text = parts.join(" ");

  if (!routineConnected()) {
    return { ok: false, message: `Sprint button isn't connected yet (ROUTINE_FIRE_URL / ROUTINE_FIRE_TOKEN). It would have sent: ${text}` };
  }
  if (!(await isOwner())) return { ok: false, message: "Not allowed" };
  const fired = await fireRoutine(text);
  if (!fired.ok) return { ok: false, message: `Routine refused the sprint. ${fired.error}` };
  return { ok: true, message: `Sprint summoned: ${text}. Results land in 5–20 minutes.`, url: fired.url };
}

const routineConnected = () => Boolean(process.env.ROUTINE_FIRE_URL && process.env.ROUTINE_FIRE_TOKEN);

async function isOwner(): Promise<boolean> {
  if (DEMO) return true;
  const supabase = await createClient();
  const { data } = await supabase.auth.getUser();
  return data.user?.email?.toLowerCase() === process.env.ALLOWED_EMAIL?.toLowerCase();
}

async function fireRoutine(text: string): Promise<{ ok: true; url?: string } | { ok: false; error: string }> {
  try {
    const res = await fetch(process.env.ROUTINE_FIRE_URL!, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${process.env.ROUTINE_FIRE_TOKEN}`,
        "anthropic-beta": "experimental-cc-routine-2026-04-01",
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) return { ok: false, error: `(${res.status}) ${(await res.text()).slice(0, 200)}` };
    const body = (await res.json()) as { claude_code_session_url?: string };
    return { ok: true, url: body.claude_code_session_url };
  } catch (e) {
    return { ok: false, error: e instanceof Error ? e.message : String(e) };
  }
}

// ---- Manual sprint: links the owner found themselves ----

const STALE_PENDING_MS = 6 * 3600_000; // a pending link older than this belongs to a sprint that died

export type LinkState = "ok" | "known" | "paste" | "tailored" | "pending" | "repeat" | "invalid";
export type LinkCheck = {
  url: string;
  url_norm: string;
  site: Site;
  job_id: string;
  state: LinkState;
  job?: { company: string; title: string; status: string; run_id: string | null };
};

/** Usable states; the rest are skipped when the sprint is sent. */
const SENDABLE: LinkState[] = ["ok", "known", "paste"];

async function checkLinks(raw: string[]): Promise<LinkCheck[]> {
  const out: LinkCheck[] = [];
  const seen = new Set<string>();
  for (const url of raw.map((u) => u.trim()).filter(Boolean).slice(0, 100)) {
    const norm = normalizeUrl(url);
    if (!norm) {
      out.push({ url, url_norm: "", site: "paste", job_id: "", state: "invalid" });
      continue;
    }
    const { site, id } = classify(norm);
    const job_id = site === "paste" ? `manual:${createHash("sha1").update(norm).digest("hex").slice(0, 16)}` : `${site}:${id}`;
    const repeat = seen.has(norm) || seen.has(job_id);
    seen.add(norm).add(job_id);
    out.push({ url, url_norm: norm, site, job_id, state: repeat ? "repeat" : site === "paste" ? "paste" : "ok" });
  }
  const live = out.filter((l) => l.state === "ok" || l.state === "paste");
  if (!live.length) return out;

  type Row = { id: string; company: string; title: string; status: string; tailored: boolean; run_id: string | null; url: string | null; apply_url: string | null };
  let rows: Row[] = [];
  let pending = new Set<string>();
  const urls = live.map((l) => l.url);
  if (DEMO) {
    rows = demoData().jobs.filter((j) => live.some((l) => l.job_id === j.id) || urls.includes(j.url ?? "") || urls.includes(j.apply_url ?? ""));
  } else {
    const supabase = await createClient();
    const cols = "id,company,title,status,tailored,run_id,url,apply_url";
    const [byId, byUrl, byApply, links] = await Promise.all([
      supabase.from("jobs").select(cols).in("id", live.map((l) => l.job_id)),
      supabase.from("jobs").select(cols).in("url", urls),
      supabase.from("jobs").select(cols).in("apply_url", urls),
      supabase.from("manual_links").select("url_norm").eq("status", "pending").in("url_norm", live.map((l) => l.url_norm))
        .gte("created_at", new Date(Date.now() - STALE_PENDING_MS).toISOString()),
    ]);
    const err = byId.error ?? byUrl.error ?? byApply.error ?? links.error;
    if (err) throw new Error(err.message);
    rows = [...(byId.data ?? []), ...(byUrl.data ?? []), ...(byApply.data ?? [])] as Row[];
    pending = new Set((links.data ?? []).map((r) => r.url_norm as string));
  }
  for (const l of live) {
    const r = rows.find((j) => j.id === l.job_id || j.url === l.url || j.apply_url === l.url);
    if (pending.has(l.url_norm)) l.state = "pending";
    else if (r?.tailored) l.state = "tailored";
    else if (r && l.state === "ok") l.state = "known";
    if (r) l.job = { company: r.company, title: r.title, status: r.status, run_id: r.run_id };
  }
  return out;
}

export async function checkManualLinks(urls: string[]): Promise<{ ok: boolean; message?: string; links: LinkCheck[] }> {
  if (!Array.isArray(urls)) return { ok: false, message: "Bad request", links: [] };
  if (!(await isOwner())) return { ok: false, message: "Not allowed", links: [] };
  try {
    return { ok: true, links: await checkLinks(urls.map(String)) };
  } catch (e) {
    return { ok: false, message: `Couldn't check the links: ${e instanceof Error ? e.message : e}`, links: [] };
  }
}

export type ManualItem = { url: string; jd_text?: string };

export async function startManualSprint(items: ManualItem[]): Promise<{ ok: boolean; message: string; url?: string }> {
  if (DEMO) return { ok: false, message: "Manual sprints are disabled in demo mode." };
  if (!Array.isArray(items) || !items.length) return { ok: false, message: "Add at least one link." };
  if (!(await isOwner())) return { ok: false, message: "Not allowed" };
  // Check again on the server: the dialog's answer may be stale, and nothing from the browser is trusted.
  let checks: LinkCheck[];
  try {
    checks = await checkLinks(items.map((i) => String(i.url ?? "")));
  } catch (e) {
    return { ok: false, message: `Couldn't check the links: ${e instanceof Error ? e.message : e}` };
  }
  const text = new Map(items.map((i) => [String(i.url ?? "").trim(), String(i.jd_text ?? "").trim().slice(0, 20000)]));
  const send = checks.filter((c) => SENDABLE.includes(c.state));
  const missing = send.filter((c) => c.state === "paste" && (text.get(c.url) ?? "").length < MIN_PASTE);
  if (missing.length) return { ok: false, message: `Paste the job description for ${missing.length} link(s) (at least ${MIN_PASTE} characters).` };
  if (!send.length) return { ok: false, message: "Nothing new to send: every link is already tailored, repeated or in a running sprint." };
  if (send.length > MAX_LINKS) return { ok: false, message: `At most ${MAX_LINKS} links per manual sprint (you have ${send.length}).` };
  if (!routineConnected()) {
    return { ok: false, message: `Sprint button isn't connected yet (ROUTINE_FIRE_URL / ROUTINE_FIRE_TOKEN). It would have sent ${send.length} link(s).` };
  }
  const request_id = randomUUID();
  const skipped = checks.length - send.length;
  if (DEMO) return { ok: false, message: `Demo: would send ${send.length} link(s) as manual=${request_id}${skipped ? `, skipping ${skipped}` : ""}.` };
  const supabase = await createClient();
  const rows = send.map((c) => ({ request_id, url: c.url, url_norm: c.url_norm, jd_text: (text.get(c.url) ?? "") || null }));
  const ins = await supabase.from("manual_links").insert(rows);
  if (ins.error) return { ok: false, message: `Couldn't save the links: ${ins.error.message}` };
  const fired = await fireRoutine(`manual=${request_id}`);
  if (!fired.ok) {
    await supabase.from("manual_links").delete().eq("request_id", request_id);   // so the same links can be sent again
    return { ok: false, message: `Routine refused the manual sprint. ${fired.error}` };
  }
  return {
    ok: true,
    message: `Manual sprint summoned: ${send.length} link(s)${skipped ? `, ${skipped} skipped` : ""}. Resumes land in the War Room in 5–20 minutes.`,
    url: fired.url,
  };
}
