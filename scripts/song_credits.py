"""Producers and songwriters per song from MusicBrainz (CC0), plus the ISRC and first release date.

  data/song_credits.json  {song id: {"t": checked, "mb": recording id, "n": title, "i": ISRC, "d": first released, "p": [producers], "w": [writers]}}
                          or {"t": checked, "none": 1}

Two ways to find the recording, both tied to the right artist:
  1. The ISRC Deezer gave (scripts/deezer_tracks.py). One code is one recording.
  2. A title search limited to the artist's own MusicBrainz id (data/mb.json or Wikidata P434).
Runs in the enrich job, never while someone loads a page. musicbrainz.get keeps to one request a second, sends TORCH's contact
address and backs off on 503, MusicBrainz's "slow down" answer.
"""
import os
import time
from datetime import date

from musicbrainz import get
from song_pool import load, pool, same, save

OUT = "data/song_credits.json"
SECONDS = int(os.environ.get("CREDITS_SECONDS", "900"))
REFRESH, RETRY = 120, 45
WRITER = {"writer", "composer", "lyricist"}


def names(rels, types):
    """Names in MusicBrainz order, once each. Executive producers fund a record, they don't make the song, so they stay out."""
    return list(dict.fromkeys(r["artist"]["name"] for r in rels or [] if r.get("type") in types and r.get("artist") and "executive" not in (r.get("attributes") or [])))


def credits_of(rec):
    rels = rec.get("relations") or []
    works = [w for r in rels if r.get("work") for w in r["work"].get("relations") or []]
    out = {"mb": rec["id"], "n": rec.get("title"), "i": (rec.get("isrcs") or [""])[0], "d": rec.get("first-release-date"),
           "p": names(rels, {"producer"}), "w": names(works, WRITER)}
    return {k: v for k, v in out.items() if v}


def by_artist(rec, mbid):
    return any((c.get("artist") or {}).get("id") == mbid for c in rec.get("artist-credit") or [])


def find(song, mbid, isrc):
    recs = []
    if isrc:
        recs = [r for r in (get("isrc/" + isrc, inc="artist-credits") or {}).get("recordings") or [] if same(song, r.get("title"), r.get("disambiguation"))]
    if not recs and mbid:
        from build import SEP
        parts = [p.strip() for p in SEP.split(song["t"]) if p and p.strip() and p.strip().lower() != song["a"].lower()]
        title = (parts or [song["t"]])[0].split("(")[0].split("[")[0].replace("\\", "").replace('"', "").strip()
        if title:
            r = get("recording", query=f'arid:{mbid} AND recording:"{title}"', limit=25) or {}
            recs = [x for x in r.get("recordings") or [] if by_artist(x, mbid) and same(song, x.get("title"), x.get("disambiguation"))]
    # The earliest recording is the original; later rows are usually re-releases someone entered twice
    recs.sort(key=lambda r: (r.get("first-release-date") or "9999", r["id"]))
    best = None
    for r in recs[:2]:
        full = get("recording/" + r["id"], inc="artist-credits+isrcs+artist-rels+work-rels+work-level-rels")
        if full:
            c = credits_of(full)
            if c.get("p") or c.get("w"):
                return c
            best = best or c
    return best


def main():
    cache, today = load(OUT, {}), date.today()
    dzr, mb, wd = load("data/deezer_tracks.json", {}), load("data/mb.json", {}), load("data/wikidata.json", {}).get("f") or {}
    mbid = lambda k: (mb.get(k) or {}).get("id") or (wd.get(k) or {}).get("mb")
    songs = pool()

    def due(s):
        c = cache.get(s["id"])
        if not c:
            return True
        if c.get("none") and not c.get("i") and (dzr.get(s["id"]) or {}).get("i"):
            return True  # an ISRC has arrived since the last miss
        return (today - date.fromisoformat(c["t"])).days >= (RETRY if c.get("none") else REFRESH)

    todo = [s for s in songs if due(s) and (mbid(s["k"]) or (dzr.get(s["id"]) or {}).get("i"))]
    # Songs Genius already credits in full wait until the rest are done (the sort keeps chart order otherwise)
    full = {k.split(":")[0] + ":" + (c.get("m") or {}).get("id", "") for k, c in load("data/credits.json", {}).items() if c.get("p") and c.get("w")}
    todo.sort(key=lambda s: f"{s['k']}:{s['id']}" in full)
    t0, n, hit, fails = time.time(), 0, 0, 0
    for s in todo:
        if time.time() - t0 > SECONDS:
            break
        isrc = (dzr.get(s["id"]) or {}).get("i")
        try:
            c = find(s, mbid(s["k"]), isrc)
        except RuntimeError:
            fails += 1
            if fails >= 3:
                print("  MusicBrainz not answering; stopping for now")
                break
            continue
        fails, n = 0, n + 1
        hit += bool(c)
        cache[s["id"]] = {"t": today.isoformat(), **(c or {"none": 1, **({"i": isrc} if isrc else {})})}
        if n % 20 == 0:
            save(OUT, cache)
    live = {s["id"] for s in songs}
    cache = {k: v for k, v in cache.items() if k in live}
    save(OUT, cache)
    ok = [c for c in cache.values() if c.get("mb")]
    print(f"  song credits: {n} songs checked, {hit} found; {len(ok)} in all ({sum(1 for c in ok if c.get('p'))} with producers, "
          f"{sum(1 for c in ok if c.get('w'))} with writers), {len(todo) - n} waiting")


if __name__ == "__main__":
    main()
