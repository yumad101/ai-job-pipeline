-- Job Quest schema. Single user; the routine writes with the service key, the dashboard reads as the signed-in user.
create type job_status as enum ('new','queued','applied','skipped','rejected','interview','offer');

create table if not exists runs (
  id text primary key,
  started_at timestamptz not null default now(),
  finished_at timestamptz,
  source_stats jsonb default '{}'::jsonb,
  fetched int default 0, deduped int default 0, prefiltered int default 0,
  scored int default 0, tailored int default 0, overflow_count int default 0,
  errors jsonb default '[]'::jsonb
);

create table if not exists jobs (
  id text primary key,                         -- source:source_id
  source text not null,
  source_id text not null,
  canonical_key text not null,
  jd_hash text,
  company text not null,
  company_slug text not null,
  title text not null,
  location text default '',
  remote boolean default false,
  url text, apply_url text,
  posted_at timestamptz,
  first_seen_at timestamptz not null default now(),
  salary_min int, salary_max int,
  applicants text default '',
  criteria jsonb default '{}'::jsonb,
  jd_text text default '',
  jd_excerpt text default '',
  fit_score int,
  fit_reasons jsonb default '[]'::jsonb,
  caveats jsonb default '[]'::jsonb,
  track text,
  requires_cover_letter text default 'no',
  tailored boolean default false,
  resume_path text, cover_letter_path text,
  tailoring_notes text,
  status job_status not null default 'new',
  run_id text references runs(id),
  updated_at timestamptz not null default now()
);
create index if not exists jobs_canonical_key_idx on jobs (canonical_key);
create index if not exists jobs_company_slug_idx on jobs (company_slug);
create index if not exists jobs_first_seen_idx on jobs (first_seen_at desc);
create index if not exists jobs_status_idx on jobs (status);

create table if not exists job_events (
  id bigserial primary key,
  job_id text not null references jobs(id) on delete cascade,
  event text not null,                         -- applied | skipped | rejected | interview | offer | tailor_requested | note
  at timestamptz not null default now(),
  note text
);
create index if not exists job_events_job_idx on job_events (job_id, at desc);

create table if not exists duplicates (
  id bigserial primary key,
  job_id text not null,
  matched_job_id text,
  method text not null,
  at timestamptz not null default now()
);

create table if not exists companies (
  name text primary key,
  ats_type text not null,
  slug text not null,
  enabled boolean default true
);

create table if not exists tailor_requests (
  id bigserial primary key,
  job_id text not null references jobs(id) on delete cascade,
  requested_at timestamptz not null default now(),
  fulfilled_at timestamptz
);

-- keep status history in sync: any status change becomes an event
create or replace function log_status_change() returns trigger language plpgsql as $$
begin
  if tg_op = 'UPDATE' and new.status is distinct from old.status then
    insert into job_events (job_id, event) values (new.id, new.status::text);
  end if;
  new.updated_at := now();
  return new;
end $$;
drop trigger if exists jobs_status_trg on jobs;
create trigger jobs_status_trg before update on jobs for each row execute function log_status_change();

-- RLS: only authenticated users (it's a single-user app) can read/write; the service key bypasses RLS.
alter table jobs enable row level security;
alter table runs enable row level security;
alter table job_events enable row level security;
alter table duplicates enable row level security;
alter table companies enable row level security;
alter table tailor_requests enable row level security;
create policy "auth read jobs" on jobs for select to authenticated using (true);
create policy "auth update jobs" on jobs for update to authenticated using (true) with check (true);
create policy "auth read runs" on runs for select to authenticated using (true);
create policy "auth rw events" on job_events for all to authenticated using (true) with check (true);
create policy "auth read dups" on duplicates for select to authenticated using (true);
create policy "auth rw companies" on companies for all to authenticated using (true) with check (true);
create policy "auth rw tailor" on tailor_requests for all to authenticated using (true) with check (true);

-- XP view for the dashboard
create or replace view xp_ledger as
select e.id, e.job_id, e.at, e.event,
  case e.event when 'applied' then 10 + coalesce(j.fit_score,0)/10
               when 'interview' then 50 when 'offer' then 200
               when 'skipped' then 1 else 0 end as xp
from job_events e join jobs j on j.id = e.job_id;
