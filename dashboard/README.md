# Job Quest (dashboard)

Next.js 16 app for the job pipeline in this repo. Reads Supabase (project from `NEXT_PUBLIC_SUPABASE_URL`), serves resume PDFs from the
private `resumes` Storage bucket, and can start a sprint run of the cloud routine.

- **War Room** (`/`): tailored jobs waiting, Apply (opens the posting and marks it applied, +XP), resume download, skip; "Lesser Prey" = scored but untailored fits.
- **Campaign** (`/campaign`): status board (forged → sent → summoned → crowned / fallen).
- **Chronicle** (`/chronicle`): totals, applications per day, fit distribution, recent runs.
- **Sigils** (`/sigils`): rank ladder, streak grid, badges.
- **Summon sprint** (header): max / at least / locations / source / lookback → the routine's `/fire` endpoint.

Single user: magic-link sign-in; `proxy.ts` signs out anyone but `ALLOWED_EMAIL`, and Postgres RLS only returns rows to that
email (`supabase/migrations/0002_owner_rls_storage.sql`; set the owner email there before applying it).

## Env
See `.env.example`. `ROUTINE_FIRE_URL` / `ROUTINE_FIRE_TOKEN` come from the routine's API trigger (claude.ai/code → the routine → API trigger).

## Local
```
npm install
JOBQUEST_DEMO=1 npm run dev       # committed sample dataset (dashboard/demo/), no sign-in, dev only; sprints disabled
JOBQUEST_DEMO=local npm run dev   # preview your own ../out and ../state without signing in (dev only)
npm run dev                   # real data: sign in with the magic link
```

## Deploy (Vercel)
Project root directory `dashboard`. `vercel.json` skips builds when a commit doesn't touch this folder (for example a private
fork's daily run-data commits). Supabase Auth → URL configuration must allow `https://<domain>/auth/callback`.
