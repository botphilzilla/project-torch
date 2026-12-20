"""Upcoming shows from artists' own websites and Christian tour promoters (allowed sources, Dec 20 2026).

Many artist and promoter sites publish their tour dates as schema.org Event / MusicEvent data (JSON-LD) so search
engines can show them. This reads only that public structured data, follows robots.txt, and never touches
Bandsintown, Songkick or ticket sites' own pages.
- Artist websites: Wikidata "official website" (P856) for artists TORCH has a Wikidata id for (data/awards_wd.json),
  cached in data/artist_sites.json and refreshed monthly. Add or fix one by hand in data/tour_sources.csv.
- data/tour_sources.csv  url,artist_key   promoter / tour pages (artist_key empty = match performers by name).
For each site: the home page plus up to 3 links on it that look like a tour page (/tour, /events, /shows...).
Writes data/tour_events.json, which events.py adds to Events and artist profiles (src "artist site").
Ticket link = the event's own ticket offer URL, else the tour page it was found on.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request, urllib.robotparser
from datetime import date
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITES = ROOT / "data/artist_sites.json"
HAND = ROOT / "data/tour_sources.csv"
OUT = ROOT / "data/tour_events.json"
UA = "TorchChartsBot/1.0 (+https://torchcharts.com; tour dates)"
SECONDS = int(os.environ.get("TOUR_SECONDS", "600"))
TOURISH = re.compile(r"/(tour|tours|tour-dates|events|shows|concerts|live|dates)(/|$|\?)", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def fetch(url, n=1500000):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"}), timeout=20)
        if "html" not in (r.headers.get("Content-Type") or "html"):
            return ""
        return r.read(n).decode("utf-8", "replace")
    except Exception:
        return ""


ROBOTS = {}


def allowed(url):
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(urllib.request.urlopen(urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA}), timeout=10).read().decode("utf-8", "replace").splitlines())
        except Exception:
            rp.parse([])
        ROBOTS[base] = rp
    return ROBOTS[base].can_fetch(UA, url)


def wikidata_sites(qids, cache):
    today = date.today()
    todo = [q for q in qids if q not in cache or (today - date.fromisoformat(cache[q]["t"])).days > 30]
    for i in range(0, len(todo), 50):
        q = urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(todo[i:i + 50]), "props": "claims", "format": "json"})
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request("https://www.wikidata.org/w/api.php?" + q, headers={"User-Agent": UA}), timeout=30).read())
        except Exception:
            break
        for qid in todo[i:i + 50]:
            cl = ((j.get("entities") or {}).get(qid) or {}).get("claims") or {}
            u = next((c["mainsnak"]["datavalue"]["value"] for c in cl.get("P856", []) if c.get("mainsnak", {}).get("datavalue")), "")
            cache[qid] = {"t": today.isoformat(), "u": u}
        time.sleep(0.5)


def events_in(html):
    out = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            j = json.loads(unescape(m.group(1).strip()))
        except Exception:
            continue
        stack = [j]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                t = x.get("@type")
                t = t if isinstance(t, list) else [t]
                if any(isinstance(y, str) and y.endswith("Event") for y in t) and x.get("startDate"):
                    out.append(x)
                for k in ("@graph", "itemListElement", "item", "subEvent", "event", "events"):
                    if k in x:
                        stack.append(x[k])
    return out


def one(v):
    return v[0] if isinstance(v, list) and v else v


def to_row(ev, page):
    d = str(ev.get("startDate") or "")[:10]
    if not re.match(r"\d{4}-\d\d-\d\d$", d) or d < date.today().isoformat():
        return None
    loc = one(ev.get("location")) or {}
    loc = loc if isinstance(loc, dict) else {"name": str(loc)}
    ad = loc.get("address") or {}
    ad = ad if isinstance(ad, dict) else {}
    cn = ad.get("addressCountry") or ""
    cn = cn.get("name", "") if isinstance(cn, dict) else cn
    off = one(ev.get("offers")) or {}
    u = (off.get("url") if isinstance(off, dict) else "") or ev.get("url") or page
    im = one(ev.get("image")) or ""
    im = im.get("url", "") if isinstance(im, dict) else im
    perf = [p.get("name", "") if isinstance(p, dict) else str(p) for p in (ev.get("performer") if isinstance(ev.get("performer"), list) else [ev.get("performer")]) if p]
    tm = str(ev.get("startDate") or "")[11:16]
    return {"tour": unescape(str(ev.get("name") or ""))[:120], "d": d, "tm": tm if re.match(r"\d\d:\d\d", tm) else "",
            "v": unescape(str(loc.get("name") or ""))[:120], "c": str(ad.get("addressLocality") or "")[:80],
            "r": str(ad.get("addressRegion") or "")[:40], "cn": {"US": "United States", "USA": "United States", "CA": "Canada", "GB": "United Kingdom", "UK": "United Kingdom", "AU": "Australia"}.get(cn, cn)[:60],
            "u": u if str(u).startswith("http") else page, "im": im if str(im).startswith("http") else "", "perf": perf}


def crawl(url):
    """Event rows from a site's home page and up to 3 tour-looking pages on the same site."""
    if not allowed(url):
        return []
    html = fetch(url)
    pages = [(url, html)]
    host = urllib.parse.urlsplit(url).netloc
    links = []
    for h in re.findall(r'href=["\']([^"\'#]+)', html):
        a = urllib.parse.urljoin(url, unescape(h))
        if urllib.parse.urlsplit(a).netloc == host and TOURISH.search(urllib.parse.urlsplit(a).path + "/") and a not in links and a != url:
            links.append(a)
    for a in links[:3]:
        if allowed(a):
            pages.append((a, fetch(a)))
            time.sleep(1)
    rows = []
    for page, h in pages:
        for ev in events_in(h):
            r = to_row(ev, page)
            if r:
                rows.append(r)
    return rows


