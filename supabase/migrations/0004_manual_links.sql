-- Manual sprints: links the owner pastes into the dashboard. The dashboard inserts them (owner only),
-- fires the routine with `manual=<request_id>`, and the pipeline (service key) writes back each outcome.

create table if not exists public.manual_links (
  id          uuid primary key default gen_random_uuid(),
  request_id  uuid not null,
  created_at  timestamptz not null default now(),
  url         text not null,
  url_norm    text not null,
  jd_text     text,                          -- pasted description, for sites the routine can't read
  status      text not null default 'pending' check (status in ('pending', 'done', 'duplicate', 'failed')),
  job_id      text,                          -- the jobs.id it became (or matched)
  run_id      text,                          -- plain text: the run row is written at publish time
  note        text
);

create index if not exists manual_links_request_idx on public.manual_links (request_id);
create index if not exists manual_links_url_norm_idx on public.manual_links (url_norm);

alter table public.manual_links enable row level security;

create policy "owner read manual links"   on public.manual_links for select to authenticated using (public.is_owner());
create policy "owner insert manual links" on public.manual_links for insert to authenticated with check (public.is_owner());
-- lets the dashboard withdraw a request whose routine call failed, so the links can be sent again
create policy "owner delete manual links" on public.manual_links for delete to authenticated using (public.is_owner());
