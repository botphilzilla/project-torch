-- Billing follow-through and email. Run last, after memberships.sql, 2026_12_memberships_and_team_api.sql and 2026_12_torch_labs.sql.
-- It only adds, it can be run twice, and it drops nothing.
begin;

-- 1. When a Team ends, its keys and live links are marked paused; when it comes back they open again. Keys the owner revoked stay revoked.
-- (The API and the live pages also check the membership itself on every request, so nothing depends on this mark alone.)
alter table public.team_api_keys   add column if not exists paused boolean not null default false;
alter table public.team_one_sheets add column if not exists paused boolean not null default false;
create or replace function public.team_pause(t uuid) returns void language plpgsql security definer set search_path = public as $$
declare off boolean := paid_tier(t) < 3;
begin
  update team_api_keys   set paused = off where team_id = t and paused is distinct from off;
  update team_one_sheets set paused = off where team_id = t and paused is distinct from off;
end $$;
revoke execute on function public.team_pause(uuid) from public, anon, authenticated;
create or replace function public.team_pause_on_change() returns trigger language plpgsql security definer set search_path = public as $$
begin perform team_pause(case when tg_op = 'DELETE' then old.user_id else new.user_id end); return null; end $$;
revoke execute on function public.team_pause_on_change() from public, anon, authenticated;
create or replace trigger team_pause_on_change after insert or update or delete on public.memberships for each row execute function public.team_pause_on_change();
-- once a day, for a period that ran out without a message from Stripe
create or replace function public.team_pause_all() returns void language sql security definer set search_path = public as $$
  select team_pause(t.team_id) from (select team_id from team_api_keys union select team_id from team_one_sheets) t
$$;
revoke execute on function public.team_pause_all() from public, anon, authenticated;
grant execute on function public.team_pause_all() to service_role;

-- 2. Which mails a member wants. Alerts go to people who made a rule; the weekly ones only to people who switched them on.
alter table public.member_prefs add column if not exists alerts boolean not null default true;
alter table public.member_prefs add column if not exists digest boolean not null default false;

-- 3. What went out, so nobody gets the same mail twice. state: sending, sent, none (nothing to say), failed.
create table if not exists public.mail_log (
  user_id uuid not null references auth.users(id) on delete cascade,
  kind    text not null check (kind in ('alerts', 'briefing', 'pulse')),
  stamp   text not null check (length(stamp) <= 20), -- the chart day, or the week for weekly mails
  state   text not null default 'sending' check (state in ('sending', 'sent', 'none', 'failed')),
  tries   int not null default 1,
  at      timestamptz not null default now(),
  primary key (user_id, kind, stamp)
);
alter table public.mail_log enable row level security;
revoke all on public.mail_log from anon, authenticated;
grant select, insert, update, delete on public.mail_log to service_role;

-- 4. The next few people to write to. Each is marked "sending" in the same step, so two runs at once never pick the same person.
-- A mail service that said no is tried again up to 3 times. dry = look only, mark nobody.
create or replace function public.mail_queue(k text, st text, lim int, dry boolean default false)
returns table (uid uuid, email text, tier int, data jsonb) language plpgsql security definer set search_path = public as $$
declare need int := case k when 'briefing' then 1 else 2 end; ids uuid[];
begin
  if k not in ('alerts', 'briefing', 'pulse') then raise exception 'unknown kind'; end if;
  select array_agg(q.id) into ids from (
    select u.id from auth.users u left join member_prefs p on p.user_id = u.id left join mail_log l on l.user_id = u.id and l.kind = k and l.stamp = st
    where u.email is not null and u.email_confirmed_at is not null and (l.user_id is null or (l.state = 'failed' and l.tries < 3))
      and case k when 'briefing' then coalesce(p.briefing, false) when 'pulse' then coalesce(p.digest, false)
          else coalesce(p.alerts, true) and (exists (select 1 from watchlist_alert_rules r where r.user_id = u.id and r.active)
            or exists (select 1 from workspaces w where w.owner = u.id and jsonb_array_length(case when jsonb_typeof(w.data->'rules') = 'array' then w.data->'rules' else '[]' end) > 0)) end
      and member_tier(u.id, u.email::text) >= need
    order by u.id limit least(greatest(lim, 1), 50)) q;
  if ids is null then return; end if;
  if not dry then
    with got as (insert into mail_log as m (user_id, kind, stamp) select unnest(ids), k, st
      on conflict (user_id, kind, stamp) do update set state = 'sending', tries = m.tries + 1, at = now() where m.state = 'failed' and m.tries < 3 returning m.user_id)
    select array_agg(user_id) into ids from got;
    if ids is null then return; end if;
  end if;
  return query select u.id, u.email::text, member_tier(u.id, u.email::text), case k
    when 'alerts' then jsonb_build_object(
      'rules', coalesce((select jsonb_agg(to_jsonb(r) - 'user_id') from watchlist_alert_rules r where r.user_id = u.id and r.active), '[]'),
      'ws', (select jsonb_build_object('data', w.data, 'seen', w.seen) from workspaces w where w.owner = u.id))
    when 'briefing' then jsonb_build_object('follows', coalesce((select jsonb_agg(f.artist_slug) from (select artist_slug from user_follows where user_id = u.id order by followed_at desc limit 8) f), '[]'))
    else '{}' end
  from auth.users u where u.id = any(ids) order by u.id;
end $$;
revoke execute on function public.mail_queue(text, text, int, boolean) from public, anon, authenticated;
grant execute on function public.mail_queue(text, text, int, boolean) to service_role;

-- 5. After one person: note the result and, if it went well, where their rules stand now. A failed mail leaves the rules as they
-- were, so the next try says the same thing. vals = { rule id: value }.
create or replace function public.mail_done(who uuid, k text, st text, result text, vals jsonb default '{}', went uuid[] default '{}', seen_now jsonb default null)
returns void language plpgsql security definer set search_path = public as $$
begin
  update mail_log set state = result, at = now() where user_id = who and kind = k and stamp = st;
  if result = 'failed' then return; end if;
  update watchlist_alert_rules r set last_value = (v.value)::int, last_sent_at = case when r.id = any(went) then now() else r.last_sent_at end
    from jsonb_each_text(coalesce(vals, '{}')) v where r.id = v.key::uuid and r.user_id = who;
  if seen_now is not null then update workspaces set seen = seen_now where owner = who; end if;
end $$;
revoke execute on function public.mail_done(uuid, text, text, text, jsonb, uuid[], jsonb) from public, anon, authenticated;
grant execute on function public.mail_done(uuid, text, text, text, jsonb, uuid[], jsonb) to service_role;

-- 6. The unsubscribe link. The server checks the link's signature first.
create or replace function public.mail_stop(who uuid, k text) returns void language sql security definer set search_path = public as $$
  insert into member_prefs (user_id, alerts, briefing, digest) values (who, k <> 'alerts', false, false)
  on conflict (user_id) do update set alerts = member_prefs.alerts and k <> 'alerts', briefing = member_prefs.briefing and k <> 'briefing', digest = member_prefs.digest and k <> 'pulse', updated_at = now()
$$;
revoke execute on function public.mail_stop(uuid, text) from public, anon, authenticated;
grant execute on function public.mail_stop(uuid, text) to service_role;
commit;
