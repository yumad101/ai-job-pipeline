# Architecture

One run of the pipeline, from sources to the dashboard. Boxes marked **Claude** are judgment steps done by the
scheduled Claude Code routine; the rest is deterministic Python in `pipeline/`.

```mermaid
flowchart LR
  subgraph Sources
    A1[LinkedIn guest API]
    A2[Greenhouse / Lever / Ashby boards]
    A3[Hacker News Who is hiring]
    A4[ycombinator.com/jobs, Adzuna]
  end
  A1 & A2 & A3 & A4 --> F[fetch]
  F --> D[dedupe<br/>Supabase or state/ mirror]
  D --> P[prefilter<br/>title, company, location, years rules]
  P --> S["score every candidate<br/>(Claude: fit 0-100, reasons, caveats)"]
  S --> SEL[select<br/>run max/min, fit floor 40]
  SEL --> T["tailor<br/>(Claude picks bullet keys from the library)"]
  T --> G{{"validation gate<br/>render.validate"}}
  G -- any rejection reason below --> X[build rejected, exit 2<br/>work/decision_problems.json]
  G -- all keys in library --> R[render .tex]
  R --> B[tectonic compile]
  B --> O{one page?}
  O -- no --> TR[trim in trim_order] --> R
  TR -- trims exhausted, still over --> FL[PDF kept, flagged over_one_page<br/>build log + SUMMARY.md]
  FL --> PUB
  O -- yes --> PUB[publish<br/>Supabase + out/date/ + SUMMARY.md]
  PUB --> DASH[Job Quest dashboard]
  DASH --> H[You apply by hand]
```

## What the validation gate rejects

`validate()` in `pipeline/render.py` returns every problem it finds; any problem stops the build before rendering:

- an entry (experience, project or leadership) that is not in the library;
- a bullet key that is not in the library or does not belong to that entry;
- a leadership section without a `reason`;
- a course that is not in the master's coursework list;
- a skills row that is not `[label, [items]]`;
- a skills-row label that is not one of the master's skills-row labels (case-insensitive);
- a skill item that is not on the master's skills lines (case-insensitive);
- a decision with no experience bullets at all.

`render()` also raises if the generated LaTeX has unbalanced braces. Cover letters are free text and are not covered by
the gate.

Component view:

```mermaid
flowchart TB
  CRON[Scheduled Claude Code routine] -->|runs CLAUDE.md steps| CLI["python -m pipeline.run"]
  CLI --> LIB[resume_lib.load_library<br/>parses profile/master_resume.tex]
  CLI --> VAL[render.validate]
  LIB --> VAL
  CLI --> DB[(Supabase)]
  CLI --> FS[out/ and state/ on disk]
  DB --> UI[dashboard/ Next.js]
```
