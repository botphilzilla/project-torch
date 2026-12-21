"""Wikidata facts + Wikipedia pageviews for TORCH artists (Philip, Dec 21).

Facts (weekly): birthday, birthplace, date formed, where formed, years active, death, Wikipedia page,
MusicBrainz / Discogs ids, and official Instagram / X / TikTok / Facebook handles. Wikidata is CC0.
  -> data/wikidata.json  {"updated", "qid": {key: Q}, "f": {key: {...}}}

Which Wikidata item is which artist:
  1. data/wiki_qid.csv (key,qid) hand fixes; "-" blocks an artist.
  2. The award lookup's matches (data/awards_wd.json, matched by YouTube channel id or name + awards).
  3. MusicBrainz's link to Wikidata (data/mb.json, itself verified against the artist's YouTube/Deezer).
  4. Wikidata items whose YouTube channel id (P2397) is the artist's channel.
  5. Exact name, only when the name is unique on TORCH, the item is a musician/band, and it has a
     Christian/gospel/worship genre.

Buzz chart (daily): English Wikipedia pageviews (Wikimedia REST API, CC0) for every artist with a page.
  -> site/buzz.json  {"asof", "l": [{k, a, g, wp, v7, p7, ch, d: [last 30 days]}...], ranked by v7}
  Chart history (rank, last week, peak, weeks) kept in data/buzz_history.json.
"""
import csv
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/wikidata.json"
API = "https://query.wikidata.org/sparql"
UA = "TorchChartsBot/1.0 (https://torchcharts.com; artist facts and pageviews)"
TYPES = "wd:Q5 wd:Q215380 wd:Q5741069 wd:Q2088357 wd:Q9212979 wd:Q281643 wd:Q56816954 wd:Q105543609 wd:Q216337"
CHRISTIAN = "christian|gospel|worship|ccm|praise|hymn|contemporary christian"


def sparql(q, tries=5):
    body = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for a in range(tries):
        try:
            req = urllib.request.Request(API, data=body, headers={"User-Agent": UA, "Accept": "application/sparql-results+json",
                                                                 "Content-Type": "application/x-www-form-urlencoded"})
            out = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
            time.sleep(2)
            return out
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) or 20 * (a + 1)
            print("  wikidata", e.code, "- waiting", wait, "s")
            time.sleep(min(wait, 120))
        except Exception as e:
            print("  wikidata retry", a + 1, str(e)[:120])
            time.sleep(15 * (a + 1))
    return None


def v(b, k):
    return b[k]["value"] if k in b else ""


def q_of(u):
    return u.rsplit("/", 1)[-1]


