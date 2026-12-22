-- TORCH memberships, part 2: Founding numbers and streaks, "I Was Here First" records, alert rules, live team one-sheets,
-- the Team API and white-label embeds. Run supabase/memberships.sql first.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run.
-- It only adds: eight new tables, their functions, and one trigger on the memberships table. Nothing is removed and no
-- existing table, row or function is changed. Safe to run again.
-- "team_id" is the Team owner's user id, the same as team_seats.owner and team_settings.owner.
begin;

-- 1. Founding number and streak. Numbers go out in order, on the first PAID period (a free trial doesn't use one up), and
--    are kept for good. If a membership lapses the number stays and the streak starts over.
create table if not exists public.member_badges (
  user_id       uuid primary key references auth.users(id) on delete cascade,
  founding_no   int unique check (founding_no > 0),
  member_since  timestamptz not null default now(),
  streak_start  timestamptz,
  created_at    timestamptz not null default now()
);
alter table public.member_badges enable row level security;
revoke all on public.member_badges from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'member_badges' and policyname = 'badges: read own') then
  create policy "badges: read own" on public.member_badges for select to authenticated using (user_id = auth.uid());
end if; end $$;
grant select on public.member_badges to authenticated;

create or replace function public.member_badge_issue() returns trigger
language plpgsql security definer set search_path = public as $$
declare was boolean := false; paid boolean := new.tier >= 1 and new.status in ('active', 'past_due');
begin
  if tg_op = 'UPDATE' then was := old.tier >= 1 and old.status in ('active', 'past_due'); end if;
  if paid and not was then
    perform pg_advisory_xact_lock(hashtext('founding_no'));
    insert into member_badges (user_id, founding_no, streak_start)
      values (new.user_id, (select coalesce(max(founding_no), 0) + 1 from member_badges), now())
      on conflict (user_id) do update set streak_start = now();
  elsif was and not paid then
    update member_badges set streak_start = null where user_id = new.user_id;
  end if;
  return new;
end $$;
revoke execute on function public.member_badge_issue() from public, anon, authenticated;
create or replace trigger member_badge_issue after insert or update of tier, status on public.memberships
  for each row execute function public.member_badge_issue();

-- What a visitor may see on a profile: the number and months in a row, only if that member shows their founding badge.
create or replace function public.member_card(uid uuid) returns table (founding_no int, months int)
language sql stable security definer set search_path = public as $$
  select b.founding_no, case when b.streak_start is null then 0 else 1 + (extract(year from age(now(), b.streak_start)) * 12 + extract(month from age(now(), b.streak_start)))::int end
  from member_badges b join member_looks l on l.user_id = b.user_id and l.founder where b.user_id = uid
$$;
revoke execute on function public.member_card(uuid) from public;
grant execute on function public.member_card(uuid) to anon, authenticated;

-- 2. "I Was Here First": the server writes the time and the rank, so nobody can backdate a follow. People read and remove their own.
create table if not exists public.user_follows (
  user_id        uuid not null references auth.users(id) on delete cascade,
  artist_slug    text not null check (artist_slug ~ '^[^\s,/~]{1,80}$'),
  followed_at    timestamptz not null default now(),
  rank_at_follow int check (rank_at_follow > 0), -- empty = not ranked that day
  primary key (user_id, artist_slug)
);
alter table public.user_follows enable row level security;
revoke all on public.user_follows from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'user_follows' and policyname = 'first: read own') then
  create policy "first: read own" on public.user_follows for select to authenticated using (user_id = auth.uid());
end if; end $$;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'user_follows' and policyname = 'first: remove own') then
  create policy "first: remove own" on public.user_follows for delete to authenticated using (user_id = auth.uid());
end if; end $$;
grant select, delete on public.user_follows to authenticated;

-- 3. Weekly Fan Briefing: off until a member turns it on.
create table if not exists public.member_prefs (
  user_id    uuid primary key default auth.uid() references auth.users(id) on delete cascade,
  briefing   boolean not null default false,
  updated_at timestamptz not null default now()
);
alter table public.member_prefs enable row level security;
revoke all on public.member_prefs from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'member_prefs' and policyname = 'prefs: own') then
  create policy "prefs: own" on public.member_prefs for all to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid() and (briefing = false or my_tier() >= 1));
end if; end $$;
grant select, insert, update on public.member_prefs to authenticated;

