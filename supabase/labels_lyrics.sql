-- TORCH: label logins (a verified label edits every artist on its roster) + lyrics posted by rights holders.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
-- Approve a label: Table Editor > label_claims > check the details and the roster > set status to approved.

-- 1. Label claims. The roster is a snapshot of the label's artists on TORCH when they applied.
--    Philip checks it before approving, and can edit the roster column any time (add or remove artist keys).
create table if not exists public.label_claims (
  id          bigint generated always as identity primary key,
  label_key   text not null check (label_key ~ '^[a-z0-9-]{1,80}$' and label_key <> 'independent'),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  email       text not null check (length(email) <= 200),
  name        text not null check (length(name) between 1 and 120),
  role        text not null check (role in ('owner','executive','artist_relations','marketing','other')),
  phone       text not null check (length(phone) between 7 and 40),
  address     text not null check (length(address) between 5 and 300),
  social      text not null check (social ~ '^https://' and length(social) <= 300),
  website     text check (website is null or (website ~ '^https://' and length(website) <= 300)),
  proof       text not null check (length(proof) between 1 and 1000),
  roster      text[] not null default '{}' check (cardinality(roster) <= 500),
  status      text not null default 'pending' check (status in ('pending','approved','rejected')),
  created_at  timestamptz not null default now(),
  unique (label_key, user_id)
);
alter table public.label_claims enable row level security;
drop policy if exists "label_claims: insert own pending" on public.label_claims;
create policy "label_claims: insert own pending" on public.label_claims for insert to authenticated
  with check (user_id = auth.uid() and status = 'pending');
drop policy if exists "label_claims: read own" on public.label_claims;
create policy "label_claims: read own" on public.label_claims for select to authenticated
  using (user_id = auth.uid());
-- No update/delete policies: only Philip (Table Editor) approves, rejects or edits rosters.

-- 2. Who can edit an artist: their own approved claim, or an approved label claim with the artist on its roster.
create or replace function public.can_edit(k text)
returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.claims c where c.artist_key = k and c.user_id = auth.uid() and c.status = 'approved')
      or exists (select 1 from public.label_claims l where k = any(l.roster) and l.user_id = auth.uid() and l.status = 'approved')
$$;
revoke all on function public.can_edit(text) from public;
grant execute on function public.can_edit(text) to authenticated;

-- Every artist key the signed-in person can edit (for the site's menus).
create or replace function public.my_editable()
returns setof text language sql stable security definer set search_path = public as $$
  select artist_key from public.claims where user_id = auth.uid() and status = 'approved'
  union select unnest(roster) from public.label_claims where user_id = auth.uid() and status = 'approved'
$$;
revoke all on function public.my_editable() from public;
grant execute on function public.my_editable() to authenticated;

-- Which labels are verified (public, label keys only).
create or replace function public.verified_labels()
returns setof text language sql stable security definer set search_path = public as
$$ select distinct label_key from public.label_claims where status = 'approved' $$;
revoke all on function public.verified_labels() from public;
grant execute on function public.verified_labels() to anon, authenticated;

-- 3. Artist profiles and song verses: labels can now edit their roster too.
drop policy if exists "profiles: verified insert" on public.artist_profiles;
create policy "profiles: verified insert" on public.artist_profiles for insert to authenticated
  with check (public.can_edit(artist_key));
drop policy if exists "profiles: verified update" on public.artist_profiles;
create policy "profiles: verified update" on public.artist_profiles for update to authenticated
  using (public.can_edit(artist_key)) with check (public.can_edit(artist_key));
drop policy if exists "song_scripture: verified insert" on public.song_scripture;
create policy "song_scripture: verified insert" on public.song_scripture for insert to authenticated
  with check (public.can_edit(artist_key));
drop policy if exists "song_scripture: verified update" on public.song_scripture;
create policy "song_scripture: verified update" on public.song_scripture for update to authenticated
  using (public.can_edit(artist_key)) with check (public.can_edit(artist_key));

-- 4. Lyrics, posted only by the verified artist or their verified label, who confirm they own the rights
--    or have permission. TORCH never adds lyrics itself. To take lyrics down: set hidden = true.
create table if not exists public.song_lyrics (
  artist_key  text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  song_id     text not null check (song_id ~ '^[A-Za-z0-9_-]{6,20}$'),
  lyrics      text not null check (length(lyrics) between 20 and 12000),
  writers     text check (writers is null or length(writers) <= 300),
  rights_ok   boolean not null check (rights_ok),
  hidden      boolean not null default false,
  updated_by  uuid not null default auth.uid(),
  updated_at  timestamptz not null default now(),
  primary key (artist_key, song_id)
);
alter table public.song_lyrics enable row level security;
drop policy if exists "lyrics: public read" on public.song_lyrics;
create policy "lyrics: public read" on public.song_lyrics for select to anon, authenticated using (not hidden);
drop policy if exists "lyrics: owner insert" on public.song_lyrics;
create policy "lyrics: owner insert" on public.song_lyrics for insert to authenticated
  with check (public.can_edit(artist_key) and updated_by = auth.uid() and not hidden);
drop policy if exists "lyrics: owner update" on public.song_lyrics;
create policy "lyrics: owner update" on public.song_lyrics for update to authenticated
  using (public.can_edit(artist_key) and not hidden)
  with check (public.can_edit(artist_key) and updated_by = auth.uid() and not hidden);
drop policy if exists "lyrics: owner delete" on public.song_lyrics;
create policy "lyrics: owner delete" on public.song_lyrics for delete to authenticated
  using (public.can_edit(artist_key));

-- 5. Table privileges (RLS above still limits every row).
grant select, insert on public.label_claims to authenticated;
grant select on public.song_lyrics to anon, authenticated;
grant insert, update, delete on public.song_lyrics to authenticated;
notify pgrst, 'reload schema';
