# Free music data: what is connected and how it runs

Pages never call these services while loading. Jobs read them, save small files in `data/`, and `scripts/music_pack.py` packs
what the pages need. `scripts/supabase_sync.py` keeps a copy in Supabase. The one exception is a tap on Play, which asks Deezer
for a fresh 30-second sample because Deezer's links expire.

| Service | Script | When | Key |
| --- | --- | --- | --- |
| MusicBrainz artists, members, release dates | `musicbrainz.py`, `members.py`, `label_info.py` | every 2 hours | none |
| MusicBrainz song credits | `song_credits.py` | every 2 hours, charts first | none |
| Cover Art Archive | links from `discogs.py` | in the page | none |
| Wikidata facts, awards, socials, pageviews | `wiki.py`, `awards.py` | nightly / weekly | none |
| Wikipedia bios (CC BY-SA 4.0, always credited) | `wiki_bio.py` | nightly, each monthly | none |
| Deezer albums, tracklists, photos | `discography.py` | nightly | none |
| Deezer track match, ISRC, BPM, samples | `deezer_tracks.py` | nightly | none |
| Podcast Index | `podcasts.py`, `podcast_shows.py`, `podcast_discover.py` | nightly / Mondays | `PODCASTINDEX_KEY`, `PODCASTINDEX_SECRET` |
| Ticketmaster | `events.py` | nightly; one check per artist a day, 4,000 calls a day at most | `TICKETMASTER_API_KEY` |
| ESV, API.Bible | `functions/api/scripture.js` | when a reader picks that version | off, see below |

Every key is optional. Without it that job prints one line and stops, and the page simply has less on it.

**ESV and API.Bible stay off** until there is written permission or a paid licence: both free plans are for sites that make no
money. The terms are quoted at the top of `functions/api/scripture.js`.

**Matching is strict.** Same artist by id, same title, same kind of recording (live, remix, acoustic). No match beats a wrong one.

**Supabase:** run `supabase/migrations/2026_12_free_music_data.sql` once, then save `SUPABASE_SECRET_KEY` as a GitHub secret.
