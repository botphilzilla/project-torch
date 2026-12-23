"""Deezer's public API (no key): which Deezer track each TORCH song is, with its ISRC, tempo and 30-second preview.

  data/deezer_tracks.json     {song id: {"t": checked, "d": track id, "al": album id, "n": title, "i": ISRC, "b": BPM, "s": seconds}}
                              or {"t": checked, "none": 1}
  data/deezer_previews.json   {song id: [preview URL, expiry]}, not kept in git: Deezer's preview links stop working after a
                              while, so the page asks Deezer for a fresh one when someone taps Play (site/v2/musicdata.js) and
                              this file only feeds the Supabase copy (scripts/supabase_sync.py).

A match needs the artist's own Deezer id and tracklists (from the discography, site/disco/<key>.json), the same title and the same kind of
recording (song_pool.same). Deezer allows 50 calls per 5 seconds; discography.dz keeps to 8 a second and waits when told to.
Audio is never downloaded or stored: Deezer forbids that.
"""
import os
import re
import time
import urllib.parse
from datetime import date

from build import SEP, nrm
from discography import dz
from song_pool import load, pool, same, save

OUT, PREV = "data/deezer_tracks.json", "data/deezer_previews.json"
SECONDS = int(os.environ.get("DEEZER_SECONDS", "600"))
REFRESH, RETRY = 90, 30  # days: matched songs, and songs Deezer did not have


def expires(url):
    m = re.search(r"exp=(\d{10})", url or "")
    return int(m.group(1)) if m else None


class NoAnswer(Exception):
    """Deezer refused, was too busy, or sent an error. Never the same thing as "Deezer has no such song"."""


def ask(path):
    for wait in (3, 10, None):
        r = dz(path)  # None or {} on any error (discography.get has already waited and tried again)
        if r and not r.get("error"):
            return r
        if wait:
            time.sleep(wait)
    raise NoAnswer(path)


def fit(song, title):
    """How well the words in a title's (brackets) agree with the song's own title: picks "O Holy Night (Adoration)" over
    "O Holy Night" for the Adoration video, and the plain version for everything else."""
    own = nrm(song["t"])
    words = [nrm(w) for b in re.findall(r"[\(\[]([^\)\]]*)[\)\]]", title or "") if not re.match(r"\s*(feat|ft|with)\b", b, re.I) for w in b.split()]
    return sum(1 if w in own else -1 for w in words if w)


def albums(song, disco):
    """The artist's own releases that hold this song, best first: [album id]."""
    c = [(-fit(song, t[0]), al.get("d") or "9999", al["id"]) for al in disco.get("al") or [] for t in al.get("tr") or [] if same(song, t[0])]
    return list(dict.fromkeys(i for _, _, i in sorted(c)))


def find(song, disco, tracks):
    """The full Deezer track, or None when Deezer has no sure match.
    TORCH already has every artist's tracklists from Deezer, so those come first; search is for what they do not list."""
    artist_id, hits = disco["dz"], []

    def own(xs):
        return [x for x in xs or [] if (x.get("artist") or {}).get("id") == artist_id and same(song, x.get("title"))]

    for al in albums(song, disco)[:2]:
        if al not in tracks:
            tracks[al] = ask(f"/album/{al}/tracks?limit=200").get("data") or []
        hits = own(tracks[al])
        if hits:
            break
    if not hits:
        words = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", song["t"])  # the readable title: the longest part that is not the artist's name
        parts = [p.strip() for p in SEP.split(words) if p and p.strip() and p.strip().lower() != song["a"].lower()]
        for title in dict.fromkeys(parts[:2]):
            q = 'artist:"%s" track:"%s"' % (song["a"].replace('"', ""), re.split(r"\s+(?:ft\.?|feat\.?)\s+", title, flags=re.I)[0].replace('"', ""))
            hits = own(ask("/search/track?" + urllib.parse.urlencode({"q": q, "limit": 15})).get("data"))
            if hits:
                break
    if not hits:
        return None
    best = max(hits, key=lambda x: (fit(song, x.get("title")), bool(x.get("preview")), x.get("rank") or 0))
    return ask(f"/track/{best['id']}")


def main():
    cache, prev, today = load(OUT, {}), {}, date.today()
    songs = pool()
    disco, tracks = {}, {}

    def lists(k):
        if k not in disco:
            disco[k] = load(f"site/disco/{k}.json", {})
        return disco[k]

    def due(s):
        c = cache.get(s["id"])
        return not c or (today - date.fromisoformat(c["t"])).days >= (RETRY if c.get("none") else REFRESH)

    todo = [s for s in songs if lists(s["k"]).get("dz") and due(s)]
    todo.sort(key=lambda s: not albums(s, lists(s["k"])))  # songs on a known tracklist first; the sort keeps the order otherwise
    t0, n, hit, quiet = time.time(), 0, 0, 0
    for s in todo:
        if time.time() - t0 > SECONDS:
            break
        try:
            x, quiet = find(s, lists(s["k"]), tracks), 0
        except NoAnswer as e:  # not saved, so the next run asks again
            quiet += 1
            print(f"  no answer from Deezer: {e}")
            if quiet == 5:
                print("  stopping for now")
                break
            continue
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
