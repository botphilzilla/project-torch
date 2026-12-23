"""MusicBrainz artist data for TORCH (Philip, Dec 21). MusicBrainz core data is CC0.

For each artist: type (person/group), begin/end dates and areas, band members with their years,
ISNI, links (Wikidata, Discogs, official site, socials) and release groups (title, first release date,
type) for release anniversaries and to check Discogs releases.  -> data/mb.json {key: {...}}

Which MusicBrainz artist is which TORCH artist (never a bare name match):
  1. data/mb_fix.csv (key,mbid) hand fixes; "-" blocks an artist.
  2. The artist's Wikidata item says its MusicBrainz id (P434, data/wikidata.json).
  3. An exact-name search hit whose MusicBrainz links include the artist's YouTube channel,
     Deezer artist page or Wikidata item.
MusicBrainz allows 1 request a second with a named User-Agent; this keeps to ~1.1s and stops after
MB_SECONDS, oldest-checked artists first, refreshing each artist every 30 days.
"""
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/mb.json"
UA = "TORCH/2.0 (info@torchcharts.com)"  # MusicBrainz asks for app/version (contact)
SECONDS = int(os.environ.get("MB_SECONDS", "1200"))
LAST = [0.0]


def get(path, **q):
    q["fmt"] = "json"
    u = "https://musicbrainz.org/ws/2/" + path + "?" + urllib.parse.urlencode(q)
    for a in range(6):
        wait = 1.1 - (time.time() - LAST[0])
        if wait > 0:
            time.sleep(wait)
        LAST[0] = time.time()
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 503 or a == 5:
                print(f"  HTTP {e.code} for {u[:90]}: {e.read()[:160]!r}")
            # 503 = MusicBrainz busy / rate limit. Double the wait each time (2, 4, 8, 16, 32 s): the shared limit clears in
            # seconds, and the old 30-180 s waits used up a whole run on about 7 artists (Dec 22).
            time.sleep(max(2 ** (a + 1), int(e.headers.get("Retry-After") or 0)) if e.code == 503 else 5 * (a + 1))
        except Exception as e:  # noqa: BLE001
            print(f"  {type(e).__name__} {e} for {u[:90]}")
            time.sleep(5 * (a + 1))
    raise RuntimeError("musicbrainz unreachable")


def load(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return d


def fold(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").casefold())


def lookup(mbid):
    a = get("artist/" + mbid, inc="url-rels+artist-rels+aliases")
    if not a:
        return None
    urls = [r["url"]["resource"] for r in a.get("relations", []) if r.get("target-type") == "url" and r.get("url")]
    mem = []
    for r in a.get("relations", []):
        if r.get("target-type") == "artist" and r.get("type") == "member of band" and r.get("direction") == "backward":
            mem.append({"n": r["artist"]["name"], "f": (r.get("begin") or "")[:4], "t": (r.get("end") or "")[:4], "e": 1 if r.get("ended") else 0,
                        **({"r": ", ".join(r.get("attributes", [])[:3])} if r.get("attributes") else {})})
    out = {"id": mbid, "n": a.get("name", ""), "ty": a.get("type") or "", "b": (a.get("life-span") or {}).get("begin") or "",
           "e": (a.get("life-span") or {}).get("end") or "", "ar": (a.get("area") or {}).get("name") or "",
           "ba": (a.get("begin-area") or {}).get("name") or "", "u": urls[:40]}
    if a.get("isnis"):
        out["isni"] = a["isnis"][0]
    if mem:
        out["m"] = mem[:30]
    for u in urls:
        m = re.search(r"wikidata\.org/wiki/(Q\d+)", u)
        if m:
            out["wd"] = m.group(1)
        m = re.search(r"discogs\.com/artist/(\d+)", u)
        if m:
            out["dc"] = m.group(1)
    rg, off = [], 0
    while off < 300:
        j = get("release-group", artist=mbid, limit=100, offset=off)
        if not j:
            break
        for g in j.get("release-groups", []):
            if g.get("secondary-types") and any(t in ("Compilation", "Live", "Remix", "DJ-mix", "Interview", "Spokenword") for t in g["secondary-types"]):
                continue
            rg.append([g["id"], g.get("title", ""), g.get("first-release-date") or "", (g.get("primary-type") or "").lower()])
        off += 100
        if off >= j.get("release-group-count", 0):
            break
    out["rg"] = rg
    return {k: v for k, v in out.items() if v not in ("", [], None)}


def verified(a, urls, qid, dz):
    t = " ".join(urls)
    return bool((a.get("channel_id") and a["channel_id"] in t) or (dz and re.search(r"deezer\.com/(?:\w+/)?artist/%s\b" % dz, t))
                or (qid and "wikidata.org/wiki/%s" % qid in t))


def main():
    with open(ROOT / "data/artists.csv", newline="", encoding="utf-8") as f:
        arts = [r for r in csv.DictReader(f) if r.get("key") and not r.get("hub")]
    cache = load(OUT, {})
    wd = (load(ROOT / "data/wikidata.json", {}).get("f")) or {}
    wq = (load(ROOT / "data/wikidata.json", {}).get("qid")) or {}
    dzs = load(ROOT / "data/disco_dz.json", {})
    forced = {}
    fp = ROOT / "data/mb_fix.csv"
    if fp.exists():
        with open(fp, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                forced[r["key"].strip()] = (r.get("mbid") or "").strip()
    today = date.today()

    def age(k):
        c = cache.get(k)
        return (today - date.fromisoformat(c["t"])).days if c and c.get("t") else 9999

    todo = [a for a in arts if age(a["key"]) >= 30 or (forced.get(a["key"]) and forced[a["key"]] != (cache.get(a["key"]) or {}).get("id"))]
    todo.sort(key=lambda a: (-age(a["key"]), not (a.get("channel_id"))))
    t0, done, found = time.time(), 0, 0
    for a in todo:
        if time.time() - t0 > SECONDS:
            break
        k = a["key"]
        dz = (dzs.get(k) or {}).get("dz") or (load(ROOT / f"site/disco/{k}.json", {}) or {}).get("dz") or ""
        try:
            mbid = forced.get(k) or (wd.get(k) or {}).get("mb") or ""
            if mbid == "-":
                cache[k] = {"t": today.isoformat(), "none": 1}
                continue
            if not mbid:
                j = get("artist", query='artist:"%s"' % a["artist"].replace('"', ""), limit=5) or {}
                hits = [h for h in j.get("artists", []) if h.get("score", 0) >= 90 and fold(h.get("name")) == fold(a["artist"])][:3]
                for h in hits:
                    full = lookup(h["id"])
                    if full and verified(a, full.get("u", []), wq.get(k), dz):
                        cache[k] = {"t": today.isoformat(), **full}
                        found += 1
                        break
                else:
                    cache[k] = {"t": today.isoformat(), "none": 1}
            else:
                full = lookup(mbid)
                cache[k] = {"t": today.isoformat(), **(full or {"none": 1})}
                found += 1 if full else 0
            done += 1
            fails = 0
        except RuntimeError:
            fails = locals().get("fails", 0) + 1  # skip this artist; stop only if MusicBrainz keeps refusing
            if fails >= 3:
                print("  MusicBrainz not answering; stopping for now")
                break
    OUT.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    have = sum(1 for x in cache.values() if x.get("id"))
    print(f"  MusicBrainz: checked {done}, matched {found} this run; {have} artists matched in all, {max(len(todo) - done, 0)} waiting")


if __name__ == "__main__":
    main()
