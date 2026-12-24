-- Single-owner access, safer view/function settings, and a private bucket for resume PDFs.

-- 1. Replace "any authenticated user" policies with owner-only policies.
do $$
declare r record;
begin
  for r in select policyname, tablename from pg_policies
           where schemaname = 'public' and tablename in ('jobs','runs','job_events','duplicates','companies','tailor_requests')
  loop
    execute format('drop policy %I on public.%I', r.policyname, r.tablename);
  end loop;
end $$;

-- Replace owner@example.com with the email you sign in to the dashboard with before applying this migration.
create or replace function public.is_owner() returns boolean
language sql stable security invoker set search_path = '' as $$
  select coalesce((auth.jwt() ->> 'email') = 'owner@example.com', false)
$$;

create policy "owner read jobs"     on public.jobs            for select to authenticated using (public.is_owner());
create policy "owner update jobs"   on public.jobs            for update to authenticated using (public.is_owner()) with check (public.is_owner());
create policy "owner read runs"     on public.runs            for select to authenticated using (public.is_owner());
create policy "owner rw events"     on public.job_events      for all    to authenticated using (public.is_owner()) with check (public.is_owner());
create policy "owner read dups"     on public.duplicates      for select to authenticated using (public.is_owner());
create policy "owner rw companies"  on public.companies       for all    to authenticated using (public.is_owner()) with check (public.is_owner());
create policy "owner rw tailor"     on public.tailor_requests for all    to authenticated using (public.is_owner()) with check (public.is_owner());

-- 2. Views run with the caller's permissions (otherwise they bypass RLS); pin the trigger's search_path.
alter view public.xp_ledger set (security_invoker = true);
alter function public.log_status_change() set search_path = public;

-- 3. Private bucket for resumes and cover letters; the owner can read, the pipeline writes with the service key.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('resumes', 'resumes', false, 5242880, array['application/pdf','text/markdown','application/x-tex','text/plain'])
on conflict (id) do nothing;

create policy "owner read resumes" on storage.objects for select to authenticated
  using (bucket_id = 'resumes' and public.is_owner());
