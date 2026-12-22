"""Discography for artist profiles: site/disco/<key>.json, one file per artist.

Source: Deezer's public API (no key). The artist's Deezer id comes from data/labels.json (labels.py finds it).
Each release keeps title, type (album / ep / single), date, cover, label, tracks (title, length).
Listen links: Songlink (api.song.link, free, ~10 calls a minute without a key) turns the Deezer album link into
Spotify, Apple Music, YouTube Music, Amazon and Tidal links, for albums and EPs first. Releases it hasn't reached yet
fall back to search links on the site.
Each run works for a limited time: artists on this week's charts first, then everyone else with a Deezer id,
refreshing each artist about once a month.
"""
import json, os, re, threading, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site/disco"
LABELS = ROOT / "data/labels.json"
MAX_SECONDS = int(os.environ.get("DISCO_SECONDS", "600"))
SL_BUDGET = int(os.environ.get("DISCO_LINKS", "60"))
SEARCH_BUDGET = int(os.environ.get("DISCO_SEARCH", "200"))
REFRESH_DAYS = 30
UA = {"User-Agent": "TorchCharts/1.0 (https://torchcharts.com)"}
SL_PLAT = {"spotify": "sp", "appleMusic": "am", "youtubeMusic": "yt", "amazonMusic": "az", "tidal": "td"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def get(url, tries=3):
    for a in range(tries):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read())
            if isinstance(j, dict) and j.get("error") and "deezer" in url:
                if j["error"].get("code") == 4:  # quota: wait
                    time.sleep(6)
                    continue
                return {}
            return j
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(15 * (a + 1))
                continue
            return {}
        except Exception:
            time.sleep(3)
    return None


_rl = threading.Lock()
_next = [0.0]


def dz(path):
    # Deezer allows 50 requests per 5 seconds: space calls to ~8 a second across all threads.
    with _rl:
        w = _next[0] - time.time()
        if w > 0:
            time.sleep(w)
        _next[0] = max(time.time(), _next[0]) + 0.125
    return get("https://api.deezer.com" + path)


def fetch_artist(dzid, name, keep=None):
    """keep: a test on the label (data/disco_keep.csv / disco_keep_auto.json) for Deezer profiles that mix several
    same-name artists; only releases on those labels are kept, looking past the newest 120 to find them."""
    al = dz(f"/artist/{dzid}/albums?limit={400 if keep else 200}")
    if al is None:
        return None
    if not isinstance(al.get("data"), list):
        return "retry"  # Deezer answered with an error: try this artist again later, don't save an empty list
    rel = []
    seen = set()
    for x in al.get("data") or []:
        ty = (x.get("record_type") or "album").lower()
        k = (norm(x.get("title")), ty)
        if k in seen:  # same release listed twice (clean/explicit, deluxe region copies)
            continue
        seen.add(k)
        rel.append({"id": x["id"], "ti": x.get("title", ""), "ty": ty, "d": (x.get("release_date") or "")[:10],
                    "c": x.get("md5_image") or ""})
    rel.sort(key=lambda r: r["d"], reverse=True)
    rel = rel[:300 if keep else 120]
    with ThreadPoolExecutor(6) as ex:
        details = list(ex.map(lambda r: dz(f"/album/{r['id']}"), rel))
    for r, d in zip(rel, details):
        if d is None:
            return None
        if not d:
            continue
        if norm((d.get("artist") or {}).get("name")) != norm(name) and not any(norm(c.get("name")) == norm(name) for c in d.get("contributors") or []):
            r["skip"] = 1
            continue
        r["lb"] = (d.get("label") or "")[:80]
        if keep and not keep(r["lb"], r["ti"]):
            r["skip"] = 1
            continue
        r["n"] = d.get("nb_tracks") or 0
        r["up"] = d.get("upc") or ""
        ar = [c.get("name") for c in d.get("contributors") or [] if c.get("role") == "Main" and c.get("name")]
        if len(ar) > 1:
            r["ar"] = ar[:6]  # joint albums: every main artist gets credit
        r["tr"] = [[t.get("title", "")[:120], t.get("duration") or 0] for t in (d.get("tracks") or {}).get("data") or []]
    return [r for r in rel if not r.get("skip")]


