"""Deezer's public API (no key): which Deezer track each TORCH song is, with its ISRC, tempo and 30-second preview.

  data/deezer_tracks.json     {song id: {"t": checked, "d": track id, "al": album id, "n": title, "i": ISRC, "b": BPM, "s": seconds}}
                              or {"t": checked, "none": 1}
  data/deezer_previews.json   {song id: [preview URL, expiry]}, not kept in git: Deezer's preview links stop working after a
                              while, so the page asks Deezer for a fresh one when someone taps Play (site/v2/musicdata.js) and
                              this file only feeds the Supabase copy (scripts/supabase_sync.py).

A match needs the artist's own Deezer id (from the discography, site/disco/<key>.json), the same title and the same kind of
recording (song_pool.same). Deezer allows 50 calls per 5 seconds; discography.dz keeps to 8 a second and waits when told to.
Audio is never downloaded or stored: Deezer forbids that.
"""
import os
import re
import time
import urllib.parse
from datetime import date

from discography import dz
from song_pool import load, pool, same, save

OUT, PREV = "data/deezer_tracks.json", "data/deezer_previews.json"
SECONDS = int(os.environ.get("DEEZER_SECONDS", "600"))
REFRESH, RETRY = 90, 30  # days: matched songs, and songs Deezer did not have


def expires(url):
    m = re.search(r"exp=(\d{10})", url or "")
    return int(m.group(1)) if m else None


def find(song, artist_id):
    """The full Deezer track, None when Deezer has no sure match, or "down" when Deezer did not answer."""
    from build import SEP  # the readable title: the longest part that is not the artist's name
    words = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", song["t"])
    parts = [p.strip() for p in SEP.split(words) if p and p.strip() and p.strip().lower() != song["a"].lower()]
    for title in dict.fromkeys(parts[:2]):
        q = 'artist:"%s" track:"%s"' % (song["a"].replace('"', ""), re.split(r"\s+(?:ft\.?|feat\.?)\s+", title, flags=re.I)[0].replace('"', ""))
        r = dz("/search/track?" + urllib.parse.urlencode({"q": q, "limit": 15}))
        if r is None:
            return "down"
        hits = [x for x in r.get("data") or [] if (x.get("artist") or {}).get("id") == artist_id and same(song, x.get("title"), (x.get("album") or {}).get("title") if "live" in (x.get("title") or "").lower() else "")]
        if hits:
            best = max(hits, key=lambda x: (bool(x.get("preview")), x.get("rank") or 0))
            full = dz(f"/track/{best['id']}")
            return "down" if full is None else full or None
    return None


def main():
    cache, prev, today = load(OUT, {}), {}, date.today()
    songs = pool()
    ids = {}

    def artist_id(k):
        if k not in ids:
            ids[k] = load(f"site/disco/{k}.json", {}).get("dz")
        return ids[k]

    def due(s):
        c = cache.get(s["id"])
        return not c or (today - date.fromisoformat(c["t"])).days >= (RETRY if c.get("none") else REFRESH)

    todo = [s for s in songs if artist_id(s["k"]) and due(s)]
    t0, n, hit = time.time(), 0, 0
    for s in todo:
        if time.time() - t0 > SECONDS:
            break
        x = find(s, artist_id(s["k"]))
        if x == "down":
            print("  Deezer did not answer; stopping for now")
            break
        n += 1
        if not x:
            cache[s["id"]] = {"t": today.isoformat(), "none": 1}
            continue
        hit += 1
        row = {"t": today.isoformat(), "d": x["id"], "al": (x.get("album") or {}).get("id"), "n": x.get("title"), "i": (x.get("isrc") or "").upper(),
               "b": round(x.get("bpm") or 0), "s": x.get("duration"), "p": 1 if x.get("preview") else 0}
        cache[s["id"]] = {k: v for k, v in row.items() if v}
        if x.get("preview"):
            prev[s["id"]] = [x["preview"], expires(x["preview"])]
    live = {s["id"] for s in songs}
    cache = {k: v for k, v in cache.items() if k in live}  # songs that left TORCH leave here too
    save(OUT, cache)
    save(PREV, prev)
    ok = [c for c in cache.values() if c.get("d")]
    print(f"  Deezer tracks: {n} songs checked, {hit} matched; {len(ok)} matched in all ({sum(1 for c in ok if c.get('i'))} with ISRC, "
          f"{sum(1 for c in ok if c.get('b'))} with BPM), {len(todo) - n} waiting")


if __name__ == "__main__":
    main()
