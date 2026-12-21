-- TORCH beta insights (Philip, Dec 21): a private page at torchcharts.com/#admin-beta that only the admin account
-- (philipjrood@gmail.com, signed in as a Torchbearer) can open. Everything comes from one function that checks the
-- signed-in email first and refuses anyone else, so the data never leaves the database for other people.
-- Paste into Supabase > SQL Editor > New query, then press Run. Safe to run again.

create or replace function public.torch_is_admin()
returns boolean language sql stable security definer set search_path = public, auth as $$
  select exists (select 1 from auth.users u
                 where u.id = auth.uid() and lower(u.email) = 'philipjrood@gmail.com' and u.email_confirmed_at is not null)
$$;
revoke all on function public.torch_is_admin() from public;
grant execute on function public.torch_is_admin() to authenticated;

create or replace function public.beta_insights()
returns jsonb language plpgsql stable security definer set search_path = public, auth as $$
declare r jsonb;
begin
  if not public.torch_is_admin() then
    raise exception 'admin only' using errcode = '42501';
  end if;
  with
  req as (select lower(email) e, max(created_at) at, (array_agg(data order by created_at desc))[1] d
          from submissions where kind = 'Torch beta access request' and email is not null group by 1),
  nda as (select lower(email) e, min(created_at) at, count(*) n
          from submissions where kind = 'Torch beta NDA signed' and email is not null group by 1),
  ev as (select lower(code) e, count(*) views, count(distinct (at at time zone 'America/Chicago')::date) days,
                count(*) filter (where at > now() - interval '7 days') views7, min(at) first_seen, max(at) last_seen
         from beta_events where code like '%@%' group by 1),
  pg as (select e, jsonb_agg(jsonb_build_array(page, n) order by n desc) top
         from (select lower(code) e, page, count(*) n,
                      row_number() over (partition by lower(code) order by count(*) desc) rn
               from beta_events where code like '%@%' group by 1, 2) x where rn <= 8 group by e),
  sub as (select lower(email) e,
                 count(*) filter (where kind ilike '%feedback%') feedback,
                 count(*) filter (where kind ilike '%survey%') surveys
          from submissions where email is not null group by 1),
  usr as (select lower(u.email) e, u.id, u.created_at, u.last_sign_in_at from auth.users u),
  act as (select usr.e, t.name tb,
                 (select count(*) from follows f where f.user_id = usr.id) follows,
                 (select count(*) from song_votes v where v.user_id = usr.id) votes,
                 (select count(*) from testimonies s where s.user_id = usr.id) testimonies,
                 (select count(*) from reviews w where w.user_id = usr.id) ratings,
                 (select count(*) from game_scores g where g.user_id = usr.id) games,
                 usr.last_sign_in_at
          from usr left join torchbearers t on t.user_id = usr.id),
  ppl as (select e from req union select e from nda union select e from ev)
  select jsonb_build_object(
    'asof', now(),
    'testers', coalesce((select jsonb_agg(jsonb_build_object(
        'email', p.e,
        'name', coalesce(req.d->>'Name', req.d->>'name', req.d->>'Full name', ''),
        'role', coalesce(req.d->>'Role', req.d->>'role', ''),
        'where', coalesce(req.d->>'Location', req.d->>'location', req.d->>'Country', req.d->>'country', ''),
        'requested', req.at, 'nda', nda.at,
        'views', coalesce(ev.views, 0), 'views7', coalesce(ev.views7, 0), 'days', coalesce(ev.days, 0),
        'first', ev.first_seen, 'last', ev.last_seen, 'pages', coalesce(pg.top, '[]'::jsonb),
        'feedback', coalesce(sub.feedback, 0), 'surveys', coalesce(sub.surveys, 0),
        'account', act.tb, 'signin', act.last_sign_in_at, 'follows', coalesce(act.follows, 0),
        'votes', coalesce(act.votes, 0), 'testimonies', coalesce(act.testimonies, 0),
        'ratings', coalesce(act.ratings, 0), 'games', coalesce(act.games, 0))
        order by ev.last_seen desc nulls last)
      from ppl p left join req on req.e = p.e left join nda on nda.e = p.e left join ev on ev.e = p.e
      left join pg on pg.e = p.e left join sub on sub.e = p.e left join act on act.e = p.e), '[]'::jsonb),
    'pages', coalesce((select jsonb_agg(jsonb_build_array(page, n, u) order by n desc) from (
        select page, count(*) n, count(distinct lower(code)) u from beta_events where code like '%@%'
        group by page order by count(*) desc limit 25) x), '[]'::jsonb),
    'daily', coalesce((select jsonb_agg(jsonb_build_array(d, n, u) order by d) from (
        select (at at time zone 'America/Chicago')::date d, count(*) n, count(distinct lower(code)) u
        from beta_events where code like '%@%' and at > now() - interval '30 days' group by 1) x), '[]'::jsonb),
    'recent', coalesce((select jsonb_agg(jsonb_build_array(lower(code), page, at) order by at desc) from (
        select code, page, at from beta_events where code like '%@%' order by at desc limit 60) x), '[]'::jsonb),
    'notes', coalesce((select jsonb_agg(jsonb_build_object('kind', kind, 'email', email, 'at', created_at, 'data', data, 'page', page)
        order by created_at desc) from (
        select * from submissions where kind ilike '%feedback%' or kind ilike '%survey%'
        order by created_at desc limit 100) x), '[]'::jsonb),
    'site', jsonb_build_object(
        'torchbearers', (select count(*) from torchbearers), 'follows', (select count(*) from follows),
        'votes', (select count(*) from song_votes), 'testimonies', (select count(*) from testimonies),
        'ratings', (select count(*) from reviews), 'games', (select count(*) from game_scores),
        'newsletter', (select count(*) from newsletter where subscribed))
  ) into r;
  return r;
end $$;
revoke all on function public.beta_insights() from public;
grant execute on function public.beta_insights() to authenticated;
notify pgrst, 'reload schema';
