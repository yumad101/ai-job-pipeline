import "server-only";
import { connection } from "next/server";
import { cache } from "react";
import { DEMO, demoData } from "./demo";
import { createClient } from "./supabase/server";
import type { DashboardData } from "./types";

const JOB_COLUMNS =
  "id,source,company,title,location,remote,url,apply_url,posted_at,first_seen_at,salary_min,salary_max,applicants," +
  "fit_score,fit_reasons,caveats,track,requires_cover_letter,tailored,resume_path,cover_letter_path,tailoring_notes," +
  "status,hold_note,referral_contact,apply_note,run_id,jd_excerpt";

export const getData = cache(async function getData(): Promise<DashboardData> {
  await connection(); // always request-time: personal data and the current date
  if (DEMO) return demoData();
  const supabase = await createClient();
  const { data: auth } = await supabase.auth.getUser();
  if (!auth.user) return { jobs: [], events: [], runs: [], demo: false, signedIn: false };
  const since = new Date(Date.now() - 120 * 864e5).toISOString();
  const [jobs, events, runs] = await Promise.all([
    supabase.from("jobs").select(JOB_COLUMNS).gte("first_seen_at", since).order("first_seen_at", { ascending: false }).limit(2000),
    supabase.from("job_events").select("id,job_id,event,at,note").order("at", { ascending: true }).limit(5000),
    supabase.from("runs").select("id,started_at,finished_at,fetched,deduped,prefiltered,scored,tailored,overflow_count,source_stats")
      .order("started_at", { ascending: false }).limit(60),
  ]);
  const err = jobs.error ?? events.error ?? runs.error;
  if (err) throw new Error(`Supabase: ${err.message}`);
  return {
    jobs: (jobs.data ?? []) as unknown as DashboardData["jobs"],
    events: (events.data ?? []) as DashboardData["events"],
    runs: (runs.data ?? []) as DashboardData["runs"],
    demo: false,
    signedIn: true,
  };
});
