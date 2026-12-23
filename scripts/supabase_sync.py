"""Copies the free music data into Supabase (supabase/migrations/2026_12_free_music_data.sql). Nightly, never from a page.

Needs SUPABASE_SECRET_KEY (the "sb_secret_..." key; GitHub secret). Without it, or before the migration has been run, this
says so and stops without an error, and the website carries on from its own files.

Each table is written in batches of 500 (insert, or update when the row exists). Rows this run did not write are then deleted, so
an artist or song removed from TORCH leaves the database too. A table that failed part way, or that has nothing to write, is left
alone, so a missing file can never empty it.
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from music_pack import load, rows

URL = os.environ.get("SUPABASE_URL", "https://mdulvyiuzsvqwkppacwy.supabase.co").rstrip("/") + "/rest/v1/"
KEY = os.environ.get("SUPABASE_SECRET_KEY", "").strip()
NOW = datetime.now(timezone.utc).isoformat()
BATCH = 500


class Missing(Exception):
    """The table is not there yet: the migration has not been run."""


def call(method, path, body=None, prefer="return=minimal"):
    h = {"apikey": KEY, "Content-Type": "application/json", "Prefer": prefer, "User-Agent": "TORCH/2.0"}
    if KEY.startswith("eyJ"):  # the older service_role key is a login token and goes in both headers
        h["Authorization"] = "Bearer " + KEY
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    for a in range(5):
        try:
            urllib.request.urlopen(urllib.request.Request(URL + path, data=data, headers=h, method=method), timeout=60).read()
            return
        except urllib.error.HTTPError as e:
            msg = e.read()[:300].decode("utf-8", "replace")
            if e.code == 404 and "PGRST205" in msg:
                raise Missing(path.split("?")[0]) from None
            if e.code != 429 and e.code < 500:
                raise RuntimeError(f"HTTP {e.code} {msg}") from None
        except OSError as e:
            msg = type(e).__name__
        time.sleep(2 ** a)
    raise RuntimeError("no answer: " + msg)


def push(table, keys, items):
    """Write every row, then drop the ones this run did not write."""
    if not items:
        print(f"  {table}: nothing to write, left as it is")
        return
    items = list({tuple(x[k] for k in keys): x for x in items}.values())
    for i in range(0, len(items), BATCH):
        call("POST", f"{table}?on_conflict={','.join(keys)}", [{**x, "updated_at": NOW} for x in items[i:i + BATCH]], "resolution=merge-duplicates,return=minimal")
    call("DELETE", f"{table}?updated_at=lt.{urllib.parse.quote(NOW)}")
    print(f"  {table}: {len(items)} rows")


https = lambda u: u if re.match(r"https://", u or "") else None


def tables():
    R = rows()
    mb, wf = load("data/mb.json", {}), load("data/wikidata.json", {}).get("f") or {}
    tm = load("data/tm_events.json", {}).get("a") or {}
    dz, cr, pv, bios = (load("data/" + f, {}) for f in ("deezer_tracks.json", "song_credits.json", "deezer_previews.json", "wiki_bio.json"))
    disco = load("data/disco_dz.json", {})
    keys = {x["k"] for x in load("site/data.json", {}).get("index") or []}

    ids = []
    for k in sorted(keys):
        m, w = mb.get(k) or {}, wf.get(k) or {}
        for s, v in (("musicbrainz", m.get("id") or w.get("mb")), ("wikidata", w.get("q") or m.get("wd")), ("wikipedia", w.get("wp")), ("discogs", m.get("dc") or w.get("dc")),
                     ("isni", m.get("isni")), ("deezer", load(f"site/disco/{k}.json", {}).get("dz") or (disco.get(k) or {}).get("dz")), ("ticketmaster", (tm.get(k) or {}).get("id"))):
            if v:
                ids.append({"artist_key": k, "source": s, "external_id": str(v)})
    yield "artist_external_ids", ["artist_key", "source"], ids

    yield "artist_bios", ["artist_key"], [{"artist_key": k, "extract": b["x"], "title": b["n"], "source_url": b["u"], "revision": b.get("r")}
                                          for k, b in bios.items() if b.get("x") and k in keys]
    tracks, people = [], []
    for k, r in R.items():
        for i, s in (r.get("s") or {}).items():
            t, c, (url, exp) = dz.get(i) or {}, cr.get(i) or {}, pv.get(i) or (None, None)
            isrc = s.get("i") if re.fullmatch(r"[A-Z0-9]{12}", s.get("i") or "") else None
            tracks.append({"song_id": i, "artist_key": k, "title": t.get("n") or c.get("n"), "isrc": isrc, "musicbrainz_recording_id": s.get("m"),
                           "deezer_track_id": t.get("d"), "deezer_album_id": t.get("al"), "bpm": s.get("b"), "label": s.get("l"),
                           "first_released": s.get("d") if re.fullmatch(r"\d{4}(-\d\d){0,2}", s.get("d") or "") else None, "preview_url": https(url),
                           "preview_expires_at": datetime.fromtimestamp(exp, timezone.utc).isoformat() if exp else None})
            for role, names in (("producer", c.get("p")), ("writer", c.get("w"))):
                people += [{"song_id": i, "artist_key": k, "role": role, "name": n[:200], "position": j} for j, n in enumerate(names or [])]
    yield "track_external_ids", ["song_id"], tracks
    yield "track_credits", ["song_id", "role", "name"], people

    yield "artist_events", ["id"], [
        {"id": hashlib.sha1("|".join([e["a"], e["d"], e.get("c") or "", e.get("v") or ""]).lower().encode()).hexdigest(), "artist_key": e.get("k") or None, "artist": e["a"],
         "lineup": e.get("ks") or [], "tour": e.get("tour") or None, "event_date": e["d"], "event_time": e.get("tm") or None, "venue": e.get("v") or None, "city": e.get("c") or None,
         "region": e.get("r") or None, "country": e.get("cn") or None, "ticket_url": e["u"] if re.match(r"https?://", e.get("u") or "") else None,
         "image_url": https(e.get("im")), "source": e.get("src") or "submitted"} for e in load("site/events.json", {}).get("events") or []]

    pods, seen = [], set()
    for s in load("data/podcasts_curated.json", {}).get("shows") or []:
        if s.get("active"):
            seen.add(str(s.get("podcast_index_id") or ""))
            pods.append({"id": "torch:" + s["key"], "title": s["title"], "author": s.get("host") or None, "curated": True, "chart_rank": None, "trend_score": None, "language": s.get("language") or None,
                         "feed_url": s.get("rss_url") or None, "image_url": None, "apple_url": f"https://podcasts.apple.com/podcast/id{s['itunes_id']}" if s.get("itunes_id") else None,
                         "podcast_index_url": f"https://podcastindex.org/podcast/{s['podcast_index_id']}" if s.get("podcast_index_id") else None,
                         "artist_keys": [a if isinstance(a, str) else a.get("key") for a in s.get("artist_links") or []], "latest_episode_at": None})
    for n, x in enumerate(load("site/podcasts.json", {}).get("l") or [], 1):
        if x["id"] not in seen:
            pods.append({"id": x["id"], "title": x["t"], "author": x.get("au") or None, "curated": False, "chart_rank": n, "trend_score": x.get("sc"), "language": x.get("lang") or None,
                         "feed_url": x.get("au_url") or None, "image_url": https(x.get("im")), "apple_url": x.get("ap"), "podcast_index_url": x.get("pi"), "artist_keys": [],
                         "latest_episode_at": datetime.fromtimestamp(x["ep"], timezone.utc).isoformat() if x.get("ep") else None})
    yield "podcast_feeds", ["id"], pods


def main():
    if not KEY:
        print("  no SUPABASE_SECRET_KEY yet; database copy skipped")
        return
    bad = 0
    for name, keys, items in tables():
        try:
            push(name, keys, items)
        except Missing as e:
            print(f"  table {e} is not in Supabase yet: run supabase/migrations/2026_12_free_music_data.sql. Skipped.")
            return
        except RuntimeError as e:
            bad += 1
            print(f"  {name} failed, kept as it was: {e}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
