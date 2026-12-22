-- TORCH Songwriter Studio: private drafts, reviews, the monthly review count and the weekly challenge.
-- Run supabase/memberships.sql and supabase/migrations/2026_12_memberships_and_team_api.sql first (this file uses my_tier() and team_of()).
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run.
-- It only adds: four new tables and their functions. Nothing is removed, no existing table, row or function is changed, and it can be run twice.
--
-- Who can see a draft: the person who wrote it, and nobody else on the site. The one exception is a writer on a Team who moves a
-- draft into the Team folder (team_id): people on that same Team can then read it, not change it. Reviews stay with whoever asked for them.
-- No chart, score or Radar job reads these tables.
begin;

-- 1. The signed-in person's Team (the Team owner's user id), or null. Same rule as the Team pages.
create or replace function public.my_team() returns uuid
language sql stable security definer set search_path = public as $$
  select team_of(auth.uid(), (select u.email::text from auth.users u where u.id = auth.uid() and u.email_confirmed_at is not null))
$$;
revoke execute on function public.my_team() from public, anon;
grant execute on function public.my_team() to authenticated;

-- True when the signed-in person and the writer are both on this Team today. A writer who leaves takes their drafts with them.
create or replace function public.studio_shared(writer uuid, team uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select team is not null and auth.uid() is not null and coalesce(my_team() = team, false)
    and coalesce(team_of(writer, (select u.email::text from auth.users u where u.id = writer and u.email_confirmed_at is not null)) = team, false)
$$;
revoke execute on function public.studio_shared(uuid, uuid) from public, anon;
grant execute on function public.studio_shared(uuid, uuid) to authenticated;

-- 2. Drafts
create table if not exists public.songwriter_drafts (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid not null default auth.uid() references auth.users(id) on delete cascade,
  team_id          uuid references auth.users(id) on delete set null, -- null = private. Set = in that Team's folder
  title            text not null default 'Untitled' check (char_length(title) between 1 and 120),
  lyrics           text not null default '' check (char_length(lyrics) <= 10000),
  genre            text not null default '' check (char_length(genre) <= 40),
  bpm              integer check (bpm between 30 and 260),
  target_scripture text not null default '' check (char_length(target_scripture) <= 60),
  vocal_range_low  text not null default '' check (vocal_range_low ~ '^([A-G][#b]?[0-8])?$'),
  vocal_range_high text not null default '' check (vocal_range_high ~ '^([A-G][#b]?[0-8])?$'),
  version          integer not null default 1 check (version >= 1),
  parent_draft_id  uuid references public.songwriter_drafts(id) on delete set null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now()
);
create index if not exists songwriter_drafts_user on public.songwriter_drafts (user_id, updated_at desc);
create index if not exists songwriter_drafts_team on public.songwriter_drafts (team_id, updated_at desc) where team_id is not null;
create index if not exists songwriter_drafts_parent on public.songwriter_drafts (parent_draft_id) where parent_draft_id is not null;

-- The version number comes from the draft it was built on, never from the page. Up to 500 drafts per person.
create or replace function public.studio_draft_before() returns trigger
language plpgsql security definer set search_path = public as $$
declare p songwriter_drafts;
begin
  if tg_op = 'INSERT' then
    perform pg_advisory_xact_lock(hashtext('drafts' || new.user_id::text));
    if (select count(*) from songwriter_drafts where user_id = new.user_id) >= 500 then raise exception 'Up to 500 drafts'; end if;
    new.version := 1;
    if new.parent_draft_id is not null then
      select * into p from songwriter_drafts d where d.id = new.parent_draft_id and (d.user_id = new.user_id or studio_shared(d.user_id, d.team_id));
      if not found then raise exception 'That earlier version is not yours'; end if;
      new.version := p.version + 1;
    end if;
    new.created_at := now(); new.updated_at := now();
  elsif (new.title, new.lyrics, new.genre, new.bpm, new.target_scripture, new.vocal_range_low, new.vocal_range_high)
     is distinct from (old.title, old.lyrics, old.genre, old.bpm, old.target_scripture, old.vocal_range_low, old.vocal_range_high) then
    new.updated_at := now(); -- moving a draft in or out of the Team folder is not an edit
  end if;
  return new;
end $$;
revoke execute on function public.studio_draft_before() from public, anon, authenticated;
create or replace trigger studio_draft_before before insert or update on public.songwriter_drafts for each row execute function public.studio_draft_before();

-- 3. Reviews. Written only by functions/api/studio/review.js after it has checked the plan and the monthly limit.
create table if not exists public.songwriter_reviews (
  id                uuid primary key default gen_random_uuid(),
  draft_id          uuid not null references public.songwriter_drafts(id) on delete cascade,
  user_id           uuid not null references auth.users(id) on delete cascade,
  score_hook        integer not null check (score_hook between 1 and 100),
  score_originality integer not null check (score_originality between 1 and 100),
  score_singability integer not null check (score_singability between 1 and 100),
  score_scripture   integer check (score_scripture between 1 and 100), -- empty when the draft names no passage
  cliches_found     jsonb not null default '[]' check (jsonb_typeof(cliches_found) = 'array' and length(cliches_found::text) <= 40000), -- [{phrase, line_number, suggestion}]
  singability_notes jsonb not null default '[]' check (jsonb_typeof(singability_notes) = 'array' and length(singability_notes::text) <= 40000), -- [{line_number, note}]
  summary_notes     text not null default '' check (char_length(summary_notes) <= 6000),
  created_at        timestamptz not null default now()
);
create index if not exists songwriter_reviews_draft on public.songwriter_reviews (draft_id, created_at desc);
create index if not exists songwriter_reviews_user on public.songwriter_reviews (user_id, created_at desc);

-- 4. Reviews used each month. On a Team, everyone shares one count, kept under the Team owner's id.
create table if not exists public.songwriter_usage (
  user_id      uuid not null references auth.users(id) on delete cascade,
  month_key    text not null check (month_key ~ '^\d{4}-(0[1-9]|1[0-2])$'),
  review_count integer not null default 0 check (review_count >= 0),
  primary key (user_id, month_key)
);
create or replace function public.studio_month() returns text language sql stable set search_path = public as $$ select to_char(now() at time zone 'America/Chicago', 'YYYY-MM') $$;
revoke execute on function public.studio_month() from public, anon, authenticated;

-- The limits live here and nowhere else: Pro 25, Team 100 a month.
create or replace function public.studio_quota(uid uuid, mail text) returns table (tier int, team uuid, bucket uuid, used int, max_reviews int)
language sql stable security definer set search_path = public as $$
  with m as (select member_tier(uid, mail) as t, team_of(uid, mail) as tm)
  select m.t, m.tm, coalesce(m.tm, uid),
    coalesce((select u.review_count from songwriter_usage u where u.user_id = coalesce(m.tm, uid) and u.month_key = studio_month()), 0),
    case m.t when 3 then 100 when 2 then 25 else 0 end
  from m
$$;
-- Takes one review off the month's allowance before the AI is called, in one step, so two quick clicks can't both slip under the limit.
-- Answers the month it was taken from, or null when the allowance is used up.
create or replace function public.studio_take(uid uuid, mail text) returns text
language plpgsql volatile security definer set search_path = public as $$
declare q record; k text := studio_month(); n int;
begin
  select * into q from studio_quota(uid, mail);
  if q.max_reviews < 1 then return null; end if;
  insert into songwriter_usage as u (user_id, month_key, review_count) values (q.bucket, k, 1)
    on conflict (user_id, month_key) do update set review_count = u.review_count + 1 where u.review_count < q.max_reviews
    returning u.review_count into n;
  return case when n is null then null else k end;
end $$;
-- Gives it back when the review could not be made.
create or replace function public.studio_give_back(uid uuid, mail text, m text) returns void
language sql volatile security definer set search_path = public as $$
  update songwriter_usage set review_count = greatest(review_count - 1, 0) where user_id = coalesce(team_of(uid, mail), uid) and month_key = m
$$;
revoke execute on function public.studio_quota(uuid, text), public.studio_take(uuid, text), public.studio_give_back(uuid, text, text) from public, anon, authenticated;
grant execute on function public.studio_month(), public.studio_quota(uuid, text), public.studio_take(uuid, text), public.studio_give_back(uuid, text, text) to service_role;

-- One draft for the reviewer: only the writer's own, or one in the Team folder they share.
create or replace function public.studio_draft_for(uid uuid, mail text, did uuid) returns setof public.songwriter_drafts
language sql stable security definer set search_path = public as $$
  select d.* from songwriter_drafts d where d.id = did and (d.user_id = uid or (d.team_id is not null and d.team_id = team_of(uid, mail)
    and d.team_id = team_of(d.user_id, (select u.email::text from auth.users u where u.id = d.user_id and u.email_confirmed_at is not null))))
$$;
revoke execute on function public.studio_draft_for(uuid, text, uuid) from public, anon, authenticated;
grant execute on function public.studio_draft_for(uuid, text, uuid) to service_role;

-- 5. "Write This Gap" weekly challenge. Edit or add rows here any time; a week with no row uses the top passage of the week.
create table if not exists public.weekly_gap_challenges (
  id              bigint generated always as identity primary key,
  week_start      date not null unique check (extract(isodow from week_start) = 1), -- a Monday
  scripture_ref   text not null check (char_length(scripture_ref) between 3 and 60),
  theme           text not null default '' check (char_length(theme) <= 120),
  suggested_genre text not null default '' check (char_length(suggested_genre) <= 40),
  suggested_bpm   integer check (suggested_bpm between 30 and 260),
  prompt_text     text not null default '' check (char_length(prompt_text) <= 600)
);

-- 6. Row level security. Visitors get nothing. Members get their own rows. Anyone whose plan ends keeps reading and deleting
--    their own drafts, and cannot add or change any.
alter table public.songwriter_drafts enable row level security;
alter table public.songwriter_reviews enable row level security;
alter table public.songwriter_usage enable row level security;
alter table public.weekly_gap_challenges enable row level security;
revoke all on public.songwriter_drafts, public.songwriter_reviews, public.songwriter_usage, public.weekly_gap_challenges from public, anon, authenticated;
grant select, delete on public.songwriter_drafts to authenticated;
grant insert (title, lyrics, genre, bpm, target_scripture, vocal_range_low, vocal_range_high, parent_draft_id, team_id),
  update (title, lyrics, genre, bpm, target_scripture, vocal_range_low, vocal_range_high, team_id) on public.songwriter_drafts to authenticated;
grant select, delete on public.songwriter_reviews to authenticated;
grant select on public.songwriter_usage, public.weekly_gap_challenges to authenticated;
do $$ begin
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_drafts' and policyname = 'drafts: read own or shared') then
    create policy "drafts: read own or shared" on public.songwriter_drafts for select to authenticated using (user_id = auth.uid() or (team_id is not null and studio_shared(user_id, team_id)));
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_drafts' and policyname = 'drafts: write own') then
    create policy "drafts: write own" on public.songwriter_drafts for insert to authenticated with check (user_id = auth.uid() and my_tier() >= 2 and (team_id is null or team_id = my_team()));
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_drafts' and policyname = 'drafts: change own') then
    create policy "drafts: change own" on public.songwriter_drafts for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid() and my_tier() >= 2 and (team_id is null or team_id = my_team()));
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_drafts' and policyname = 'drafts: delete own') then
    create policy "drafts: delete own" on public.songwriter_drafts for delete to authenticated using (user_id = auth.uid());
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_reviews' and policyname = 'reviews: read own') then
    create policy "reviews: read own" on public.songwriter_reviews for select to authenticated using (user_id = auth.uid());
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_reviews' and policyname = 'reviews: delete own') then
    create policy "reviews: delete own" on public.songwriter_reviews for delete to authenticated using (user_id = auth.uid());
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'songwriter_usage' and policyname = 'usage: read own') then
    create policy "usage: read own" on public.songwriter_usage for select to authenticated using (user_id = auth.uid() or user_id = my_team());
  end if;
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'weekly_gap_challenges' and policyname = 'challenge: members read') then
    create policy "challenge: members read" on public.weekly_gap_challenges for select to authenticated using (my_tier() >= 2);
  end if;