-- 4. Alert rules on watchlists (Pro and Team). last_value and last_sent_at belong to the email worker.
create table if not exists public.watchlist_alert_rules (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null default auth.uid() references auth.users(id) on delete cascade,
  target_type  text not null check (target_type in ('artist', 'song', 'album')),
  target_id    text not null check (length(target_id) between 1 and 160),
  rule_type    text not null check (rule_type in ('enters_top_50', 'jumps_spots', 'new_church_adds')),
  threshold    int not null check (threshold between 1 and 1000),
  active       boolean not null default true,
  last_value   int,
  last_sent_at timestamptz,
  created_at   timestamptz not null default now(),
  unique (user_id, target_type, target_id, rule_type)
);
create index if not exists watchlist_alert_rules_active on public.watchlist_alert_rules (user_id) where active;
create or replace function public.alert_rule_cap() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  perform pg_advisory_xact_lock(hashtext('rules' || new.user_id::text));
  if (select count(*) from watchlist_alert_rules where user_id = new.user_id) >= 100 then raise exception 'Up to 100 alert rules'; end if;
  return new;
end $$;
revoke execute on function public.alert_rule_cap() from public, anon, authenticated;
create or replace trigger alert_rule_cap before insert on public.watchlist_alert_rules for each row execute function public.alert_rule_cap();
alter table public.watchlist_alert_rules enable row level security;
revoke all on public.watchlist_alert_rules from anon, authenticated;
do $$ begin if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'watchlist_alert_rules' and policyname = 'rules: own') then
  create policy "rules: own" on public.watchlist_alert_rules for all to authenticated using (user_id = auth.uid())
    with check (user_id = auth.uid() and (not active or my_tier() >= 2));
end if; end $$;
grant select, delete on public.watchlist_alert_rules to authenticated;
grant insert (target_type, target_id, rule_type, threshold, active), update (threshold, active) on public.watchlist_alert_rules to authenticated;

-- 5. The Team's public address (torchcharts.com/p/<slug>/...) and the websites its embeds and browser calls may run on.
create table if not exists public.team_profiles (
  team_id         uuid primary key references auth.users(id) on delete cascade,
  slug            text not null unique check (slug ~ '^[a-z0-9](-?[a-z0-9]){2,39}$' and slug not in ('demo', 'demo-paused', 'torch', 'team', 'roster', 'admin', 'api')),
  allowed_origins text[] not null default '{}' check (cardinality(allowed_origins) <= 3),
  updated_at      timestamptz not null default now()
);
alter table public.team_profiles enable row level security;
revoke all on public.team_profiles from anon, authenticated; -- read and written by functions/api/team.js only

-- 6. Live one-sheets: 1 artist, or a tour package of 3 to 5. The numbers are never stored here, they are read fresh at every open.
create table if not exists public.team_one_sheets (
  id            uuid primary key default gen_random_uuid(),
  team_id       uuid not null references auth.users(id) on delete cascade,
  slug          text not null check (slug ~ '^[a-z0-9](-?[a-z0-9]){0,79}$'),
  artist_slugs  text[] not null check (cardinality(artist_slugs) in (1, 3, 4, 5)),
  brand_color   text not null default '#C2410C' check (brand_color ~ '^#[0-9A-Fa-f]{6}$'),
  logo_url      text not null default '' check (length(logo_url) <= 300000 and (logo_url = '' or logo_url ~ '^data:image/(png|webp|jpeg);base64,[A-Za-z0-9+/=]+$')),
  footer_text   text not null default '' check (length(footer_text) <= 90),
  agent_contact jsonb not null default '{}' check (length(agent_contact::text) <= 600),
  is_active     boolean not null default true,
  opens         int not null default 0,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (team_id, slug)
);
alter table public.team_one_sheets enable row level security;
revoke all on public.team_one_sheets from anon, authenticated; -- functions/api/team.js only

-- 7. Team API keys. Only a SHA-256 fingerprint of the key is stored. TORCH shows the key once and cannot show it again.
create table if not exists public.team_api_keys (
  id                 uuid primary key default gen_random_uuid(),
  team_id            uuid not null references auth.users(id) on delete cascade,
  label              text not null default '' check (length(label) <= 60),
  key_prefix         text not null check (key_prefix ~ '^torch_live_[A-Za-z0-9]{4}$'),
  key_hash           text not null unique check (key_hash ~ '^[0-9a-f]{64}$'),
  allowed_origins    text[] not null default '{}' check (cardinality(allowed_origins) <= 3),
  rate_limit_per_min int not null default 60 check (rate_limit_per_min between 1 and 600),
  terms_accepted_at  timestamptz not null,
  last_used_at       timestamptz,
  is_active          boolean not null default true,
  created_at         timestamptz not null default now()
);
create index if not exists team_api_keys_team on public.team_api_keys (team_id);
create or replace function public.team_key_cap() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not new.is_active then return new; end if;
  perform pg_advisory_xact_lock(hashtext('keys' || new.team_id::text));
  if (select count(*) from team_api_keys where team_id = new.team_id and is_active and id <> new.id) >= 2 then raise exception 'Up to 2 active keys'; end if;
  return new;
end $$;
revoke execute on function public.team_key_cap() from public, anon, authenticated;
create or replace trigger team_key_cap before insert or update of is_active on public.team_api_keys for each row execute function public.team_key_cap();
alter table public.team_api_keys enable row level security;
revoke all on public.team_api_keys from anon, authenticated; -- functions/api/team.js only, which never sends the fingerprint out

