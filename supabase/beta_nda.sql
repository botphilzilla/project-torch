-- Torch private beta, Dec 19 2026: remember who already signed the NDA, on any device or browser.
-- The site asks this with the tester's Cloudflare Access login email, so a tester who signed once
-- never sees the NDA again (new phone, new browser, cleared history or Safari's 7-day cleanup).
-- Paste into Supabase > SQL Editor > New query, then press Run. Safe to run again.

create or replace function public.beta_nda_signed(e text)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.submissions s
    where s.kind = 'Torch beta NDA signed'
      and e is not null and length(e) <= 200
      and (lower(trim(s.email)) = lower(trim(e)) or lower(trim(s.data->>'login_email')) = lower(trim(e)))
  );
$$;
revoke all on function public.beta_nda_signed(text) from public;
grant execute on function public.beta_nda_signed(text) to anon, authenticated;

-- Beta access requests, newest first (Table Editor > beta_requests). Private: not readable by the site.
drop view if exists public.beta_requests;
create view public.beta_requests as
  select s.created_at, s.email, s.data->>'name' as name, s.data
  from public.submissions s
  where s.kind = 'Torch beta access request'
  order by s.created_at desc;
revoke all on public.beta_requests from anon, authenticated;
notify pgrst, 'reload schema';
