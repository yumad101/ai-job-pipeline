# Run procedure (the saved routine prompt points here; edit this file, not the routine)

You are running the candidate's job pipeline in this repo. Read `CLAUDE.md` first and follow it exactly.

**Run settings.** The saved routine prompt tells you whether this run carries settings (a "sprint"). If it does, pass them to `start` as flags: `max` → `--max`, `min` → `--min`, `mode` → `--mode`, `loc` → `--loc` (quote it), `lookback_hours` → `--lookback-hours`. With no settings, run `start` with no flags (the morning run). `start` clamps every value; report the settings line it prints.

**Manual sprint.** If the settings carry `manual=<request_id>` (a UUID the dashboard sent with links the candidate pasted), run `start --manual <request_id>` and ignore every other setting. Then follow the manual path below instead of steps 3–4.

1. `uv sync`, install tectonic if it is missing (best effort), `uv run python -m pipeline.run netcheck`. Keep the netcheck output for the report.
2. `uv run python -m pipeline.run start [flags]`.
3. Unless `start` printed `mode=backlog`: `fetch`, then `dedupe`, then `prefilter`. Read `work/stats.json` for source errors; never retry a source more than once.
4. `uv run python -m pipeline.run backlog`, then `library`, then read `work/candidates.json`.
   **Manual path (replaces 3–4):** `uv run python -m pipeline.run manual`, then `library`, then read `work/candidates.json`. If `manual` printed "nothing to tailor", skip to step 8. Every candidate is a job the candidate chose: no hard rules apply, and select will pick all of them.
5. Score every candidate without `"prescored": true` into `work/decisions.json` (`scores` only), following the scoring guide in `CLAUDE.md`. Manual sprint: for a candidate with `needs_meta`, add `"meta"` to its score with each listed field (`company`, `title`, `location`) read from its `jd_text` (use "" for a location the text doesn't give); turn any `prefilter_note` into a caveat.
6. `uv run python -m pipeline.run select`. Write a `tailored` entry for each id it prints, and only those: bullets only from the library; the Leadership section only when the posting asks for leadership, events or people management (give the reason); a cover letter only when `requires_cover_letter` is `required` or `encouraged`.
7. `uv run python -m pipeline.run build`. If it exits with "REJECTED decisions", fix `work/decisions.json` (only listed keys) and run build again.
8. `uv run python -m pipeline.run publish`. If it printed "writing upsert.sql", apply that file with the Supabase connector's `execute_sql` on the project in `SUPABASE_URL` (in chunks of about 20 statements), say so, then delete the file.
8b. `uv run python -m pipeline.run sync-storage` (uploads any resume PDFs the dashboard's Storage bucket is missing; quick when nothing is missing).
8c. `uv run python -m pipeline.run sheet-sync` (copies the candidate's applications into their Google Sheet; run it on every run, including sprints and a manual sprint that tailored nothing). It never fails the run; keep the `sheet:` line it prints for the report. Do not edit the sheet any other way.
9. Run data (`out/`, `state/`) holds tailored resumes and application status, so it is committed only in a **private fork**. If the environment does not set `COMMIT_RUN_DATA=1`, skip this step: no commit, no push. That is the default for this public repo, where `out/` and `state/` are gitignored. Never use `git add -f` on an ignored path. If `COMMIT_RUN_DATA=1` is set (a private fork that has removed `out/` and `state/` from its own `.gitignore`): `git add out state && git commit -m "run: <run_id>" && git push origin main`. If the push to `main` is refused, push to `claude/run-<run_id>` and say so.
10. Final report, short: run settings; for a manual sprint, each link's outcome (the "Manual links" table in `SUMMARY.md`); netcheck FAIL lines; fetched / new / scored / tailored (fresh vs backlog) / overflow; any shortfall below `min`; PDFs vs `.tex` only; top 3 companies; failed sources; the `closed before applying:` line from publish, if it printed one; the `sheet:` line from 8c; whether run data was committed (step 9); the path to the run's `SUMMARY.md`.

Never submit applications, never log in to LinkedIn, never edit `profile/master_resume.tex`.
