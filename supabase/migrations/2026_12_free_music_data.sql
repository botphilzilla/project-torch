-- TORCH: a database copy of the free music data (MusicBrainz, Wikidata, Wikipedia, Deezer, Ticketmaster and artist sites,
-- Podcast Index). Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run again.
--
-- Filled by scripts/supabase_sync.py with the secret key, which skips row level security. Everyone else can only read:
-- every table has one policy, "public read", and no write policy or write grant at all.
-- The website itself reads its own small files, so nothing on a page breaks if these tables are empty.

-- 1. Which artist is which in other databases.
create table if not exists public.artist_external_ids (
  artist_key  text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  source      text not null check (source in ('musicbrainz','wikidata','wikipedia','discogs','deezer','isni','ticketmaster')),
  external_id text not null check (length(external_id) between 1 and 300),
  updated_at  timestamptz not null default now(),
  primary key (artist_key, source)
);
create index if not exists artist_external_ids_lookup on public.artist_external_ids (source, external_id);

-- 2. Short bios. The text is Wikipedia's, CC BY-SA 4.0: show source_url and license wherever it appears.
create table if not exists public.artist_bios (
  artist_key  text primary key check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  extract     text not null check (length(extract) <= 2000),
  title       text not null,
  source_url  text not null check (source_url ~ '^https://'),
  license     text not null default 'CC BY-SA 4.0',
  revision    text,
  updated_at  timestamptz not null default now()
);

-- 3. Which song is which, with the facts that come along. preview_url is Deezer's own link and stops working at
--    preview_expires_at; ask Deezer for a fresh one with deezer_track_id. Never store the audio.
create table if not exists public.track_external_ids (
  song_id                  text primary key check (song_id ~ '^[A-Za-z0-9_-]{6,20}$'),
  artist_key               text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  title                    text,
  isrc                     text check (isrc is null or isrc ~ '^[A-Z0-9]{12}$'),
  musicbrainz_recording_id uuid,
  deezer_track_id          bigint,
  deezer_album_id          bigint,
  bpm                      smallint check (bpm is null or bpm between 1 and 400),
  label                    text,
  first_released           text check (first_released is null or first_released ~ '^\d{4}(-\d\d){0,2}$'),
  preview_url              text check (preview_url is null or preview_url ~ '^https://'),
  preview_expires_at       timestamptz,
  updated_at               timestamptz not null default now()
);
create index if not exists track_external_ids_artist on public.track_external_ids (artist_key);
create index if not exists track_external_ids_isrc on public.track_external_ids (isrc) where isrc is not null;

-- 4. Who produced and wrote each song (MusicBrainz, CC0).
create table if not exists public.track_credits (
  song_id     text not null check (song_id ~ '^[A-Za-z0-9_-]{6,20}$'),
  artist_key  text not null check (artist_key ~ '^[a-z0-9-]{1,80}$'),
  role        text not null check (role in ('producer','writer')),
  name        text not null check (length(name) between 1 and 200),
  position    smallint not null default 0,
  source      text not null default 'musicbrainz',
  updated_at  timestamptz not null default now(),
  primary key (song_id, role, name)
);
create index if not exists track_credits_artist on public.track_credits (artist_key);
create index if not exists track_credits_name on public.track_credits (lower(name));

-- 5. Upcoming shows, the same list the Events page shows.
create table if not exists public.artist_events (
  id          text primary key check (length(id) = 40),
  artist_key  text check (artist_key is null or artist_key ~ '^[a-z0-9-]{1,80}$'),
  artist      text not null,
  lineup      text[] not null default '{}',
  tour        text,
  event_date  date not null,
  event_time  text,
  venue       text,
  city        text,
  region      text,
  country     text,
  ticket_url  text check (ticket_url is null or ticket_url ~ '^https?://'),
  image_url   text,
  source      text not null,
  updated_at  timestamptz not null default now()
);
create index if not exists artist_events_artist on public.artist_events (artist_key, event_date);
create index if not exists artist_events_lineup on public.artist_events using gin (lineup);
create index if not exists artist_events_date on public.artist_events (event_date);

-- 6. Podcast feeds behind #podcasts: the hand-picked shows and the Podcast Index chart.
create table if not exists public.podcast_feeds (
  id                text primary key check (length(id) between 1 and 80),
  title             text not null,
  author            text,
  curated           boolean not null default false,
  chart_rank        integer check (chart_rank is null or chart_rank > 0),
  trend_score       numeric,
  language          text,
  feed_url          text,
  image_url         text,
  apple_url         text,
  podcast_index_url text,
  artist_keys       text[] not null default '{}',
  latest_episode_at timestamptz,
  updated_at        timestamptz not null default now()
);
create index if not exists podcast_feeds_rank on public.podcast_feeds (chart_rank);
create index if not exists podcast_feeds_artists on public.podcast_feeds using gin (artist_keys);

-- Row level security and privileges, the same for all six.
do $$
declare t text;
begin
  foreach t in array array['artist_external_ids','artist_bios','track_external_ids','track_credits','artist_events','podcast_feeds'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists "%s: public read" on public.%I', t, t);
    execute format('create policy "%s: public read" on public.%I for select to anon, authenticated using (true)', t, t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to anon, authenticated', t);
    execute format('grant select, insert, update, delete on public.%I to service_role', t);
  end loop;
end $$;
