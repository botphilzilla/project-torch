-- TORCH listening sharing (Philip, Dec 21): a My TORCH member can add their Last.fm username, and their public profile
-- shows what they are playing now, recent plays and top artists this week. Spotify listening reaches Last.fm through
-- Spotify's own "Connect to Last.fm" setting. Empty = not shared. Run once in the Supabase SQL editor.
alter table public.torchbearers add column if not exists lastfm text;
alter table public.torchbearers drop constraint if exists torchbearers_lastfm_ok;
alter table public.torchbearers add constraint torchbearers_lastfm_ok check (lastfm is null or lastfm ~ '^[A-Za-z][A-Za-z0-9_-]{1,14}$');
