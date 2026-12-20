-- TORCH Games: scores and Top 10 leaderboards (Bible trivia, Weekly 10, Higher or Lower, Guess the Artist, Manna Catch).
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
-- Needs supabase/torchbearers.sql first (player names come from torchbearers).

-- The game week starts Monday 00:00 Central. game_week() is that Monday's date.
create or replace function public.game_week() returns date
language sql stable as $$ select date_trunc('week', now() at time zone 'America/Chicago')::date $$;
grant execute on function public.game_week() to anon, authenticated;

create table if not exists public.game_scores (
  id         bigserial primary key,
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  game       text not null check (game in ('trivia','trivia_ot','trivia_nt','weekly','higher','artist','manna')),
  week       date not null default public.game_week(),
  score      int  not null check (score >= 0),
  created_at timestamptz not null default now(),
  -- Highest possible score per game, so a made-up score can't top the board
  constraint game_scores_cap check (score <= case game when 'higher' then 500 when 'manna' then 20000 else 1500 end)
);
create index if not exists game_scores_board on public.game_scores (game, week, score desc);
create index if not exists game_scores_user on public.game_scores (user_id);
-- The Weekly 10 counts once per person per week
create unique index if not exists game_scores_weekly_once on public.game_scores (user_id, week) where game = 'weekly';
alter table public.game_scores enable row level security;
drop policy if exists "games: insert own" on public.game_scores;
create policy "games: insert own" on public.game_scores for insert to authenticated
  with check (user_id = auth.uid() and week = public.game_week());
drop policy if exists "games: read own" on public.game_scores;
create policy "games: read own" on public.game_scores for select to authenticated using (user_id = auth.uid());

-- Slow down spam: at most 60 scores an hour per person
create or replace function public.game_scores_limit() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (select count(*) from public.game_scores where user_id = new.user_id and created_at > now() - interval '1 hour') >= 60 then
    raise exception 'Too many games this hour. Take a breather and try again soon.';
  end if;
  return new;
end $$;
drop trigger if exists game_scores_limit on public.game_scores;
create trigger game_scores_limit before insert on public.game_scores for each row execute function public.game_scores_limit();

-- Top 10 for one game: period 'week' (this week) or 'all' (all time). Best score per person.
create or replace function public.game_top(g text, period text default 'week')
returns table (rank int, name text, avatar text, score int)
language sql stable security definer set search_path = public as $$
  with b as (
    select s.user_id, max(s.score) as score, min(s.created_at) filter (where true) as t
    from public.game_scores s
    where s.game = g and (period = 'all' or s.week = public.game_week())
    group by s.user_id
  )
  select (rank() over (order by b.score desc, b.t))::int, t.name, t.avatar, b.score
  from b join public.torchbearers t on t.user_id = b.user_id
  order by 1 limit 10
$$;
grant execute on function public.game_top(text, text) to anon, authenticated;

-- One player's standing in every game: best score, rank this week and all time, and how many weeks they made the Top 10.
create or replace function public.game_me(uid uuid)
returns table (game text, best int, week_rank int, all_rank int, top10_weeks int)
language sql stable security definer set search_path = public as $$
  with wk as (
    select game, week, user_id, max(score) as score from public.game_scores group by game, week, user_id
  ), wr as (
    select game, week, user_id, rank() over (partition by game, week order by score desc) as r from wk
  ), al as (
    select game, user_id, max(score) as score from public.game_scores group by game, user_id
  ), ar as (
    select game, user_id, score, rank() over (partition by game order by score desc) as r from al
  )
  select ar.game, ar.score::int,
    (select r::int from wr where wr.game = ar.game and wr.user_id = uid and wr.week = public.game_week()),
    ar.r::int,
    (select count(*)::int from wr where wr.game = ar.game and wr.user_id = uid and wr.r <= 10)
  from ar where ar.user_id = uid
$$;
grant execute on function public.game_me(uuid) to anon, authenticated;

-- Table permissions (new Supabase projects don't grant these by default; RLS above still guards every row)
grant select, insert on public.game_scores to authenticated;
grant usage, select on sequence public.game_scores_id_seq to authenticated;