def lit(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"@en'


def day(s):
    """Wikidata time '+1990-03-05T00:00:00Z' -> '1990-03-05' (year-only dates come as -01-01, kept as 'YYYY')."""
    m = re.match(r"\+?(\d{4})-(\d\d)-(\d\d)", s or "")
    if not m:
        return ""
    return m.group(1) if m.group(2) == "01" and m.group(3) == "01" else f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def load(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return d


def artists():
    with open(ROOT / "data/artists.csv", newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("key")]


def match(arts, cache):
    forced = {}
    fp = ROOT / "data/wiki_qid.csv"
    if fp.exists():
        with open(fp, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                forced[r["key"].strip()] = (r.get("qid") or "").strip()
    keys = {a["key"] for a in arts}
    qmap = {k: q for k, q in (cache.get("qid") or {}).items() if k in keys}
    qmap.update((load(ROOT / "data/awards_wd.json", {}).get("qid") or {}))
    for k, m in load(ROOT / "data/mb.json", {}).items():
        if isinstance(m, dict) and m.get("wd") and k not in qmap:
            qmap[k] = m["wd"]
    for k, q in forced.items():
        if q == "-":
            qmap.pop(k, None)
        elif q:
            qmap[k] = q
    qmap = {k: q for k, q in qmap.items() if k in keys}
    blocked = {k for k, q in forced.items() if q == "-"}
    # Researched artists come with their English Wikipedia page (data/wiki_titles.csv key,title): its item is them.
    tp = ROOT / "data/wiki_titles.csv"
    if tp.exists():
        with open(tp, newline="", encoding="utf-8") as f:
            tit = {r["key"]: r["title"] for r in csv.DictReader(f) if r.get("title") and r["key"] in keys and r["key"] not in qmap and r["key"] not in blocked}
        inv = {}
        for k, t in tit.items():
            inv.setdefault(t.replace("_", " "), k)
        tl = list(inv)
        for i in range(0, len(tl), 50):
            try:
                u = "https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({"action": "wbgetentities", "sites": "enwiki", "titles": "|".join(tl[i:i + 50]), "props": "sitelinks", "sitefilter": "enwiki", "format": "json", "redirects": "yes"})
                j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read())
            except Exception:
                continue
            for q, e in (j.get("entities") or {}).items():
                t = ((e.get("sitelinks") or {}).get("enwiki") or {}).get("title")
                if q.startswith("Q") and t in inv:
                    qmap[inv[t]] = q
            time.sleep(0.3)
        print(f"  {sum(1 for k in tit if k in qmap)} of {len(tit)} researched artists matched by their Wikipedia page")
    by_yt = {a["channel_id"]: a["key"] for a in arts if a.get("channel_id") and a["key"] not in qmap and a["key"] not in blocked}
    ids = list(by_yt)
    for i in range(0, len(ids), 250):
        vals = " ".join('"%s"' % x for x in ids[i:i + 250])
        for b in sparql(f"SELECT ?item ?yt WHERE {{ VALUES ?yt {{ {vals} }} ?item wdt:P2397 ?yt }}") or []:
            qmap.setdefault(by_yt[v(b, "yt")], q_of(v(b, "item")))
    names = {}
    for a in arts:
        names.setdefault(a["artist"].strip(), []).append(a["key"])
    todo = [n for n, ks in names.items() if len(ks) == 1 and n and ks[0] not in qmap and ks[0] not in blocked]
    cand = {}
    for i in range(0, len(todo), 120):
        vals = " ".join(lit(n) for n in todo[i:i + 120])
        rs = sparql(f"""SELECT ?item ?name WHERE {{ VALUES ?name {{ {vals} }} ?item rdfs:label ?name .
          ?item wdt:P31 ?t . VALUES ?t {{ {TYPES} }}
          ?item wdt:P136 ?g . ?g rdfs:label ?gl . FILTER(LANG(?gl) = "en" && REGEX(?gl, "{CHRISTIAN}", "i")) }}""")
        for b in rs or []:
            cand.setdefault(names[v(b, "name")][0], set()).add(q_of(v(b, "item")))
    for k, s in cand.items():
        if len(s) == 1:
            qmap[k] = next(iter(s))
    print(f"  {len(qmap)} artists matched to Wikidata ({len([k for k in cand if len(cand[k]) == 1])} by name + Christian genre)")
    return qmap


def facts(qmap):
    inv = {}
    for k, q in qmap.items():
        inv.setdefault(q, []).append(k)
    qs, out = list(inv), {}
    for i in range(0, len(qs), 150):
        vals = " ".join("wd:" + q for q in qs[i:i + 150])
        rs = sparql(f"""SELECT ?item ?human ?born ?died ?formed ?ended ?bpL ?flL ?ws ?we ?wp ?mb ?dc ?ig ?x ?tt ?fb WHERE {{
          VALUES ?item {{ {vals} }}
          BIND(EXISTS {{ ?item wdt:P31 wd:Q5 }} AS ?human)
          OPTIONAL {{ ?item wdt:P569 ?born }} OPTIONAL {{ ?item wdt:P570 ?died }}
          OPTIONAL {{ ?item wdt:P571 ?formed }} OPTIONAL {{ ?item wdt:P576 ?ended }}
          OPTIONAL {{ ?item wdt:P19 ?bp . ?bp rdfs:label ?bpL FILTER(LANG(?bpL) = "en") }}
          OPTIONAL {{ ?item wdt:P740 ?fl . ?fl rdfs:label ?flL FILTER(LANG(?flL) = "en") }}
          OPTIONAL {{ ?item wdt:P2031 ?ws }} OPTIONAL {{ ?item wdt:P2032 ?we }}
          OPTIONAL {{ ?wp schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }}
          OPTIONAL {{ ?item wdt:P434 ?mb }} OPTIONAL {{ ?item wdt:P1953 ?dc }}
          OPTIONAL {{ ?item wdt:P2003 ?ig }} OPTIONAL {{ ?item wdt:P2002 ?x }} OPTIONAL {{ ?item wdt:P7085 ?tt }} OPTIONAL {{ ?item wdt:P2013 ?fb }}
        }}""")
        for b in rs or []:
            q = q_of(v(b, "item"))
            f = out.setdefault(q, {"q": q})
            if v(b, "human") == "true":
                f["h"] = 1
            for key, col, fn in (("b", "born", day), ("x", "died", day), ("fd", "formed", day), ("en", "ended", day),
                                 ("bp", "bpL", str), ("fl", "flL", str), ("ws", "ws", day), ("we", "we", day),
                                 ("mb", "mb", str), ("dc", "dc", str), ("ig", "ig", str), ("tw", "x", str), ("tt", "tt", str), ("fb", "fb", str)):
                val = fn(v(b, col))
                if val and key not in f:
                    f[key] = val
            if v(b, "wp") and "wp" not in f:
                f["wp"] = urllib.parse.unquote(v(b, "wp").rsplit("/wiki/", 1)[-1])
    return {k: out[q] for q, ks in inv.items() if q in out for k in ks}


def pageviews(title, start, end):
    u = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
         + urllib.parse.quote(title.replace(" ", "_"), safe="") + f"/daily/{start}/{end}")
    for a in range(3):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read())
            return {it["timestamp"][:8]: it["views"] for it in j.get("items", [])}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            time.sleep(5 * (a + 1))
        except Exception:
            time.sleep(5 * (a + 1))
    return None


