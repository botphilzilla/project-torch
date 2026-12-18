-- Torch: verified artist profiles.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run.
-- Safe to run again: it only creates what is missing.

-- 1. Claims: a signed-in person asks to manage an artist profile.
create table if not exists public.claims (
  id          bigint generated always as identity primary key,
  artist_key  text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  email       text not null check (length(email) <= 200),
  name        text not null check (length(name) between 1 and 120),
  role        text not null check (role in ('artist','manager','label','other')),
  proof       text not null check (length(proof) between 1 and 1000),
  status      text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at  timestamptz not null default now(),
  unique (artist_key, user_id)
);
alter table public.claims enable row level security;

drop policy if exists "claims: insert own pending" on public.claims;
create policy "claims: insert own pending" on public.claims
  for insert to authenticated
  with check (user_id = auth.uid() and status = 'pending');

drop policy if exists "claims: read own" on public.claims;
create policy "claims: read own" on public.claims
  for select to authenticated
  using (user_id = auth.uid());
-- No update/delete policies: only Philip (in the Table Editor) can approve or reject.

-- 2. Profile details that verified artists edit themselves.
create table if not exists public.artist_profiles (
  artist_key  text primary key check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  bio         text check (length(bio) <= 2000),
  website     text check (website is null or (website ~ '^https://' and length(website) <= 300)),
  instagram   text check (instagram is null or instagram ~ '^[A-Za-z0-9._]{1,60}$'),
  tiktok      text check (tiktok is null or tiktok ~ '^[A-Za-z0-9._]{1,60}$'),
  x           text check (x is null or x ~ '^[A-Za-z0-9_]{1,30}$'),
  facebook    text check (facebook is null or facebook ~ '^[A-Za-z0-9.\-]{1,80}$'),
  booking     text check (booking is null or length(booking) <= 200),
  updated_by  uuid default auth.uid(),
  updated_at  timestamptz not null default now()
);
alter table public.artist_profiles enable row level security;

drop policy if exists "profiles: public read" on public.artist_profiles;
create policy "profiles: public read" on public.artist_profiles
  for select to anon, authenticated using (true);

drop policy if exists "profiles: verified insert" on public.artist_profiles;
create policy "profiles: verified insert" on public.artist_profiles
  for insert to authenticated
  with check (exists (select 1 from public.claims c where c.artist_key = artist_profiles.artist_key
                      and c.user_id = auth.uid() and c.status = 'approved'));

drop policy if exists "profiles: verified update" on public.artist_profiles;
create policy "profiles: verified update" on public.artist_profiles
  for update to authenticated
  using (exists (select 1 from public.claims c where c.artist_key = artist_profiles.artist_key
                 and c.user_id = auth.uid() and c.status = 'approved'))
  with check (exists (select 1 from public.claims c where c.artist_key = artist_profiles.artist_key
                      and c.user_id = auth.uid() and c.status = 'approved'));

-- 3. Which artists are verified (public, shows only the artist key, never emails).
create or replace function public.verified_artists()
returns setof text language sql stable security definer set search_path = public as
$$ select distinct artist_key from public.claims where status = 'approved' $$;
revoke all on function public.verified_artists() from public;
grant execute on function public.verified_artists() to anon, authenticated;

-- 4. Table privileges (new Supabase projects do not grant these by default). RLS above still limits every row.
grant select on public.artist_profiles to anon, authenticated;
grant insert, update on public.artist_profiles to authenticated;
grant select, insert on public.claims to authenticated;