-- Requests per key per minute: the speed limit, and the counts the Team sees. Rows older than a week are cleared as new ones come in.
create table if not exists public.team_api_usage (
  key_id uuid not null references public.team_api_keys(id) on delete cascade,
  minute timestamptz not null,
  n      int not null default 0,
  over   int not null default 0, -- turned away for going too fast
  primary key (key_id, minute)
);
alter table public.team_api_usage enable row level security;
revoke all on public.team_api_usage from anon, authenticated;

-- One call per API request: finds the key, checks the Team is paid up, counts the request.
-- state: 'ok' | 'none' (no such key, or revoked) | 'unpaid' | 'slow' (over the limit)
create or replace function public.team_key_use(h text) returns table (state text, team uuid, origins text[], max_per_min int, used int)
language plpgsql volatile security definer set search_path = public as $$
declare k team_api_keys; m timestamptz := date_trunc('minute', now()); c int;
begin
  select * into k from team_api_keys where key_hash = h and is_active;
  if not found then return query select 'none', null::uuid, null::text[], 0, 0; return; end if;
  if paid_tier(k.team_id) <> 3 then return query select 'unpaid', k.team_id, k.allowed_origins, k.rate_limit_per_min, 0; return; end if;
  insert into team_api_usage as u (key_id, minute, n) values (k.id, m, 1) on conflict (key_id, minute) do update set n = u.n + 1 returning u.n into c;
  if c = 1 then
    update team_api_keys set last_used_at = now() where id = k.id;
    delete from team_api_usage where key_id = k.id and minute < now() - interval '7 days';
  end if;
  if c > k.rate_limit_per_min then
    update team_api_usage set over = over + 1 where key_id = k.id and minute = m;
    return query select 'slow', k.team_id, k.allowed_origins, k.rate_limit_per_min, c; return;
  end if;
  return query select 'ok', k.team_id, k.allowed_origins, k.rate_limit_per_min, c;
end $$;
revoke execute on function public.team_key_use(text) from public, anon, authenticated;
grant execute on function public.team_key_use(text) to service_role;

-- Everything a live page or embed needs about one Team. Nothing private comes back once the Team is not paid up.
create or replace function public.team_page(s text) returns jsonb
language sql stable security definer set search_path = public as $$
  select case when paid_tier(p.team_id) <> 3 then jsonb_build_object('active', false) else jsonb_build_object('active', true, 'team', p.team_id, 'origins', p.allowed_origins,
    'brand', coalesce((select t.brand from team_settings t where t.owner = p.team_id), '{}'::jsonb),
    'lists', coalesce((select w.data -> 'lists' from workspaces w where w.owner = p.team_id), '[]'::jsonb)) end
  from team_profiles p where p.slug = s
$$;
revoke execute on function public.team_page(text) from public, anon, authenticated;
grant execute on function public.team_page(text) to service_role;

-- The Team someone acts for: their own, or the one that gave them a seat. Used by functions/api/team.js.
create or replace function public.team_of(uid uuid, mail text) returns uuid
language sql stable security definer set search_path = public as $$
  select case when paid_tier(uid) = 3 then uid else (select s.owner from team_seats s where coalesce(mail, '') <> '' and s.email = lower(mail) and paid_tier(s.owner) = 3 order by s.created_at limit 1) end
$$;
revoke execute on function public.team_of(uuid, text) from public, anon, authenticated;
grant execute on function public.team_of(uuid, text) to service_role;

-- Opening a live one-sheet adds 1 to its count and stores nothing about the visitor.
create or replace function public.team_sheet_open(t uuid, s text) returns setof public.team_one_sheets
language sql volatile security definer set search_path = public as $$
  update team_one_sheets set opens = opens + 1 where team_id = t and slug = s and is_active returning *
$$;
revoke execute on function public.team_sheet_open(uuid, text) from public, anon, authenticated;
grant execute on function public.team_sheet_open(uuid, text) to service_role;

-- What the Team sees next to each key: requests in the last 24 hours, and how many were turned away for going too fast.
create or replace function public.team_usage(t uuid) returns table (key_id uuid, day bigint, over bigint)
language sql stable security definer set search_path = public as $$
  select k.id, coalesce(sum(u.n), 0), coalesce(sum(u.over), 0) from team_api_keys k left join team_api_usage u on u.key_id = k.id and u.minute > now() - interval '1 day'
  where k.team_id = t group by k.id
$$;
revoke execute on function public.team_usage(uuid) from public, anon, authenticated;
grant execute on function public.team_usage(uuid) to service_role;

grant select, insert, update, delete on public.member_badges, public.user_follows, public.member_prefs, public.watchlist_alert_rules,
  public.team_profiles, public.team_one_sheets, public.team_api_keys, public.team_api_usage to service_role;
commit;