def main():
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    byname = {norm(a["artist"]): k for k, a in arts.items() if len(norm(a["artist"])) >= 4}
    wd = json.loads((ROOT / "data/awards_wd.json").read_text(encoding="utf-8")) if (ROOT / "data/awards_wd.json").exists() else {}
    qid = {k: q for k, q in (wd.get("qid") or {}).items() if k in arts}
    cache = json.loads(SITES.read_text(encoding="utf-8")) if SITES.exists() else {}
    wikidata_sites(sorted(set(qid.values())), cache)
    SITES.write_text(json.dumps(cache, indent=0, sort_keys=True), encoding="utf-8")
    jobs = [(cache[q]["u"], k) for k, q in qid.items() if (cache.get(q) or {}).get("u")]
    if HAND.exists():
        for r in csv.DictReader(open(HAND, encoding="utf-8")):
            if (r.get("url") or "").startswith("http"):
                jobs.insert(0, (r["url"].strip(), (r.get("artist_key") or "").strip()))
    # artists on the charts first
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    rank = {}
    for x in (D.get("artists") or {}).get("All", []):
        rank.setdefault(x["k"], len(rank))
    jobs.sort(key=lambda j: (j[1] != "" and j[1] not in rank, rank.get(j[1], 9999)) if j[1] else (False, -1))
    out, seen, t0, n = [], set(), time.time(), 0
    for url, k in jobs:
        if time.time() - t0 > SECONDS:
            break
        n += 1
        for r in crawl(url):
            who = [k] if k else []
            if not k:
                who = [byname[norm(p)] for p in r["perf"] if norm(p) in byname]
                if not who:
                    continue
            for i, kk in enumerate(who[:1]):
                key = (kk, r["d"], norm(r["c"]))
                if key in seen:
                    continue
                seen.add(key)
                row = {k2: v for k2, v in r.items() if k2 != "perf"}
                row.update({"k": kk, "a": arts[kk]["artist"], "src": "artist site", "ks": [x for x in who[1:] if x != kk]})
                out.append(row)
        time.sleep(0.5)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"tour pages: {n} sites read, {len(out)} upcoming shows")


if __name__ == "__main__":
    main()
