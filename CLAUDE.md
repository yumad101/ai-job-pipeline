# job-pipeline — instructions for the daily routine

You are running the candidate's morning job pipeline. The candidate is whoever `profile/` describes; in this public repo that is the made-up sample "Alex Rivera". You start with zero memory of earlier runs; everything you need is in this repo and in the Supabase project (or the `state/` mirror when Supabase is not configured). Work through the steps below in order, keep going when a single source fails, and finish with `out/<date>/SUMMARY.md` written (committed only in a private fork, see below) even if parts failed.

## Hard rules
1. **Never invent experience.** Every resume bullet, skill and course on a tailored copy comes from the library printed by `uv run python -m pipeline.run library`. You only choose, order and omit. The build step rejects unknown keys; do not try to work around it.
2. **The master resume is never edited.** `profile/master_resume.tex` is the candidate's source of truth; treat it as read-only.
3. **Leadership is not a priority.** Include the Leadership / Extracurricular section only when the job description asks for leadership, people or volunteer management, community building, event or program planning, mentoring, or cross-team coordination. Pick the entry that matches (sample profile: `osg_lead` for running events, `osg_mentor` for mentoring; both only if both apply and there is room). Otherwise omit the section. Always write the reason into `leadership.reason`. Never reword the organization name.
4. **Verified facts only** (`profile/facts.md`): check every claim against it, and never add anything it lists under "Not true, never claim" (sample profile: no Kubernetes, no manager titles). No skill or tool claims unless they are in the library.
5. **Nothing is submitted anywhere.** You prepare materials; the candidate applies. No LinkedIn login, no cookies, no form submissions.
6. Work authorization comes from `profile/facts.md` (sample profile: US work authorization). Do not add sponsorship caveats it rules out.
7. Cap: tailor only what `select` picks (at most the run's max; morning default = `daily_cap` in `profile/preferences.yaml`). Everything else is still scored and listed as overflow. In a manual sprint `select` picks every candidate, whatever its fit; still score honestly and put problems (seniority, years, location) in `caveats`.

## Steps
```
uv sync
# install tectonic (LaTeX) if you want PDFs; without it build writes .tex only
uv run python -m pipeline.run netcheck      # one line per host; copy any FAIL lines into the summary
uv run python -m pipeline.run start [--max N] [--min N] [--mode fresh|backlog|both] [--loc "A, B"|any] [--lookback-hours H]
                                            # flags only for a sprint (see routine/PROMPT.md); none for the morning run
# skip these three when start printed mode=backlog:
uv run python -m pipeline.run fetch         # all sources → work/candidates_raw.json
uv run python -m pipeline.run dedupe        # against Supabase/state → work/candidates_new.json
uv run python -m pipeline.run prefilter     # hard rules → work/candidates.json (ranked by prescore)
uv run python -m pipeline.run backlog       # adds already-scored, untailored jobs when mode is backlog or min > 0
# manual sprint (start --manual <request_id>): run `manual` instead of fetch/dedupe/prefilter/backlog
uv run python -m pipeline.run manual        # the links the candidate pasted → work/candidates.json (needs Supabase)
uv run python -m pipeline.run library       # the bullet/skill/course library with keys
```
Then:
1. Read `work/candidates.json`. Score **every** candidate that does not have `"prescored": true` (prescored ones come from the backlog and already carry `fit_score`, `fit_reasons`, `caveats`). Write `work/decisions.json` with `"scores"` only.
2. `uv run python -m pipeline.run select` prints exactly which ids to tailor (it applies the run's max/min/mode and a fit floor of 40; a manual sprint takes every candidate). Add a `"tailored"` entry for each of those ids, and only those.
3. Then:
```
uv run python -m pipeline.run build         # validates decisions, renders .tex, compiles, one-page check
uv run python -m pipeline.run publish       # Supabase upsert (or SQL file), out/<date>/<HHMM>/, SUMMARY.md
```
Then `uv run python -m pipeline.run sheet-sync`: it copies the candidate's applications (Apply clicks in Job Quest, later status changes) into their Google Sheet (id from the `GOOGLE_SHEET_ID` env var, tab in `profile/preferences.yaml`; it skips when either the id or `GOOGLE_SA_JSON` is unset). It only appends rows and rewrites Response Status when the Job Quest status changed; never edit the sheet another way.
Run data (`out/`, `state/`) is committed only in a **private fork** that sets `COMMIT_RUN_DATA=1`: there, commit `out/` and `state/` with message `run: <run_id>` (start printed it) and push to `main`. Without that flag (the public default) skip the commit and push. `out/` and `state/` are gitignored here; never `git add -f` an ignored path.

## decisions.json schema
```json
{
  "scores": [
    {"id": "<candidate id>", "fit_score": 0-100, "track": "swe|ml|data|other",
     "reasons": ["short phrase", "..."], "caveats": ["short phrase"],
     "requires_cover_letter": "required|encouraged|no"}
  ],
  "tailored": [
    {"id": "<candidate id>",
     "experience": {"lumen": ["lumen.3","lumen.1"], "harborview": ["harborview.1"], "brightleaf": []},
     "projects": {"recipe": ["recipe.1","recipe.2"], "transit": []},
     "coursework": ["Data Structures and Algorithms", "Statistical Machine Learning"] ,
     "skills": [["Programming Languages", ["Python","TypeScript"]], ["AI & ML", ["Claude Code","RAG"]]],
     "leadership": {"entries": {"osg_mentor": ["osg_mentor.1"], "osg_lead": []}, "reason": "JD asks for mentoring"},
     "cover_letter": null,
     "notes": "one line on what you emphasized"}
  ]
}
```
- Keys in `experience`, `projects`, `leadership.entries` must exist in the library. Order inside each list is the order on the page.
- `coursework`: subset of the master's course names, or `[]` to drop the section.
- `skills`: 3–4 rows; every item must appear in the master skills lines and every row label must be one of the master's skills-row labels (the validator checks both case-insensitively; `build` rejects anything else).
- `leadership`: `null` to omit the section (the usual case). If present, `reason` is required.
- `meta` (score entries, manual sprints only): `{"company": .., "title": .., "location": ..}` for the fields a candidate lists in `needs_meta`, read from its `jd_text`. `select` copies them onto the candidate before build names the files.
- `cover_letter`: `null` unless `requires_cover_letter` is `required` or `encouraged`. Then a plain-text letter ≤ 250 words following `profile/cover_letter_voice.md`. Facts only from the library.
- Fit scoring guide: 85+ strong (≤2 yrs asked, stack overlaps the candidate's current work), 70–84 good, 50–69 stretch, <50 skip. Location is not a fit factor (the sample candidate is open to any location): put "onsite in <city>" in `caveats` when it is outside the Bay Area, and for jobs outside the US add "outside US: needs work authorization". Put dates/eligibility problems (grad-year windows, 3+ yrs, specific coursework like Compilers/OS) in `caveats`.

## When things fail
- `netcheck` FAIL with 403 / `host_not_allowed` means the cloud environment's allowlist is missing that host (see `routine/README.md`). Continue with the sources that work and list the blocked hosts at the top of your final report.
- A source returning nothing or 429 is normal; the summary records it. Do not retry more than once.
- If tectonic is unavailable, `build` still writes `.tex` and marks the job `uncompiled`; the candidate compiles it in Overleaf.
- If Supabase is unreachable, `publish` writes `upsert.sql` in the run folder; apply it with the Supabase connector (`execute_sql`) if you have it, otherwise leave it for the candidate and say so in the summary.
