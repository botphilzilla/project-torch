-- Torch private beta: what each tester does, and switching a tester off.
-- Paste into Supabase > SQL Editor > New query, then press Run. Safe to run again. Run beta.sql first.
--
-- How to use it:
--   * Give every tester their own code: Table Editor > beta_invites > Insert row (code, name, email).
--   * See activity: Table Editor > beta_tester_activity (one row per tester) or beta_events (every page view).
--   * Revoke a tester: Table Editor > beta_invites > set active = false. They are sent back to the
--     beta sign-up page the next time they open or move around the site.

-- 1. Every page a tester opens.
create table if not exists public.beta_events (
  id      bigint generated always as identity primary key,
  code    text not null,
  page    text,
  screen  text,
  at      timestamptz not null default now()
);
create index if not exists beta_events_code_at on public.beta_events (code, at desc);
alter table public.beta_events enable row level security;
-- No policies: nobody can read or write this table from the site. Only beta_ping below writes to it.

-- 2. The site calls this on every page view. It logs the view and answers "is this tester still allowed in?".
create or replace function public.beta_ping(c text, p text, s text default null)
returns boolean language plpgsql security definer set search_path = public as $$
declare ok boolean;
begin
  select exists (select 1 from public.beta_invites where upper(code) = upper(trim(c)) and active) into ok;
  if ok then
    insert into public.beta_events (code, page, screen)
      values (upper(trim(c)), left(coalesce(p, ''), 200), left(coalesce(s, ''), 40));
  end if;
  return ok;
end $$;
revoke all on function public.beta_ping(text, text, text) from public;
grant execute on function public.beta_ping(text, text, text) to anon, authenticated;

-- 3. One row per tester, for Philip in the Table Editor (not readable from the site).
create or replace view public.beta_tester_activity as
  select i.code, i.name, i.email, i.active,
         count(e.id)                         as page_views,
         count(distinct date(e.at))          as days_active,
         min(e.at)                           as first_seen,
         max(e.at)                           as last_seen,
         (select string_agg(page, ', ' order by n desc) from (
            select page, count(*) n from public.beta_events x where x.code = upper(i.code)
            group by page order by n desc limit 5) t) as top_pages
  from public.beta_invites i
  left join public.beta_events e on e.code = upper(i.code)
  group by i.code, i.name, i.email, i.active
  order by last_seen desc nulls last;
revoke all on public.beta_tester_activity from anon, authenticated;

notify pgrst, 'reload schema';
