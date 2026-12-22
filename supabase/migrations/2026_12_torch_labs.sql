-- TORCH Labs: early access for members. Run after supabase/memberships.sql. It only adds, it can be run twice, and it drops nothing.
-- One rule decides everything (labs_eval below): graduated = on for everyone, signed in or not. retired = off for everyone.
-- experimental and beta = on only for a paying member of the right tier who switched it on (or whose flag starts on).
-- The tier is read fresh every time, so a canceled membership turns every early feature off at once. The choices are kept for a return.
begin;

-- 1. The features. Change a feature's life here (or on the admin view), never in the page code.
create table if not exists public.feature_flags (
  id              text primary key check (id ~ '^[a-z][a-z0-9_]{1,59}$'),
  name            text not null check (char_length(name) between 1 and 80),
  description     text not null default '' check (char_length(description) <= 400),
  status          text not null default 'experimental' check (status in ('experimental', 'beta', 'graduated', 'retired')),
  min_tier        text not null default 'torchbearer' check (min_tier in ('torchbearer', 'pro', 'team')),
  default_enabled boolean not null default false, -- true = starts on for members of the tier, who can still switch it off
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

-- 2. What each member switched on or off.
create table if not exists public.user_feature_opt_ins (
  user_id    uuid not null references auth.users(id) on delete cascade,
  flag_id    text not null references public.feature_flags(id) on delete cascade,
  enabled    boolean not null,
  updated_at timestamptz not null default now(),
  unique (user_id, flag_id)
);

-- 3. What members say about a feature.
create table if not exists public.feature_feedback (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users(id) on delete cascade,
  flag_id    text not null references public.feature_flags(id) on delete cascade,
  rating     text not null check (rating in ('1', '2', '3', '4', '5', 'thumbs_up', 'thumbs_down')),
  comment    text not null default '' check (char_length(comment) <= 1000),
  created_at timestamptz not null default now()
);
create index if not exists feature_feedback_flag on public.feature_feedback (flag_id, created_at desc);
create index if not exists feature_feedback_user on public.feature_feedback (user_id, flag_id);

-- 4. Who may promote and retire features. Nobody can read or write this list from the website; add yourself once, here in the SQL editor:
--    insert into public.site_admins (user_id) select id from auth.users where email = 'YOUR-SIGN-IN-EMAIL' on conflict do nothing;
create table if not exists public.site_admins (user_id uuid primary key references auth.users(id) on delete cascade, added_at timestamptz not null default now());

create or replace function public.labs_touch() returns trigger language plpgsql set search_path = public as $$ begin new.updated_at := now(); return new; end $$;
create or replace trigger labs_touch before update on public.feature_flags for each row execute function public.labs_touch();
create or replace trigger labs_touch before update on public.user_feature_opt_ins for each row execute function public.labs_touch();

-- 5. The rule. Only the server may call it with someone's id; uid is null for a visitor.
create or replace function public.labs_rank(t text) returns int language sql immutable as $$ select case t when 'torchbearer' then 1 when 'pro' then 2 when 'team' then 3 else 99 end $$;
create or replace function public.labs_eval(uid uuid, mail text)
returns table (id text, name text, description text, status text, min_tier text, unlocked boolean, enabled boolean)
language sql stable security definer set search_path = public as $$
  with me as (select case when uid is null then 0 else coalesce(member_tier(uid, mail), 0) end as tier)
  select f.id, f.name, f.description, f.status, f.min_tier,
    f.status = 'graduated' or (f.status in ('experimental', 'beta') and me.tier >= labs_rank(f.min_tier)),
    f.status = 'graduated' or (f.status in ('experimental', 'beta') and me.tier >= labs_rank(f.min_tier) and coalesce(o.enabled, f.default_enabled))
  from feature_flags f cross join me left join user_feature_opt_ins o on o.flag_id = f.id and o.user_id = uid
  order by f.created_at, f.id
$$;
revoke execute on function public.labs_eval(uuid, text) from public, anon, authenticated;
grant execute on function public.labs_eval(uuid, text) to service_role;

-- 6. May the signed-in person use this early feature right now? Used by the rules below, answers only about themselves.
create or replace function public.labs_can(flag text) returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from feature_flags f where f.id = flag and f.status in ('experimental', 'beta') and coalesce(my_tier(), 0) >= labs_rank(f.min_tier))
$$;
revoke execute on function public.labs_can(text) from public, anon;
grant execute on function public.labs_can(text) to authenticated;

