-- Torch private beta, Dec 18 2026: access is now Cloudflare Access (approved emails + one-time code).
-- Invite codes are retired. The site logs each page view by the tester's login email.
-- Paste into Supabase > SQL Editor > New query, then press Run. Safe to run again.
-- See activity: Table Editor > beta_tester_activity (one row per tester) or beta_events (every page view).

create or replace function public.beta_seen(e text, p text, s text default null)
returns boolean language plpgsql security definer set search_path = public as $$
begin
  if e is null or lower(trim(e)) !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or length(e) > 200 then return false; end if;
  insert into public.beta_events (code, page, screen)
    values (lower(trim(e)), left(coalesce(p, ''), 200), left(coalesce(s, ''), 40));
  return true;
end $$;
revoke all on function public.beta_seen(text, text, text) from public;
grant execute on function public.beta_seen(text, text, text) to anon, authenticated;

drop view if exists public.beta_tester_activity;
create view public.beta_tester_activity as
  select e.code                      as email,
         count(*)                    as page_views,
         count(distinct date(e.at))  as days_active,
         min(e.at)                   as first_seen,
         max(e.at)                   as last_seen,
         (select string_agg(page, ', ' order by n desc) from (
            select page, count(*) n from public.beta_events x where x.code = e.code
            group by page order by n desc limit 5) t) as top_pages
  from public.beta_events e
  where e.code like '%@%'
  group by e.code
  order by last_seen desc;
revoke all on public.beta_tester_activity from anon, authenticated;

-- Retire the old invite-code functions (the site no longer calls them).
update public.beta_invites set active = false;
notify pgrst, 'reload schema';