end $$;
grant select, insert, update, delete on public.songwriter_drafts, public.songwriter_reviews, public.songwriter_usage, public.weekly_gap_challenges to service_role;

-- 7. The first six weeks. Genres and tempos are suggestions to write against, not chart data.
insert into public.weekly_gap_challenges (week_start, scripture_ref, theme, suggested_genre, suggested_bpm, prompt_text) values
  ('2026-12-21', 'Luke 2:36-38', 'Anna waits decades and sees Him', 'Gospel', 68, 'Anna is a widow in her eighties who has prayed in the same building for most of her life. Write the moment she looks up. Keep the camera on her, not on the manger.'),
  ('2026-12-28', 'Philippians 2:1', 'If there is any comfort in Christ', 'Praise & Worship', 72, 'Paul builds a whole argument out of the word "if". Write a verse where every line starts with an if, and a chorus that answers all of them.'),
  ('2027-01-04', 'Matthew 21:28-32', 'The son who said no and then went', 'Hip-Hop', 88, 'One son says no and goes anyway. The other says yes and never shows. Write it from the field, with dirt on your hands.'),
  ('2027-01-11', 'John 6:60', 'This is a hard saying', 'Rock & Metal', 140, 'Some of the people who followed Jesus told Him it was too hard. Write the honest version of that conversation and leave the question open.'),
  ('2027-01-18', 'Mark 6:37-44', 'Five loaves and a crowd fed', 'Afrogospel', 108, 'Tell it as the person carrying the last basket back. What does it weigh?'),
  ('2027-01-25', 'Luke 1:5-7', 'Faithful for years and still childless', 'CCM / Pop', 76, 'Zacharias and Elisabeth did everything right and the house was still quiet. Write the verse before the miracle, and stop there.')
on conflict (week_start) do nothing;
commit;
