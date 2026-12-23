"""Upcoming concerts and tours: site/events.json.

Two sources:
- data/events.csv: shows submitted through the site's "Submit a show" form, added by hand once
  Philip approves them (approved=yes).
- Ticketmaster's Discovery API, for every artist (charting ones first, each at most once a day), once the free key is
  saved as the GitHub secret TICKETMASTER_API_KEY. Without the key this part is skipped.
- data/tour_events.json: shows from artists' own websites and promoters (scripts/tour_pages.py).
- Bandsintown's Events API, for the same artists, once Bandsintown approves an app ID and it is
  saved as the GitHub secret BANDSINTOWN_APP_ID. Without it this part is skipped.
The same show from two sources (same artist, date and city) is listed once.
"""
import csv, json, os, re, time, unicodedata, urllib.error, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("TICKETMASTER_API_KEY", "").strip()
BIT = os.environ.get("BANDSINTOWN_APP_ID", "").strip()
MAX_ARTISTS = 600


def nsp(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def bit(artist):
    u = "https://rest.bandsintown.com/artists/" + urllib.parse.quote(artist.replace("/", "%252F"), safe="%") + "/events?" + urllib.parse.urlencode({"app_id": BIT, "date": "upcoming"})
    for wait in (0, 3):
        if wait:
            time.sleep(wait)
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/json"}), timeout=20).read())
            time.sleep(0.3)
            return j if isinstance(j, list) else []
        except urllib.error.HTTPError as e:
            if e.code in (429, 503):
                continue
            return []
        except Exception:
            continue
    return []


TM_FILE = ROOT / "data/tm_events.json"
TM_DAY = int(os.environ.get("TM_MAX_CALLS", "4000"))  # calls a day; Ticketmaster allows 5,000, the rest is spare
TM_SECONDS = int(os.environ.get("TM_SECONDS", "420"))
TM_LAST = [0.0]


class TmStop(Exception):
    """No more Ticketmaster calls this run: the key was refused, the day's quota is used up, or it is not answering."""


def tm_get(path, cache, **q):
    """One Ticketmaster call: at most 4 a second (5 allowed), counted against the day's quota, with growing waits on 429 and 5xx."""
    for wait in (0, 2, 6, 15):
        if cache["calls"] >= TM_DAY:
            raise TmStop(f"daily limit of {TM_DAY} calls reached")
        time.sleep(max(wait, 0.25 - (time.time() - TM_LAST[0]), 0))
        TM_LAST[0] = time.time()
        cache["calls"] += 1
        try:
            u = "https://app.ticketmaster.com/discovery/v2/" + path + ".json?" + urllib.parse.urlencode({"apikey": KEY, **q})
            return json.loads(urllib.request.urlopen(u, timeout=20).read()).get("_embedded") or {}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise TmStop("the key was refused (HTTP %d)" % e.code)
            if e.code != 429 and e.code < 500:
                return {}
        except (OSError, ValueError):
            continue
    raise TmStop("not answering")


def tm_shows(k, a, cache, today):
    """An artist's upcoming shows. The exact-name match gives Ticketmaster's own artist id, which is used from then on."""
    aid = (cache["a"].get(k) or {}).get("id")
    q = {"attractionId": aid} if aid else {"keyword": a, "classificationName": "music"}
    out = []
    for ev in tm_get("events", cache, size=50, sort="date,asc", **q).get("events") or []:
        emb = ev.get("_embedded") or {}
        me = next((x for x in emb.get("attractions") or [] if (x.get("id") == aid if aid else norm(x.get("name")) == norm(a))), None)
        st = (ev.get("dates") or {}).get("start") or {}
        if not me or not st.get("localDate") or st["localDate"] < today or ((ev.get("dates") or {}).get("status") or {}).get("code") == "cancelled":
            continue
        aid = aid or me.get("id")
        v = (emb.get("venues") or [{}])[0]
        imgs = sorted((i for i in ev.get("images") or [] if i.get("ratio") == "16_9"), key=lambda i: abs((i.get("width") or 0) - 640))
        out.append({"k": k, "a": a, "tour": ev.get("name", "")[:120], "d": st["localDate"], "tm": (st.get("localTime") or "")[:5],
                    "v": v.get("name", ""), "c": (v.get("city") or {}).get("name", ""), "r": (v.get("state") or {}).get("stateCode", ""),
                    "cn": (v.get("country") or {}).get("name", ""), "u": ev.get("url", ""), "im": imgs[0]["url"] if imgs else "", "src": "ticketmaster"})
    return aid, out


def ticketmaster(ks, names, today):
    """Shows for every artist, each asked about at most once a day (data/tm_events.json), so the many deploys in a day don't
    spend the quota again. Artists on the charts come first, then whoever was checked longest ago."""
    try:
        cache = json.loads(TM_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    if cache.get("day") != today:
        cache.update(day=today, calls=0)
    cache.setdefault("a", {})
    cache["a"] = {k: v for k, v in cache["a"].items() if k in names}
    chart = {k: i for i, k in enumerate(ks)}
    due = [k for k in names if (cache["a"].get(k) or {}).get("t") != today]
    due.sort(key=lambda k: (k not in chart, chart.get(k, 0), (cache["a"].get(k) or {}).get("t", "")))
    t0, n = time.time(), 0
    for k in due:
        if time.time() - t0 > TM_SECONDS:
            break
        try:
            aid, ev = tm_shows(k, names[k], cache, today)
        except TmStop as e:
            print("Ticketmaster stopped for now:", e)
            break
        cache["a"][k] = {"t": today, **({"id": aid} if aid else {}), **({"ev": ev} if ev else {})}
        n += 1
    TM_FILE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    # Shows not confirmed for 3 days are not shown: they may have been called off
    old = date.fromordinal(date.today().toordinal() - 3).isoformat()
    out = [e for v in cache["a"].values() if v["t"] >= old for e in v.get("ev") or [] if e["d"] >= today]
    print(f"Ticketmaster: {n} artists checked now, {cache['calls']} calls today, {len(out)} shows")
    return out


def og_image(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
        h = urllib.request.urlopen(req, timeout=20).read(400000).decode("utf-8", "ignore")
    except Exception:
        return ""
    m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)(?::url)?["\'][^>]+content=["\']([^"\']+)', h, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\']', h, re.I)
    u = m.group(1).replace("&amp;", "&").strip() if m else ""
    return urllib.parse.urljoin(url, u) if u else ""


def main():
    today = date.today().isoformat()
    data = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    names = {x["k"]: x["a"] for x in data["index"]}
    out = []
    p = ROOT / "data/events.csv"
    for r in csv.DictReader(open(p, encoding="utf-8")) if p.exists() else []:
        if (r.get("approved") or "").strip().lower() not in ("yes", "y", "1") or (r.get("date") or "") < today:
            continue
        out.append({"k": r["artist_key"] if r["artist_key"] in names else "", "a": r["artist"] or names.get(r["artist_key"], ""),
                    "tour": r["tour"], "d": r["date"], "tm": r["time"], "v": r["venue"], "c": r["city"], "r": r["region"],
                    "cn": r["country"], "u": r["tickets"], "im": r["image"], "src": "submitted",
                    "ks": [k for k in (r.get("also") or "").split() if k in names], **({"fixed": 1} if (r.get("also") or "").strip() else {})})
    # Flyers: a submitted show without an image gets the tour poster from its own announcement or ticket page
    # (the page's og:image). Cached in data/event_images.json, so each page is read once.
    cp = ROOT / "data/event_images.json"
    cache = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    for e in out:
        u = e["u"]
        if e["im"] or not u.startswith("http"):
            continue
        if u not in cache:
            cache[u] = og_image(u)
        e["im"] = cache[u]
    cp.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    # Shows from artists' own websites and Christian tour promoters (scripts/tour_pages.py, schema.org data)
    tp = ROOT / "data/tour_events.json"
    if tp.exists():
        tl = [e for e in json.loads(tp.read_text(encoding="utf-8")) if e.get("d", "") >= today]
        out += tl
        print(f"Artist and promoter sites: {len(tl)} shows")
    seen, ks = set(), []
    if KEY or BIT:
        for g in ("All",) + tuple(k for k in data["artists"] if k != "All"):
            for e in data["artists"][g]:
                if e["k"] not in seen:
                    seen.add(e["k"]); ks.append(e["k"])
        for e in data["songs"].get("All", []):
            if e["k"] not in seen:
                seen.add(e["k"]); ks.append(e["k"])
    if KEY:
        out += ticketmaster(ks, names, today)
    else:
        print("No TICKETMASTER_API_KEY yet; Ticketmaster skipped")
    if BIT:
        found = 0
        for k in ks[:MAX_ARTISTS]:
            a = names.get(k)
            if not a:
                continue
            for ev in bit(a):
                if norm((ev.get("lineup") or [a])[0]) != norm(a) and norm(a) not in [norm(x) for x in ev.get("lineup") or []]:
                    continue
                d = (ev.get("datetime") or "")[:10]
                if not d or d < today:
                    continue
                v = ev.get("venue") or {}
                off = next((o.get("url") for o in ev.get("offers") or [] if o.get("url")), "")
                out.append({"k": k, "a": a, "tour": (ev.get("title") or "")[:120], "d": d, "tm": (ev.get("datetime") or "")[11:16],
                            "v": v.get("name", ""), "c": v.get("city", ""), "r": v.get("region", ""), "cn": v.get("country", ""),
                            "u": off or ev.get("url", ""), "im": (ev.get("artist") or {}).get("image_url") or (ev.get("artist") or {}).get("thumb_url") or "", "src": "bandsintown"})
                found += 1
        print(f"Bandsintown: {found} shows for {min(len(ks), MAX_ARTISTS)} artists checked")
    else:
        print("No BANDSINTOWN_APP_ID yet; Bandsintown skipped")
    # Package tours / festivals (Winter Jam etc., k == ""): an artist's own stop at one of them is folded into that
    # listing (artist added to its lineup "ks", still shown on their profile) instead of a second card (Philip, Dec 21)
    pkg = {}
    for e in out:
        if not e.get("k"):
            nm = re.sub(r"\b(19|20)\d\d\b|\btour\b", " ", nsp(e["a"]))
            nm = re.sub(r"\s+", " ", nm).strip()
            if len(nm) >= 5:
                pkg.setdefault(nm, []).append(e)
    def pkg_of(e):
        txt = " " + nsp(e.get("tour", "") + " " + e.get("v", "")) + " "
        for nm, L in pkg.items():
            if " " + nm + " " in txt:
                same = [x for x in L if x["d"] == e["d"]] or L
                return same[0]
        return None
    kept = []
    for e in out:
        if e.get("k"):
            p = pkg_of(e)
            if p is not None:
                if not p.get("ks"):  # the listing has no lineup of its own yet: add this artist
                    p["ks"] = [e["k"]]
                elif e["k"] not in p["ks"] and not p.get("fixed"):
                    p["ks"].append(e["k"])
                continue
        kept.append(e)
    out = kept
    uniq = {}
    for e in out:
        uniq.setdefault((norm(e["a"]), e["d"], norm(e["c"])), e)
    ev = sorted(uniq.values(), key=lambda e: (e["d"], e["tm"], e["a"].lower()))
    (ROOT / "site/events.json").write_text(json.dumps({"asof": today, "events": ev}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(ev)} upcoming shows")


if __name__ == "__main__":
    main()
