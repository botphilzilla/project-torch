-- TORCH: verified artists confirm or fix the Bible verses behind their own songs.
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
create table if not exists public.song_scripture (
  artist_key  text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  song_id     text not null check (song_id ~ '^[A-Za-z0-9_-]{6,20}$'),
  verses      jsonb not null default '[]'::jsonb check (jsonb_typeof(verses) = 'array' and jsonb_array_length(verses) <= 8),
  topics      jsonb check (topics is null or (jsonb_typeof(topics) = 'array' and jsonb_array_length(topics) <= 4)),
  note        text check (note is null or length(note) <= 300),
  updated_by  uuid default auth.uid(),
  updated_at  timestamptz not null default now(),
  primary key (artist_key, song_id)
);
alter table public.song_scripture enable row level security;

drop policy if exists "song_scripture: public read" on public.song_scripture;
create policy "song_scripture: public read" on public.song_scripture
  for select to anon, authenticated using (true);

drop policy if exists "song_scripture: verified insert" on public.song_scripture;
create policy "song_scripture: verified insert" on public.song_scripture
  for insert to authenticated
  with check (exists (select 1 from public.claims c where c.artist_key = song_scripture.artist_key
                      and c.user_id = auth.uid() and c.status = 'approved'));

drop policy if exists "song_scripture: verified update" on public.song_scripture;
create policy "song_scripture: verified update" on public.song_scripture
  for update to authenticated
  using (exists (select 1 from public.claims c where c.artist_key = song_scripture.artist_key
                 and c.user_id = auth.uid() and c.status = 'approved'))
  with check (exists (select 1 from public.claims c where c.artist_key = song_scripture.artist_key
                      and c.user_id = auth.uid() and c.status = 'approved'));