-- at most 10 comments per person on one feature
create or replace function public.labs_feedback_cap() returns trigger language plpgsql security definer set search_path = public as $$
begin
  perform pg_advisory_xact_lock(hashtext(new.user_id::text || new.flag_id));
  if (select count(*) from feature_feedback where user_id = new.user_id and flag_id = new.flag_id) >= 10 then raise exception 'Up to 10 comments per feature'; end if;
  return new;
end $$;
create or replace trigger labs_feedback_cap before insert on public.feature_feedback for each row execute function public.labs_feedback_cap();

-- 7. For the admin view: how many people have each feature on by choice, and how it is rated (thumbs count as 5 and 1).
create or replace function public.labs_summary()
returns table (id text, name text, status text, min_tier text, default_enabled boolean, turned_on bigint, turned_off bigint, ratings bigint, average numeric, latest jsonb)
language sql stable security definer set search_path = public as $$
  select f.id, f.name, f.status, f.min_tier, f.default_enabled,
    (select count(*) from user_feature_opt_ins o where o.flag_id = f.id and o.enabled), (select count(*) from user_feature_opt_ins o where o.flag_id = f.id and not o.enabled),
    count(b.id), round(avg(case b.rating when 'thumbs_up' then 5 when 'thumbs_down' then 1 else b.rating::numeric end), 1),
    coalesce((select jsonb_agg(jsonb_build_object('rating', x.rating, 'comment', x.comment, 'at', x.created_at)) from (select * from feature_feedback y where y.flag_id = f.id and y.comment <> '' order by y.created_at desc limit 20) x), '[]')
  from feature_flags f left join feature_feedback b on b.flag_id = f.id group by f.id order by f.created_at, f.id
$$;
revoke execute on function public.labs_summary() from public, anon, authenticated;
grant execute on function public.labs_summary() to service_role;

-- 8. Row level security. A visitor sees nothing here; the website learns what is on from GET /api/labs/flags.
alter table public.feature_flags enable row level security;
alter table public.user_feature_opt_ins enable row level security;
alter table public.feature_feedback enable row level security;
alter table public.site_admins enable row level security;
revoke all on public.feature_flags, public.user_feature_opt_ins, public.feature_feedback, public.site_admins from anon, authenticated;
grant select on public.feature_flags to authenticated;
grant select, insert (user_id, flag_id, enabled), update (user_id, flag_id, enabled) on public.user_feature_opt_ins to authenticated;
grant select, insert (user_id, flag_id, rating, comment) on public.feature_feedback to authenticated;
do $$ begin
  if not exists (select 1 from pg_policies where schemaname = 'public' and policyname = 'labs: members read flags') then
    create policy "labs: members read flags" on public.feature_flags for select to authenticated using (status = 'graduated' or labs_can(id));
    create policy "labs: read own choices" on public.user_feature_opt_ins for select to authenticated using (user_id = auth.uid());
    create policy "labs: choose own" on public.user_feature_opt_ins for insert to authenticated with check (user_id = auth.uid() and labs_can(flag_id));
    create policy "labs: change own" on public.user_feature_opt_ins for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid() and labs_can(flag_id));
    create policy "labs: read own feedback" on public.feature_feedback for select to authenticated using (user_id = auth.uid());
    create policy "labs: send own feedback" on public.feature_feedback for insert to authenticated with check (user_id = auth.uid() and labs_can(flag_id));
  end if;
end $$;
grant select, insert, update, delete on public.feature_flags, public.user_feature_opt_ins, public.feature_feedback, public.site_admins to service_role;

-- 9. Two to start with. The Pro plan lists both, so they start switched on for Pro and Team, who can turn them off and rate them.
-- Their data sits behind the Pro check whatever the flag says: graduating one takes it out of Labs, it does not give it away.
insert into public.feature_flags (id, name, description, status, min_tier, default_enabled) values
  ('producer_leaderboards', 'Producer and Writer Leaderboard', 'The people behind the Hot 100, ranked every quarter.', 'beta', 'pro', true),
  ('scripture_heatmap', 'Scripture-to-Song Heatmap', 'Which books of the Bible each genre leans on, and the passages gaining most.', 'beta', 'pro', true)
on conflict (id) do nothing;
commit;

-- Moving a feature along, any time, no page changes needed:
--   update public.feature_flags set status = 'beta'      where id = 'scripture_heatmap';  -- still members only
--   update public.feature_flags set status = 'graduated' where id = 'scripture_heatmap';  -- out of Labs, on for everyone
--   update public.feature_flags set status = 'retired'   where id = 'scripture_heatmap';  -- gone for everyone
-- A new one:
--   insert into public.feature_flags (id, name, description, min_tier) values ('my_feature', 'My feature', 'What it does.', 'torchbearer');
