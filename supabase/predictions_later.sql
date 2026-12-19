-- ON HOLD (Philip, Dec 19): weekly chart predictions. Do not run yet.
-- Needs torchbearers.sql first (uses public.torch_week()).

-- 4. Predictions for the next weekly chart (Torch Hot 100).
--    kind: no1 = next No. 1 (1 a week), up / down = moves (5 a week), rank = exact spot (3 a week).
--    Rows can only be made or changed for the current week, so they lock at the cutoff by themselves.
--    After a week locks, everyone's picks for it become public (for the leaderboard).
create table if not exists public.predictions (
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  week       date not null default public.torch_week(),
  kind       text not null check (kind in ('no1','up','down','rank')),
  song_id    text not null check (song_id ~ '^[A-Za-z0-9_:-]{6,120}$'),
  rank       int check (rank between 1 and 100),
  created_at timestamptz not null default now(),
  primary key (user_id, week, kind, song_id),
  check ((kind = 'rank') = (rank is not null))
);
alter table public.predictions enable row level security;
drop policy if exists "pred: read own or locked" on public.predictions;
create policy "pred: read own or locked" on public.predictions for select to anon, authenticated
  using (week < public.torch_week() or user_id = auth.uid());
drop policy if exists "pred: insert own this week" on public.predictions;
create policy "pred: insert own this week" on public.predictions for insert to authenticated
  with check (user_id = auth.uid() and week = public.torch_week());
drop policy if exists "pred: delete own this week" on public.predictions;
create policy "pred: delete own this week" on public.predictions for delete to authenticated
  using (user_id = auth.uid() and week = public.torch_week());

create or replace function public.predictions_limit() returns trigger
language plpgsql security definer set search_path = public as $$
declare n int; cap int;
begin
  cap := case new.kind when 'no1' then 1 when 'rank' then 3 else 5 end;
  if new.kind in ('up','down') then
    select count(*) into n from public.predictions where user_id = new.user_id and week = new.week and kind in ('up','down');
  else
    select count(*) into n from public.predictions where user_id = new.user_id and week = new.week and kind = new.kind;
  end if;
  if n >= cap then raise exception 'Limit reached for % picks this week', new.kind; end if;
  if new.kind in ('up','down') and exists (select 1 from public.predictions where user_id = new.user_id and week = new.week
       and kind in ('up','down') and song_id = new.song_id) then
    raise exception 'You already called that song this week';
  end if;
  return new;
end $$;
drop trigger if exists predictions_limit on public.predictions;
create trigger predictions_limit before insert on public.predictions for each row execute function public.predictions_limit();
