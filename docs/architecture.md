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
  G -- unknown key, skill or course --> X[build rejected, exit 2]
  G -- all keys in library --> R[render .tex]
  R --> B[tectonic compile]
  B --> O{one page?}
  O -- no --> TR[trim in trim_order] --> R
  O -- yes --> PUB[publish<br/>Supabase + out/date/ + SUMMARY.md]
  PUB --> DASH[Job Quest dashboard]
  DASH --> H[You apply by hand]
```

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
