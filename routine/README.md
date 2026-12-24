# Cloud routine setup

- Schedule: `0 14 * * *` UTC = 7:00 am PDT (`0 15 * * *` for 7:00 am PST once daylight saving time ends).
- Supabase: create a project and apply `supabase/migrations/` in order. Before applying `0002_owner_rls_storage.sql`,
  replace the placeholder owner email in `is_owner()` with the address you sign in to the dashboard with.
- Environment: **not Default.** Default uses "Trusted" network access, which blocks every job board (403 `host_not_allowed`). Create a personal environment with Network access = **Custom**, "Also include default list of common package managers" checked, and these Allowed domains:
  ```
  www.linkedin.com
  boards-api.greenhouse.io
  api.lever.co
  api.ashbyhq.com
  hn.algolia.com
  www.ycombinator.com
  *.fullyjustified.net
  sheets.googleapis.com
  oauth2.googleapis.com
  <your-project-ref>.supabase.co
  ```
  (`*.fullyjustified.net` = tectonic's LaTeX package bundle. The two Google hosts are for `sheet-sync`. Add `api.adzuna.com` if Adzuna is enabled.) Path: claude.ai/code → environment selector → add environment, or the routine editor → Advanced settings → General → Cloud environment.
- Environment variables (names in `.env.example`; never commit values): `SUPABASE_URL`, `SUPABASE_SERVICE_KEY` (service role). Optional: `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`; for the application sheet `GOOGLE_SHEET_ID` and `GOOGLE_SA_JSON` (a Google Cloud service-account key, raw JSON or base64; share the sheet with that account as Editor). Without them the matching step just skips.
- Connectors: Supabase (fallback path for `upsert.sql`).
- Repo: a **private fork** of this one if you want run history. The routine commits `out/` and `state/` (tailored resumes, application status) only when the environment sets `COMMIT_RUN_DATA=1`. Set that flag only on a private fork, after removing `out/` and `state/` from the fork's `.gitignore`, and grant the Claude Code GitHub app access so the routine can push. Never set it for this public repo, and never `git add -f` ignored paths. Without the flag the routine writes run data locally and commits nothing.
- Allowed tools: Bash, Read, Write, Edit, Glob, Grep.
- Model: `claude-opus-5-5`.
- Prompt: `routine/PROMPT.md`.
- Debug: `RemoteTrigger list_runs` → `get_run_log`.

## Direct Supabase writes (recommended)
Without keys, the routine pastes the run's SQL (`upsert.sql`) into the Supabase connector, which is slow and costs tokens.
With `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` set on the environment (and the project host on the allowlist), `publish`
writes directly. The service key bypasses row-level security; anyone who can use the environment can read it.
