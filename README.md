# ai-job-pipeline

A scheduled Claude Code routine that scores job postings and tailors one-page resumes, with a validation gate that
rejects any resume line that is not in the candidate's bullet library. A Next.js dashboard ("Job Quest") shows the
results. This is a scrubbed public copy that ships with a made-up sample profile ("Alex Rivera"), so it runs end to end
without anyone's real data.

**The gate.** Claude chooses resume content from a library parsed out of the master resume: bullets by key, and skills,
skills-row labels and courses by name. `validate()` refuses an unknown entry, an unknown bullet key, a course not in the
master, a skill not on the master's skills lines, or a skills-row label that is not one of the master's labels, and `build`
exits with an error before anything is rendered. (Cover letters are different: they are free text that Claude writes, and
this gate does not cover them.)
[`pipeline/render.py` L17-L57](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/render.py#L17-L57)
(the library it checks against is built in
[`pipeline/resume_lib.py` L36-L55 and L152](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/resume_lib.py#L36-L55)).
Tests:
[`test_unknown_bullet_key_is_rejected`, `test_invented_skill_is_rejected`, `test_unknown_skills_label_is_rejected`](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/tests/test_render.py#L28-L53)
and, for the build command as a whole,
[`test_cmd_build_rejects_unknown_bullet_before_building`](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/tests/test_build.py#L37-L54)
(exit status 2, `work/decision_problems.json` written, nothing built).

## Numbers

From the author's own runs of this pipeline (the real one, not the sample data), as of 2026-12-23 (Pacific), counting
from 2026-10-21. Source file: [`docs/stats.json`](docs/stats.json).

| Pipeline runs | Postings kept after the prefilter | Scored by Claude | Tailored resumes | Applications |
| --- | --- | --- | --- | --- |
| 65 | 1,847 | 1,839 | 603 | 44 |

Applications are jobs whose status is `applied`; a later `closed` status can hide a few, so the count errs low. These
are aggregate counts from the author's database. No run data, resumes or applications are in this repo.

## How a run works

Full diagram: [`docs/architecture.md`](docs/architecture.md).

```mermaid
flowchart LR
  A[sources] --> B[dedupe] --> C[prefilter] --> D["score (Claude)"] --> E[select] --> F["tailor (Claude)"]
  F --> G{{validation gate}} --> H[render + compile] --> I{one page?} --> J[publish] --> K[dashboard]
```

1. **Sources** (`pipeline/sources/`): LinkedIn guest API, Greenhouse, Lever and Ashby boards for the watchlist in
   `profile/preferences.yaml`, Hacker News "Who is hiring", ycombinator.com/jobs, optional Adzuna.
2. **Dedupe** (`pipeline/dedupe.py`) against Supabase, or the local `state/` mirror when it is unreachable.
3. **Prefilter** (`pipeline/prefilter.py`): title include/exclude lists, excluded companies, allowed locations, and a
   cap on years of experience asked for.
4. **Score** (Claude): fit 0-100, reasons, caveats and cover-letter requirement for every remaining candidate.
5. **Select** (`pipeline.run select`): applies the run's max, min and mode and a fit floor of 40
   ([`runctx.py` L19](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/runctx.py#L19)).
6. **Tailor** (Claude): for each selected job, a `decisions.json` entry of library keys, in page order.
7. **Build** (`pipeline.run build`): validate, render LaTeX, compile with tectonic, count pages, trim toward one page.
8. **Publish**: upsert to Supabase, write `out/<date>/<HHMM>/` and `SUMMARY.md`.
9. You open the dashboard and apply by hand. Nothing is submitted for you.

## What Claude does and what code does

| Claude (routine instructions in [`CLAUDE.md`](CLAUDE.md)) | Python (`pipeline/`) |
| --- | --- |
| Scores each candidate posting and writes reasons and caveats | Fetches, dedupes, applies the hard prefilter rules |
| Chooses and orders bullets (by key), skills and courses (by name) per job | Parses the master resume into the library, validates every choice |
| Decides whether the leadership section applies and writes the reason | Renders LaTeX, compiles, trims toward one page and flags any that stay over, publishes |
| Writes a short cover letter (free text, outside the bullet gate) when the posting asks for one | Applies the run's cap and fit floor |

## Guardrails

- **Bullet-library gate.** See above:
  [`render.py` L17-L57](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/render.py#L17-L57).
  `render()` calls it again and raises `DecisionError`
  ([L102-L105](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/render.py#L102-L105)).
- **Validate everything before building anything.** `cmd_build` validates every decision first, writes
  `work/decision_problems.json`, and exits with status 2 so a bad decision cannot leave a half-built folder
  ([`run.py` L386-L400](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/run.py#L386-L400)).
- **Trim toward one page, flag any that stay over.** The resume is compiled and its pages counted; while it is over one
  page the steps in `trim_order` (coursework, a skills row, a project, leadership, last bullets down to a minimum) are
  applied in order. If the trims run out and it is still over, the PDF is kept and the result carries
  `over_one_page`, which the build log and `SUMMARY.md` report
  ([`build.py`](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/build.py#L41-L113); tests in
  [`tests/test_build.py`](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/tests/test_build.py#L24-L35)).
  Without tectonic it writes `.tex` only and marks the job uncompiled.
- **Rendered LaTeX must be balanced** (`brace_balance`, [`render.py` L153](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/render.py#L153)).
- **Leadership needs a stated reason** ([`render.py` L35-L39](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/render.py#L35-L39);
  test `test_leadership_requires_reason_and_renders_named_org`).
- **Only selected jobs are tailored; the cap is enforced in code.** Extra `tailored` entries are ignored and anything over
  the cap is cut to the top by fit ([`run.py` L374-L385](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/run.py#L374-L385)).
- **Hard prefilter rules** are code, not prompt: [`prefilter.py` L115-L129](https://github.com/yumad101/ai-job-pipeline/blob/sprint-build/pipeline/prefilter.py#L115-L129).
- **Privacy scan in tests.** `tests/test_no_private_data.py` fails on emails outside placeholder domains, phone
  numbers, API keys, JWTs, Supabase keys and similar in any tracked or not-yet-ignored text file and in the extracted
  text of PDFs. PNG screenshots are not scanned and are reviewed by eye.
- **Prompt-level rule, not code-enforced:** the routine only prepares materials and submits nothing (hard rule 5 in
  `CLAUDE.md`). The same goes for the leadership-section and verified-facts rules there.

## Dashboard (Job Quest)

A Next.js 16 app in [`dashboard/`](dashboard/) that reads Supabase: today's tailored resumes with fit score, reasons and
caveats, apply / hold / skip, resume download, a status board, run statistics and an apply streak. It is single-user
(magic-link sign-in, row-level security).

| War Room | Chronicle (invented demo numbers) | Tailored resume (committed sample PDF) | Mobile |
| --- | --- | --- | --- |
| ![War Room](docs/media/dashboard-war-room.png) | ![Chronicle](docs/media/dashboard-chronicle.png) | ![Tailored resume](docs/media/tailored-resume-sample.png) | ![Mobile](docs/media/dashboard-mobile.png) |

The three dashboard images are from `JOBQUEST_DEMO=1`; the resume image is the committed sample PDF
(`dashboard/demo/resumes/`). Demo mode serves an invented dataset committed in
[`dashboard/demo/`](dashboard/demo/) (fictional companies, invented scores, sample resumes built by the pipeline from
the sample master) and shows a "Demo data" label. Demo mode is dev-only, skips sign-in only in development, ignores
production builds, and disables the sprint buttons so it can never fire the real routine.

```
cd dashboard && npm install && JOBQUEST_DEMO=1 npm run dev
```

## Run it yourself

```
uv sync --extra dev                                                        # pytest is in the dev extra
uv run pytest
uv run python -m pipeline.run all --sources ats,hn --heuristic --dry-run   # smoke run, writes only local files
uv run python -m pipeline.run discover <slug>                              # which ATS a company uses
```

With no environment variables set, the pipeline runs offline-first on the `state/` mirror. Install
[tectonic](https://tectonic-typesetting.github.io/) to get PDFs. Every setting is an env var listed in
`.env.example`. To use it for yourself, replace the files in `profile/` (master resume, preferences, verified facts,
cover-letter voice). Cloud routine setup is in [`routine/README.md`](routine/README.md); the schema is in
`supabase/migrations/`.

## Run data stays out of this repo

`out/` and `state/` are gitignored here and are never committed. Keep run history only in a **private fork** that sets
`COMMIT_RUN_DATA=1` (after removing `out/` and `state/` from that fork's `.gitignore`); see `routine/README.md`. Never
`git add -f` ignored paths. `scripts/check-private.sh` is the maintainer's local gate: it greps every tracked or not-yet-ignored file, the extracted
text of every PDF, file names and git history for private values listed in a file kept outside the repo (PNG
screenshots are not scanned; they are reviewed by eye).

License: MIT (see `LICENSE`).