def artist_pic(dzid):
    """The artist's Deezer photo (md5), used as the profile picture when the artist has no YouTube channel."""
    j = dz(f"/artist/{dzid}")
    if j is None:
        return None
    m = re.search(r"/images/artist/([0-9a-f]{32})/", (j or {}).get("picture_xl") or "")
    return m.group(1) if m else ""


def links(r, old):
    prev = {x["id"]: x.get("ln") for x in old}
    if prev.get(r["id"]):
        r["ln"] = prev[r["id"]]
        return True
    return False


def songlink(r):
    j = get("https://api.song.link/v1-alpha.1/links?" + urllib.parse.urlencode({"url": f"https://www.deezer.com/album/{r['id']}", "userCountry": "US"}), tries=2)
    time.sleep(6.5)  # stay under the free limit
    if not j:
        return j
    ln = {}
    for plat, short in SL_PLAT.items():
        u = ((j.get("linksByPlatform") or {}).get(plat) or {}).get("url")
        if u:
            ln[short] = u
    if j.get("pageUrl"):
        ln["sl"] = j["pageUrl"]
    return ln


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lab = json.loads(LABELS.read_text(encoding="utf-8")) if LABELS.exists() else {}
    import csv
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    # Removed artists (Philip, Dec 21): their albums go too, so they never show up anywhere on the site
    for f in list(OUT.glob("*.json")) + list((ROOT / "site/xr").glob("*.json")):
        if not f.stem.startswith("_") and f.stem not in arts:
            f.unlink()
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    charting = []
    for l in list(D.get("artists", {}).values()) + list(D.get("songs", {}).values()):
        for x in l:
            if x.get("k") and x["k"] not in charting:
                charting.append(x["k"])
    keys = [k for k in charting if k in arts] + sorted(k for k in arts if k not in charting)
    today = date.today()
    todo = []
    # Artists the label lookup never matched on Deezer (e.g. Lecrae, Andy Mineo): search Deezer by exact name here.
    dzp = ROOT / "data/disco_dz.json"
    DZ = json.loads(dzp.read_text(encoding="utf-8")) if dzp.exists() else {}
    searched, t_s = 0, time.time()
    for k in keys:
        if searched >= SEARCH_BUDGET or time.time() - t_s > MAX_SECONDS * 0.2:
            break
        if (lab.get(k) or {}).get("dz") or arts[k].get("hub") or k in DZ and (today - date.fromisoformat(DZ[k]["t"])).days < REFRESH_DAYS:
            continue
        r = dz("/search/artist?" + urllib.parse.urlencode({"q": arts[k]["artist"], "limit": 10}))
        if r is None:
            break
        hits = [a for a in (r.get("data") or []) if norm(a.get("name")) == norm(arts[k]["artist"])]
        # Same-name artists: the exact spelling and capitals win ("bodie" is not "Bodie"), then the most fans.
        exact = [a for a in hits if a.get("name") == arts[k]["artist"]]
        DZ[k] = {"t": today.isoformat(), **({"dz": max(exact or hits, key=lambda a: a.get("nb_fan") or 0)["id"]} if hits else {})}
        searched += 1
    # Hand fixes for a wrong Deezer match (data/disco_fix.csv: key,dz,note). dz "none" = no discography.
    fixp = ROOT / "data/disco_fix.csv"
    FIX = {r["key"]: r["dz"].strip() for r in csv.DictReader(fixp.open(encoding="utf-8"))} if fixp.exists() else {}
    for k, v in FIX.items():
        if k in arts:
            DZ[k] = {"t": "2999-01-01", **({"dz": int(v)} if v.isdigit() else {})}
            f = OUT / f"{k}.json"
            if f.exists():
                try:
                    if json.loads(f.read_text(encoding="utf-8")).get("dz") != (int(v) if v.isdigit() else None):
                        f.unlink()  # made from the wrong artist: fetch again
                except Exception:
                    pass
    # Merged same-name Deezer profiles: keep only this artist's labels (hand regex wins over the automatic check).
    KEEP, KEEPRX = {}, {}
    ap = ROOT / "data/disco_keep_auto.json"
    for k, v in (json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}).items():
        labs = {norm(x) for x in v.get("labels") or []}
        KEEP[k] = lambda lb, ti="", labs=labs: norm(lb) in labs
    kp = ROOT / "data/disco_keep.csv"
    for r in csv.DictReader(kp.open(encoding="utf-8")) if kp.exists() else []:
        # "title:<regex>" keeps releases by album title instead of label (crossover artists: Christian albums only)
        rx = re.compile(r["labels"][6:] if r["labels"].startswith("title:") else r["labels"], re.I)
        if r["labels"].startswith("title:"):
            KEEP[r["key"]] = lambda lb, ti="", rx=rx: bool(rx.search(ti or ""))
        else:
            KEEP[r["key"]] = lambda lb, ti="", rx=rx: bool(rx.search(lb or ""))
        KEEPRX[r["key"]] = r["labels"]
        f = OUT / f"{r['key']}.json"
        if f.exists() and json.loads(f.read_text(encoding="utf-8")).get("keep") != r["labels"]:
            f.unlink()  # made before this rule: fetch again
    dzp.write_text(json.dumps(DZ, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    for k in keys:
        dzid = (DZ.get(k) or {}).get("dz") if k in FIX else (lab.get(k) or {}).get("dz") or (DZ.get(k) or {}).get("dz")
        if not dzid:
            continue
        f = OUT / f"{k}.json"
        old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
        age = (today - date.fromisoformat(old["t"])).days if old and old.get("t") else 999
        # An empty result is usually Deezer throttling us, not an artist with no releases: try again after 2 days.
        if age >= REFRESH_DAYS or (old is not None and not old.get("al") and age >= 2):
            todo.append((age < 999 and bool(old and old.get("al")), k, dzid, old))
    todo.sort(key=lambda x: x[0])  # never-fetched first, chart artists ahead (stable sort keeps chart order)
    t0 = time.time()
    done, empties = 0, 0
    for _, k, dzid, old in todo:
        if time.time() - t0 > MAX_SECONDS * 0.6:
            break
        rel = fetch_artist(dzid, arts[k]["artist"], KEEP.get(k))
        if rel is None:
            print("discography: Deezer unreachable, stopping")
            break
        if rel == "retry":
            continue
        if not rel:
            empties += 1
            if empties >= 25:
                print("discography: 25 empty answers in a row, Deezer is likely throttling; stopping for today")
                break
            if old and old.get("al"):
                continue  # keep what we had
        else:
            empties = 0
        for r in rel:
            links(r, (old or {}).get("al", []))
        pc = "" if old and old.get("pc") == "" else artist_pic(dzid)  # "pc": "" = Deezer photo is someone else's (set by hand, e.g. jahaziel)
        (OUT / f"{k}.json").write_text(json.dumps({"k": k, "dz": dzid, "t": today.isoformat(), **({"pc": pc} if pc is not None else {}), "al": rel, **({"keep": KEEPRX[k]} if k in KEEPRX else {})}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        done += 1
    # Artist photos for files made before photos were saved (Philip, Dec 21: every artist needs a picture).
    pics = 0
    for k in keys:
        if pics >= int(os.environ.get("DISCO_PICS", "600")) or time.time() - t0 > MAX_SECONDS * 0.75:
            break
        f = OUT / f"{k}.json"
        if not f.exists():
            continue
        j = json.loads(f.read_text(encoding="utf-8"))
        if "pc" in j or not j.get("dz"):
            continue
        pc = artist_pic(j["dz"])
        pics += 1
        if pc is None:
            break
        j["pc"] = pc
        f.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Listen links for albums and EPs that don't have them yet, chart artists first.
    sl = 0
    for k in keys:
        if sl >= SL_BUDGET or time.time() - t0 > MAX_SECONDS:
            break
        f = OUT / f"{k}.json"
        if not f.exists():
            continue
        j = json.loads(f.read_text(encoding="utf-8"))
        ch = False
        for r in j["al"]:
            if r.get("ln") is not None or r["ty"] == "single" and k not in charting[:200]:
                continue
            if sl >= SL_BUDGET or time.time() - t0 > MAX_SECONDS:
                break
            ln = songlink(r)
            sl += 1
            if ln is None:
                break
            r["ln"] = ln
            ch = True
        if ch:
            f.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Search index of albums and EPs across all artists (site search).
    idx = []
    for f in sorted(OUT.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        idx += [[r["id"], r["ti"], j["k"], (r.get("d") or "")[:4], r.get("c", "")] for r in j["al"] if r["ty"] != "single"]
    (ROOT / "site/disco_index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"discography: {done} artists refreshed, {sl} Songlink lookups, {len(todo) - done} still to fetch")


if __name__ == "__main__":
    main()
