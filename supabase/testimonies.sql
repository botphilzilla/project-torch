-- TORCH: song testimonies ("how this song helped me"). Run once in Supabase > SQL Editor (safe to run again).
-- Public to read. A Torchbearer can post one testimony per song and edit or delete it.
-- Hearts are "this encouraged me" taps. Neither testimonies nor hearts ever change a chart.
-- To hide a testimony: Table Editor > testimonies > set hidden = true.
create table if not exists public.testimonies (
  id         bigint generated always as identity primary key,
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  song_id    text not null check (song_id ~ '^[A-Za-z0-9_:-]{6,120}$'),
  artist_key text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  body       text not null check (length(body) between 20 and 2000),
  hidden     boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, song_id)
);
alter table public.testimonies enable row level security;
drop policy if exists "testimonies: public" on public.testimonies;
create policy "testimonies: public" on public.testimonies for select to anon, authenticated using (not hidden or user_id = auth.uid());
drop policy if exists "testimonies: insert own" on public.testimonies;
create policy "testimonies: insert own" on public.testimonies for insert to authenticated with check (user_id = auth.uid() and not hidden);
drop policy if exists "testimonies: update own" on public.testimonies;
create policy "testimonies: update own" on public.testimonies for update to authenticated using (user_id = auth.uid() and not hidden) with check (user_id = auth.uid() and not hidden);
drop policy if exists "testimonies: delete own" on public.testimonies;
create policy "testimonies: delete own" on public.testimonies for delete to authenticated using (user_id = auth.uid());
create index if not exists testimonies_song on public.testimonies (song_id);
create index if not exists testimonies_artist on public.testimonies (artist_key);

create table if not exists public.testimony_hearts (
  user_id      uuid not null default auth.uid() references auth.users(id) on delete cascade,
  testimony_id bigint not null references public.testimonies(id) on delete cascade,
  created_at   timestamptz not null default now(),
  primary key (user_id, testimony_id)
);
alter table public.testimony_hearts enable row level security;
drop policy if exists "hearts: public" on public.testimony_hearts;
create policy "hearts: public" on public.testimony_hearts for select to anon, authenticated using (true);
drop policy if exists "hearts: add own" on public.testimony_hearts;
create policy "hearts: add own" on public.testimony_hearts for insert to authenticated with check (user_id = auth.uid());
drop policy if exists "hearts: remove own" on public.testimony_hearts;
create policy "hearts: remove own" on public.testimony_hearts for delete to authenticated using (user_id = auth.uid());

-- Heart counts per testimony (public, no user ids).
create or replace view public.testimony_heart_counts with (security_invoker = true) as
  select testimony_id, count(*)::int as hearts from public.testimony_hearts group by testimony_id;

grant select on public.testimonies to anon, authenticated;
grant insert, update, delete on public.testimonies to authenticated;
grant select on public.testimony_hearts to anon, authenticated;
grant insert, delete on public.testimony_hearts to authenticated;
grant select on public.testimony_heart_counts to anon, authenticated;
