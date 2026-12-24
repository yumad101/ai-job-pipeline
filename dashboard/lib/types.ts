export type JobStatus = "new" | "queued" | "hold" | "applied" | "skipped" | "closed" | "rejected" | "interview" | "offer";

export type Job = {
  id: string;
  source: string;
  company: string;
  title: string;
  location: string | null;
  remote: boolean | null;
  url: string | null;
  apply_url: string | null;
  posted_at: string | null;
  first_seen_at: string;
  salary_min: number | null;
  salary_max: number | null;
  applicants: string | null;
  fit_score: number | null;
  fit_reasons: string[] | null;
  caveats: string[] | null;
  track: string | null;
  requires_cover_letter: string | null;
  tailored: boolean;
  resume_path: string | null;
  cover_letter_path: string | null;
  tailoring_notes: string | null;
  status: JobStatus;
  hold_note: string | null;
  referral_contact: string | null;
  apply_note: string | null;
  run_id: string | null;
  jd_excerpt: string | null;
};

/** Optional fields from the Apply form; the morning sheet sync copies them to the application sheet. */
export type ApplyInfo = { referral?: string; note?: string };

export type JobEvent ={ id: number; job_id: string; event: string; at: string; note: string | null };

export type Run = {
  id: string;
  started_at: string;
  finished_at: string | null;
  fetched: number;
  deduped: number;
  prefiltered: number;
  scored: number;
  tailored: number;
  overflow_count: number;
  source_stats: Record<string, unknown> | null;
};

export type DashboardData = { jobs: Job[]; events: JobEvent[]; runs: Run[]; demo: boolean; demoSample?: boolean; signedIn: boolean };
