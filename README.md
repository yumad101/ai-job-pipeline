# job-pipeline (public showcase)

A daily job pipeline run by a scheduled Claude Code routine:
fetch postings from the last ~24 h → dedupe against Supabase (or the local `state/` mirror) → apply hard rules →
Claude scores every candidate and tailors the top 10 from the master resume's bullet library → compile to one-page
PDFs → publish to Supabase and `out/<date>/` → `SUMMARY.md`. The Job Quest dashboard in `dashboard/` reads Supabase.

This copy ships with a **made-up sample profile** ("Alex Rivera") so it runs end to end without anyone's real data.

- `CLAUDE.md` — the routine's instructions and the `decisions.json` schema.
- `profile/` — the sample master resume, preferences, verified facts and cover letter voice. Replace them with your own.
- `pipeline/` — Python: sources, dedupe, prefilter, render, build, store, summary, CLI (`python -m pipeline.run`).
- `supabase/migrations/` — schema.
- `state/` — jsonl mirror of known jobs, so dedupe works even when Supabase is unreachable (created on first run, not committed).
- `out/<date>/` — tailored resumes, cover letters, job descriptions and the run summary (not committed).
- Run data (`out/`, `state/`) is gitignored and never committed here. Keep run history only in a private fork that sets `COMMIT_RUN_DATA=1` (see `routine/README.md`); never `git add -f` ignored paths.
- `.env.example` — every setting is an env var; with none set the pipeline runs offline-first on the `state/` mirror.

```
uv sync --extra dev                                                        # pytest is in the dev extra
uv run pytest
uv run python -m pipeline.run all --sources ats,hn --heuristic --dry-run   # smoke run, writes only local files
uv run python -m pipeline.run discover <slug>                              # which ATS a company uses
```

Sources: LinkedIn guest API (no login), Greenhouse/Lever/Ashby boards for the watchlist in `preferences.yaml`,
Hacker News "Who is hiring", ycombinator.com/jobs, optional Adzuna. Indeed and Glassdoor block scripts and are not used.

`scripts/check-private.sh` is the maintainer's local privacy gate (it reads a private list kept outside the repo);
`tests/test_no_private_data.py` runs the generic checks in CI for everyone.

License: MIT (see `LICENSE`).
