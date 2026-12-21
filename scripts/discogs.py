"""Older and indie releases from Discogs, checked against MusicBrainz and Deezer (Philip, Dec 21).

Discogs release data (titles, years, formats, labels) is CC0; prices and most images are not, so this keeps
only CC0 fields, never prices or Discogs images, and the site shows "Data provided by Discogs" with a link.
  - Discogs artist id: the artist's MusicBrainz links (data/mb.json) or Wikidata P1953 (data/wikidata.json).
  - Releases: api.discogs.com/artists/<id>/releases (no login needed, ~25 calls a minute), main-artist only.
  - Each release Deezer already lists is skipped (the discography shows it already). The rest are matched to
    MusicBrainz release groups by title: a match is "confirmed" and gets its release date and cover from the
    Cover Art Archive (MusicBrainz's open cover store). Unmatched ones still show, marked "Discogs".
  -> site/xr/<key>.json {"k", "dc", "t", "r": [{ti, y, d, ty, f, lb, mb, cf}]}  and data/discogs.json (when checked)
Stops after DISCOGS_SECONDS; each artist is re-checked every 30 days.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "TorchChartsBot/1.0 +https://torchcharts.com"
SECONDS = int(os.environ.get("DISCOGS_SECONDS", "1200"))
XR = ROOT / "site/xr"
LAST = [0.0]
TOKEN = os.environ.get("DISCOGS_TOKEN", "")  # optional personal token: 60 calls a minute and fewer blocks
KEY, SECRET = os.environ.get("DISCOGS_KEY", ""), os.environ.get("DISCOGS_SECRET", "")  # or the app's consumer key + secret
AUTH = ("Discogs token=" + TOKEN) if TOKEN else (f"Discogs key={KEY}, secret={SECRET}" if KEY and SECRET else "")


def load(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return d


def get(u):
    for a in range(4):
        wait = (1.1 if AUTH else 2.6) - (time.time() - LAST[0])  # 60 a minute with a token, 25 without
        if wait > 0:
            time.sleep(wait)
        LAST[0] = time.time()
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, **({"Authorization": AUTH} if AUTH else {})}), timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            print(f"  HTTP {e.code} for {u[:90]}: {e.read()[:160]!r}")
            time.sleep(20 if e.code == 429 else 5 * (a + 1))
        except Exception as e:  # noqa: BLE001
            print(f"  {type(e).__name__} {e} for {u[:90]}")
            time.sleep(5 * (a + 1))
    raise RuntimeError("discogs unreachable")


def fold(t):
    t = re.sub(r"\(.*?\)|\[.*?\]", "", (t or "").lower())
    t = re.sub(r"\s(feat|ft)\.?\s.*$", "", t)
    return re.sub(r"[^a-z0-9]", "", t)


def kind(fmt, mbty):
    if mbty in ("album", "ep", "single"):
        return mbty
    f = (fmt or "").lower()
    if "ep" in re.split(r"[^a-z]+", f):
        return "ep"
    if "single" in f or re.search(r'\b7"', f):
        return "single"
    return "album"


def main():
    mb = load(ROOT / "data/mb.json", {})
    wd = (load(ROOT / "data/wikidata.json", {}).get("f")) or {}
    seen = load(ROOT / "data/discogs.json", {})
    XR.mkdir(parents=True, exist_ok=True)
    today = date.today()
    ids = {}
    for k in set(mb) | set(wd):
        dc = (mb.get(k) or {}).get("dc") or (wd.get(k) or {}).get("dc")
        if dc and str(dc).isdigit():
            ids[k] = str(dc)

    def age(k):
        c = seen.get(k)
        return (today - date.fromisoformat(c["t"])).days if c else 9999

    withmb = {k for k, m in mb.items() if isinstance(m, dict) and m.get("rg")}
    todo = sorted((k for k in set(ids) | withmb if age(k) >= 30 or seen[k].get("dc") != ids.get(k) or seen[k].get("mb") != len(mb.get(k, {}).get("rg", []))),
                  key=lambda k: -age(k))
    print("  Discogs login:", "token" if TOKEN else "key + secret" if AUTH else "none")
    t0, done = time.time(), 0
    for k in todo:
        if time.time() - t0 > SECONDS:
            break
        dc = ids.get(k)
        try:
            rel, page = [], 1
            while dc and page <= 4:
                j = get(f"https://api.discogs.com/artists/{dc}/releases?sort=year&sort_order=asc&per_page=100&page={page}")
                if not j:
                    break
                rel += [r for r in j.get("releases", []) if r.get("role") == "Main" and r.get("title")]
                if page >= (j.get("pagination") or {}).get("pages", 1):
                    break
                page += 1
        except RuntimeError:
            print("  Discogs not answering; stopping for now")
            break
        done += 1
        dz = {fold(a.get("ti")) for a in (load(ROOT / f"site/disco/{k}.json", {}) or {}).get("al", [])}
        rg = {}
        for g in (mb.get(k) or {}).get("rg", []):
            rg.setdefault(fold(g[1]), g)
        out, have = [], set()
        for r in rel:
            f = fold(r["title"])
            if not f or f in dz or f in have:
                continue
            have.add(f)
            g = rg.get(f)
            x = {"ti": r["title"][:120], "y": r.get("year") or None, "ty": kind(r.get("format"), g[3] if g else ""),
                 "f": (r.get("format") or "")[:60], "lb": (r.get("label") or "")[:60],
                 "dg": f"https://www.discogs.com/{'master' if r.get('type') == 'master' else 'release'}/{r['id']}"}
            if g:
                x.update({"mb": g[0], "d": g[2], "cf": 1})
            out.append({kk: vv for kk, vv in x.items() if vv not in ("", None)})
        for f, g in rg.items():  # MusicBrainz release groups neither Deezer nor Discogs had (CC0 too)
            if f and f not in dz and f not in have and g[3] in ("album", "ep", "single"):
                have.add(f)
                out.append({k2: v2 for k2, v2 in {"ti": g[1][:120], "d": g[2], "y": int(g[2][:4]) if g[2][:4].isdigit() else None, "ty": g[3], "mb": g[0], "cf": 1, "src": "mb"}.items() if v2 not in ("", None)})
        out.sort(key=lambda x: (x.get("d") or str(x.get("y") or "")), reverse=True)
        seen[k] = {"t": today.isoformat(), "dc": dc, "mb": len((mb.get(k) or {}).get("rg", [])), "n": len(out)}
        p = XR / f"{k}.json"
        if out:
            p.write_text(json.dumps({"k": k, **({"dc": dc} if dc else {}), "t": today.isoformat(), "r": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        elif p.exists():
            p.unlink()
    (ROOT / "data/discogs.json").write_text(json.dumps(seen, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"  Discogs: checked {done} artists this run, {len(ids)} have a Discogs id, {sum(1 for x in seen.values() if x.get('n'))} with releases Deezer misses")


if __name__ == "__main__":
    main()