def monthly(title, start, end):
    u = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
         + urllib.parse.quote(title.replace(" ", "_"), safe="") + f"/monthly/{start}/{end}")
    for a in range(3):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=30).read())
            return sum(it["views"] for it in j.get("items", []))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 0
            time.sleep(5 * (a + 1))
        except Exception:
            time.sleep(5 * (a + 1))
    return None


def buzz(arts, wd):
    """Philip (Dec 21, TORCH Pro): besides this week, rank by last month (30 days), last 3 months (90 days),
    last year (365 days) and all time (Wikipedia keeps pageviews from July 2015). One daily call per page covers
    the year; the all-time total up to the end of last month is cached in data/buzz_alltime.json and only
    re-fetched once a month."""
    by = {a["key"]: a for a in arts}
    end = datetime.now(timezone.utc).date() - timedelta(days=1)
    start = end - timedelta(days=364)
    days = [(start + timedelta(days=i)).strftime("%Y%m%d") for i in range(365)]
    m_end = end.replace(day=1) - timedelta(days=1)  # last day of last full month
    ap = ROOT / "data/buzz_alltime.json"
    at = load(ap, {})
    rows = []
    seen = {}
    for k, f in wd.items():
        if k not in by or not f.get("wp") or by[k].get("hub"):
            continue
        if f["wp"] in seen:  # two TORCH keys on one page: count it once
            continue
        seen[f["wp"]] = k
        pv = pageviews(f["wp"], days[0], days[-1])
        time.sleep(0.05)
        if pv is None:
            continue
        y = [pv.get(x, 0) for x in days]
        if not sum(y):
            continue
        c = at.get(f["wp"]) or {}
        if c.get("m") != m_end.strftime("%Y%m"):
            tot = monthly(f["wp"], "20150701", m_end.strftime("%Y%m%d"))
            if tot is not None:
                c = {"m": m_end.strftime("%Y%m"), "v": tot}
                at[f["wp"]] = c
            time.sleep(0.05)
        since = sum(pv.get(x, 0) for x in days if x > m_end.strftime("%Y%m%d"))  # this month so far
        d = y[-30:]
        v7, p7 = sum(d[-7:]), sum(d[-14:-7])
        rows.append({"k": k, "a": by[k]["artist"], "g": by[k]["genre"], "c": by[k].get("country", ""), "wp": f["wp"], "v7": v7, "p7": p7,
                     "ch": round((v7 - p7) / p7 * 100) if p7 else None, "d": d,
                     "v30": sum(y[-30:]), "v90": sum(y[-90:]), "v365": sum(y), "va": (c.get("v") or 0) + since if c else None})
    ap.write_text(json.dumps(at, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    rows.sort(key=lambda x: -x["v7"])
    rows = [x for x in rows if x["v7"] > 0] + [x for x in rows if x["v7"] <= 0]
    hp = ROOT / "data/buzz_history.json"
    hist = load(hp, {})
    today = end.isoformat()
    hist[today] = [x["k"] for x in rows[:100] if x["v7"] > 0]
    for t in sorted(hist)[:-120]:
        hist.pop(t)
    prev = [t for t in sorted(hist) if t <= (end - timedelta(days=7)).isoformat()]
    last = hist[prev[-1]] if prev else []
    for i, x in enumerate(rows[:100]):
        x["lw"] = last.index(x["k"]) + 1 if x["k"] in last else None
        ranks = [hist[t].index(x["k"]) + 1 for t in hist if x["k"] in hist[t]]
        x["pk"], x["wk"] = min(ranks, default=None), len(ranks)
    hp.write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")
    (ROOT / "site/buzz.json").write_text(json.dumps({"asof": today, "from": start.isoformat(), "l": rows}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  buzz: {len(rows)} artists with Wikipedia pageviews this week")


def main():
    arts = artists()
    cache = load(OUT, {})
    fresh = cache.get("updated") and (date.today() - date.fromisoformat(cache["updated"])).days < 7 and "--facts" not in sys.argv
    tp = ROOT / "data/wiki_titles.csv"
    if fresh and tp.exists():  # newly researched artists with a Wikipedia page: match them now, not next week
        keys = {a["key"] for a in arts}
        with open(tp, newline="", encoding="utf-8") as f:
            if any(r["key"] in keys and r["key"] not in (cache.get("qid") or {}) for r in csv.DictReader(f)):
                fresh = False
    if not fresh:
        qmap = match(arts, cache)
        f = facts(qmap)
        if f or not cache.get("f"):
            cache = {"updated": date.today().isoformat(), "qid": qmap, "f": f}
            OUT.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
            print(f"  facts for {len(f)} artists ({sum(1 for x in f.values() if x.get('b'))} birthdays, {sum(1 for x in f.values() if x.get('wp'))} Wikipedia pages)")
    if "--no-buzz" not in sys.argv:
        buzz(arts, cache.get("f") or {})


if __name__ == "__main__":
    main()
