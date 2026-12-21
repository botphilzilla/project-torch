"""Make sure artists without a YouTube channel show the RIGHT artist's songs and albums (Philip, Dec 21).

For an artist with no channel, the discography comes from a Deezer name search, and common names ("Love Song")
can pull a different artist. Here each such discography is checked against an independent source: the artist's
MusicBrainz release groups, but only when that MusicBrainz entry is the one Wikidata links to the artist
(data/wikidata.json "mb"), so the check never leans on the Deezer match itself.
  - Titles overlap: fine.
  - No overlap: the other Deezer artists with exactly that name are tried; the one whose albums match is pinned in
    data/disco_fix.csv. If none match, the discography is turned off ("none") rather than show someone else's.
  - No MusicBrainz reference: left as it is (counted as unverified in the log).
Hand fixes in data/disco_fix.csv always win. Log: data/disco_verify.json.
"""
import csv
import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "data/disco_fix.csv"
LOG = ROOT / "data/disco_verify.json"


def nt(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]|\b(deluxe|edition|remaster(ed)?|live|ep|single|version)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def dz(path):
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.deezer.com" + path, headers={"User-Agent": "TorchCharts/1.0"}), timeout=25).read())
    except Exception:
        return None
    time.sleep(0.15)
    return j


def main():
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    wd = (json.loads((ROOT / "data/wikidata.json").read_text(encoding="utf-8")).get("f") or {}) if (ROOT / "data/wikidata.json").exists() else {}
    mb = json.loads((ROOT / "data/mb.json").read_text(encoding="utf-8")) if (ROOT / "data/mb.json").exists() else {}
    rows = list(csv.DictReader(open(FIX, encoding="utf-8"))) if FIX.exists() else []
    fixed = {r["key"] for r in rows}
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    stats = {"ok": 0, "pinned": 0, "off": 0, "unverified": 0}
    add = []
    for k, a in arts.items():
        if a.get("channel_id") or a.get("hub") or k in fixed:
            continue
        p = ROOT / f"site/disco/{k}.json"
        if not p.exists():
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        al = d.get("al") or []
        if not al:
            continue
        m = mb.get(k) or {}
        wmb = (wd.get(k) or {}).get("mb")
        if not (m.get("rg") and wmb and m.get("id") == wmb):
            stats["unverified"] += 1
            continue
        ref = {nt(g[1]) for g in m["rg"] if len(g) > 1 and nt(g[1])}
        mine = {nt(x.get("ti")) for x in al if nt(x.get("ti"))}
        if len(ref) < 2 or (log.get(k) or {}).get("dz") == d.get("dz"):
            stats["ok" if ref & mine else "unverified"] += 1
            continue
        if ref & mine:
            log[k] = {"dz": d.get("dz"), "r": "ok", "t": date.today().isoformat()}
            stats["ok"] += 1
            continue
        # Wrong artist: try the other Deezer artists with exactly this name
        name = a["artist"]
        sr = dz("/search/artist?" + urllib.parse.urlencode({"q": name, "limit": 10}))
        if sr is None:
            continue  # Deezer unreachable: change nothing
        hits = [h for h in (sr.get("data") or []) if nt(h.get("name")) == nt(name) and h.get("id") != d.get("dz")]
        best = None
        for h in hits[:4]:
            t = {nt(x.get("title")) for x in (dz(f"/artist/{h['id']}/albums?limit=100") or {}).get("data") or []}
            n = len(ref & t)
            if n and (not best or n > best[0]):
                best = (n, h["id"])
        if best:
            add.append([k, str(best[1]), f"auto {date.today().isoformat()}: Deezer artist whose albums match MusicBrainz (was {d.get('dz')})"])
            stats["pinned"] += 1
        else:
            add.append([k, "none", f"auto {date.today().isoformat()}: Deezer {d.get('dz')} is another artist with this name (no album matches MusicBrainz)"])
            stats["off"] += 1
        log[k] = {"dz": d.get("dz"), "r": "fixed", "t": date.today().isoformat()}
    if add:
        with open(FIX, "a", encoding="utf-8", newline="") as fh:
            csv.writer(fh, lineterminator="\n").writerows(add)
    LOG.write_text(json.dumps(log, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"disco verify (no-channel artists): {stats}; fixes: " + ", ".join(f"{r[0]}->{r[1]}" for r in add[:30]))


if __name__ == "__main__":
    main()
