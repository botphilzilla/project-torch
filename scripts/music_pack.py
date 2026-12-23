"""Packs the free-API data for the page: site/d/md/<0-127>.json {artist key: {"bio": {...}, "s": {song id: {...}}}} (deploy only).

  bio  x text, u article, n article title                            (data/wiki_bio.json, Wikipedia, CC BY-SA 4.0)
  s    z Deezer track id (30-second preview), b BPM, i ISRC, l label (data/deezer_tracks.json + the discography)
       p producers [[producer page key or "", name]], w writers, m MusicBrainz recording id, d first released (data/song_credits.json)

site/v2/musicdata.js reads one pack for the artist on screen. Missing source files just mean fewer fields. Runs after v2_data.py,
which clears site/d.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT, N = ROOT / "site/d/md", 128


def load(p, d):
    try:
        return json.loads((ROOT / p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def fnv(s):  # same as fnv() in site/index.html
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def fold(n):
    return re.sub(r"[^a-z0-9]", "", n.lower())


def rows():
    """{artist key: {"bio", "s"}} for every artist with an uploaded song or a bio. Shared with supabase_sync.py."""
    bios, dz, cr = load("data/wiki_bio.json", {}), load("data/deezer_tracks.json", {}), load("data/song_credits.json", {})
    page = {fold(p["n"]): p["k"] for p in load("site/producers.json", {}).get("producers") or []}
    out = {}
    for f in sorted((ROOT / "site/artists").glob("*.json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        k, songs = a["k"], {}
        ids = [s["id"] for s in a.get("songs") or [] if s["id"] in dz or s["id"] in cr]
        label = {x["id"]: x.get("lb") for x in load(f"site/disco/{k}.json", {}).get("al") or []} if any((dz.get(i) or {}).get("al") for i in ids) else {}
        for i in ids:
            t, c = dz.get(i) or {}, cr.get(i) or {}
            r = {"z": t.get("d") if t.get("p") else None, "b": t.get("b"), "i": t.get("i") or c.get("i"), "l": label.get(t.get("al")),
                 "p": [[page.get(fold(n), ""), n] for n in c.get("p") or []], "w": c.get("w"), "m": c.get("mb"), "d": c.get("d")}
            r = {x: y for x, y in r.items() if y}
            if r:
                songs[i] = r
        b = bios.get(k) or {}
        row = {**({"bio": {x: b[x] for x in ("x", "u", "n")}} if b.get("x") else {}), **({"s": songs} if songs else {})}
        if row:
            out[k] = row
    # Artists with no songs yet can still have a bio. Artists removed from TORCH are not in the index, so theirs goes too.
    keys = {x["k"] for x in load("site/data.json", {}).get("index") or []}
    for k, b in bios.items():
        if b.get("x") and k not in out and k in keys:
            out[k] = {"bio": {x: b[x] for x in ("x", "u", "n")}}
    return out


def main():
    packs, R = defaultdict(dict), rows()
    for k, r in R.items():
        packs[fnv(k) % N][k] = r
    OUT.mkdir(parents=True, exist_ok=True)
    for i in range(N):  # every pack exists, so a miss is an empty answer and not a missing file
        (OUT / f"{i}.json").write_text(json.dumps(packs.get(i, {}), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    S = [s for r in R.values() for s in (r.get("s") or {}).values()]
    print(f"music data: {sum(1 for r in R.values() if r.get('bio'))} bios, {sum(1 for s in S if s.get('z'))} previews, "
          f"{sum(1 for s in S if s.get('p') or s.get('w'))} songs with credits")


if __name__ == "__main__":
    main()
