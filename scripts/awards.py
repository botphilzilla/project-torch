"""Awards & honors for artist profiles: builds site/awards.json.

Three sources, merged:
1. Wikidata (the database behind Wikipedia): every "award received" (win) and "nominated for" (nomination) on the artist's
   Wikidata item, kept only when the award belongs to a music award show in SHOWS below. Artists are matched by their
   YouTube channel ID first (Wikidata property P2397), then by exact name, but a name match only counts when the item
   also shows a Christian or gospel signal (a Dove/Stellar-type award, a gospel/Christian GRAMMY category, or a
   Christian/gospel genre), so a secular namesake never gets someone else's trophies.
   Lookups are cached in data/awards_wd.json and refreshed about once a week (AWARDS_REFRESH=1 forces it, 0 skips it).
2. data/awards.csv, hand-researched entries (Rapzilla Freshman classes, RIAA certifications, anything Wikidata misses).
   Columns: artist_key,award,category,year,result,work,source   (result = win, nom or cert)
3. TORCH's own chart history: best artist-chart rank (No. 1 / Top 10) on each world chart.

Fix a wrong Wikidata match in data/awards_qid.csv (key,qid): a Q-id forces that item, "-" blocks matching for the artist.
"""
import csv, json, os, re, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/awards_wd.json"
HAND = ROOT / "data/awards.csv"
QIDS = ROOT / "data/awards_qid.csv"
OUT = ROOT / "site/awards.json"
API = "https://query.wikidata.org/sparql"
UA = {"User-Agent": "TorchChartsBot/1.0 (https://torchcharts.com; music awards lookup)", "Accept": "application/sparql-results+json"}
REFRESH_DAYS = 6

# Award shows we track, checked in order (the first match names the show). Matched against the award's label and its
# parent's label on Wikidata, e.g. "Grammy Award for Best Gospel Album" / "Grammy Awards".
SHOWS = [
    ("Latin GRAMMY", r"latin grammy"),
    ("GRAMMY", r"\bgrammy"),
    ("Dove Award", r"\bdove award|gma dove"),
    ("Stellar Award", r"\bstellar (?:gospel music )?award"),
    ("K-LOVE Fan Award", r"k-?love fan award"),
    ("GMA Canada Covenant Award", r"covenant award"),
    ("Gospel Music Hall of Fame", r"gospel music hall of fame"),
    ("Billboard Music Award", r"billboard (?:music|latin music|women in music|music video|gospel)? ?awards?"),
    ("MTV Award", r"\bmtv\b"),
    ("BET Award", r"\bbet (?:award|hip hop award|her award|soul train)|\bbet awards?\b"),
    ("Soul Train Award", r"soul train"),
    ("American Music Award", r"american music award"),
    ("iHeartRadio Music Award", r"iheartradio"),
    ("NAACP Image Award", r"naacp image award"),
    ("Premio Lo Nuestro", r"lo nuestro"),
    ("Premios Arpa", r"premios? arpa"),
    ("Troféu Promessas", r"trof[eé]u promessas"),
    ("Juno Award", r"\bjuno award"),
    ("BRIT Award", r"\bbrit award"),
    ("MOBO Award", r"\bmobo"),
    ("ARIA Award", r"\baria (?:music )?award"),
    ("The Headies", r"\bheadies|hip hop world award"),
    ("AFRIMA", r"afrima|all africa music award"),
    ("SAMA", r"south african music award"),
    ("CMA Award", r"country music association award|\bcma award"),
    ("ACM Award", r"academy of country music award|\bacm award"),
    ("Hollywood Music in Media Award", r"hollywood music in media"),
    ("Golden Globe", r"golden globe award for best original song"),
    ("Academy Award", r"academy award for best original song"),
    ("Emmy", r"\bemmy award"),
    ("Kingdom Choice Award", r"kingdom choice"),
    ("Rhythm of Gospel Award", r"rhythm of gospel"),
    ("Echo / Preis für Popkultur", r"\becho (?:award|pop)"),
]
SHOWS = [(n, re.compile(p, re.I)) for n, p in SHOWS]
CHRISTIAN_SHOWS = {"Dove Award", "Stellar Award", "K-LOVE Fan Award", "GMA Canada Covenant Award", "Gospel Music Hall of Fame",
                   "Premios Arpa", "Troféu Promessas", "Kingdom Choice Award", "Rhythm of Gospel Award"}
CHRISTIAN = re.compile(r"christian|gospel|worship|ccm|praise|inspirational|religious", re.I)
MUSIC_TYPES = "wd:Q5 wd:Q215380 wd:Q5741069 wd:Q2088357 wd:Q9212979 wd:Q281643 wd:Q56816954 wd:Q105543609"


FAILED = []


def sparql(q, tries=6):
    """Run a query; Wikidata rate-limits bursts (HTTP 429), so wait it out and pace every call."""
    body = urllib.parse.urlencode({"query": q, "format": "json"}).encode()
    for a in range(tries):
        try:
            req = urllib.request.Request(API, data=body, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
            out = json.loads(urllib.request.urlopen(req, timeout=120).read())["results"]["bindings"]
            time.sleep(2.5)
            return out
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) or 20 * (a + 1)
            print("  wikidata", e.code, "- waiting", wait, "s")
            time.sleep(min(wait, 120))
        except Exception as e:
            print("  wikidata retry", a + 1, str(e)[:120])
            time.sleep(15 * (a + 1))
    FAILED.append(q[:80])
    return None


def v(b, k):
    return b[k]["value"] if k in b else ""


def qid(u):
    return u.rsplit("/", 1)[-1]


def lit(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"@en'


def show_of(*labels):
    t = " | ".join(x for x in labels if x)
    for n, rx in SHOWS:
        if rx.search(t):
            return n
    return ""


def year_of(*xs):
    for x in xs:
        m = re.search(r"\b(19[5-9]\d|20[0-4]\d)\b", x or "")
        if m:
            return int(m.group(1))
    return None


def tidy_cat(label, show):
    """'Grammy Award for Best Gospel Album' -> 'Best Gospel Album'."""
    m = re.search(r"\bfor (.+)$", label)
    c = m.group(1) if m else label
    if c.lower().strip() in (show.lower(), show.lower() + "s"):
        return ""
    return c[0].upper() + c[1:] if c else c


def lookup(artists, forced):
    """Return {key: qid} for artists found on Wikidata."""
    found = {k: q for k, q in forced.items() if q != "-"}
    blocked = {k for k, q in forced.items() if q == "-"}
    by_yt = {a["channel_id"]: a["key"] for a in artists if a["channel_id"] and a["key"] not in found and a["key"] not in blocked}
    ids = list(by_yt)
    for i in range(0, len(ids), 250):
        vals = " ".join('"%s"' % x for x in ids[i:i + 250])
        rs = sparql(f"SELECT ?item ?yt WHERE {{ VALUES ?yt {{ {vals} }} ?item wdt:P2397 ?yt }}")
        for b in rs or []:
            found.setdefault(by_yt[v(b, "yt")], qid(v(b, "item")))
        time.sleep(1)
    print(f"  matched {len(found)} by YouTube channel / overrides")
    # Name matches, held back until the award check below confirms a Christian signal.
    by_name = defaultdict(list)
    for a in artists:
        if a["key"] not in found and a["key"] not in blocked and a["artist"].strip():
            by_name[a["artist"].strip()].append(a["key"])
    names = [n for n, ks in by_name.items() if len(ks) == 1]
    cand = {}
    for i in range(0, len(names), 150):
        vals = " ".join(lit(n) for n in names[i:i + 150])
        rs = sparql(f"""SELECT ?item ?name WHERE {{ VALUES ?name {{ {vals} }} ?item rdfs:label ?name .
          ?item wdt:P31 ?t . VALUES ?t {{ {MUSIC_TYPES} }}
          FILTER EXISTS {{ ?item wdt:P166|wdt:P1411 ?aw }} }}""")
        for b in rs or []:
            k = by_name.get(v(b, "name"), [None])[0]
            if k:
                cand.setdefault(k, set()).add(qid(v(b, "item")))
        time.sleep(1)
    cand = {k: next(iter(s)) for k, s in cand.items() if len(s) == 1}  # skip names shared by two items
    print(f"  {len(cand)} name candidates to check")
    return found, cand


def fetch_awards(qmap):
    """{qid: [entries]} plus genres and enwiki links."""
    out, genres, wiki = defaultdict(list), defaultdict(set), {}
    qs = list(qmap)
    for i in range(0, len(qs), 25):
        vals = " ".join("wd:" + q for q in qs[i:i + 25])
        rs = sparql(f"""SELECT ?item ?r ?award ?awardLabel ?parentLabel ?time ?cerLabel ?workLabel ?ref WHERE {{
          VALUES ?item {{ {vals} }}
          {{ ?item p:P166 ?st . ?st ps:P166 ?award . BIND("win" AS ?r) }} UNION {{ ?item p:P1411 ?st . ?st ps:P1411 ?award . BIND("nom" AS ?r) }}
          OPTIONAL {{ ?st pq:P585 ?time }} OPTIONAL {{ ?st pq:P805 ?cer }} OPTIONAL {{ ?st pq:P1686 ?work }}
          OPTIONAL {{ ?award wdt:P361 ?parent }}
          OPTIONAL {{ ?st prov:wasDerivedFrom/pr:P854 ?ref }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,es,pt,de,fr". }} }}""")
        for b in rs or []:
            out[qid(v(b, "item"))].append(b)
        rs = sparql(f"""SELECT ?item ?gLabel ?art WHERE {{ VALUES ?item {{ {vals} }}
          OPTIONAL {{ ?item wdt:P136 ?g }} OPTIONAL {{ ?art schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en". }} }}""")
        for b in rs or []:
            q = qid(v(b, "item"))
            if v(b, "gLabel"):
                genres[q].add(v(b, "gLabel"))
            if v(b, "art"):
                wiki[q] = v(b, "art")
        time.sleep(1.5)
    res = {}
    for q, rows in out.items():
        seen = {}
        for b in rows:
            al, pl = v(b, "awardLabel"), v(b, "parentLabel")
            show = show_of(al, pl)
            if not show or re.fullmatch(r"Q\d+", al):
                continue
            y = year_of(v(b, "time"), v(b, "cerLabel"), al)
            work = v(b, "workLabel")
            if re.fullmatch(r"Q\d+", work):
                work = ""
            e = {"s": show, "c": tidy_cat(al, show), "y": y, "r": v(b, "r"), "w": work,
                 "u": v(b, "ref") or wiki.get(q) or "https://www.wikidata.org/wiki/" + q}
            k = (show, e["c"], y, work)
            if k in seen and (seen[k]["r"] == "win" or e["r"] == "nom"):
                continue
            seen[k] = e
        res[q] = list(seen.values())
    return res, genres, wiki


def christian(entries, genres):
    if any(g for g in genres if CHRISTIAN.search(g)):
        return True
    return any(e["s"] in CHRISTIAN_SHOWS or (e["s"] == "GRAMMY" and CHRISTIAN.search(e["c"])) for e in entries)


def refresh(artists):
    forced = {}
    if QIDS.exists():
        for r in csv.DictReader(open(QIDS, encoding="utf-8")):
            if r.get("key"):
                forced[r["key"].strip()] = (r.get("qid") or "").strip()
    found, cand = lookup(artists, forced)
    allq = {**{q: k for k, q in found.items()}, **{q: k for k, q in cand.items()}}
    aw, genres, wiki = fetch_awards(allq)
    items, qmap = {}, {}
    for k, q in found.items():
        qmap[k] = q
        if aw.get(q):
            items[k] = aw[q]
    kept = 0
    for k, q in cand.items():
        if christian(aw.get(q, []), genres.get(q, ())):
            qmap[k] = q
            kept += 1
            if aw.get(q):
                items[k] = aw[q]
    print(f"  kept {kept} of {len(cand)} name matches; {len(items)} artists with awards; {len(FAILED)} queries failed")
    return {"updated": date.today().isoformat(), "qid": qmap, "wiki": {k: wiki[q] for k, q in qmap.items() if q in wiki}, "items": items}


def torch_honors():
    """Best rank per world artist chart from data/history.json -> No. 1 / Top 10 honors."""
    p = ROOT / "data/history.json"
    if not p.exists():
        return {}
    h = json.load(open(p, encoding="utf-8"))
    best = {}
    for chart, days in h.items():
        if not chart.startswith("artists:") or "@" in chart or not isinstance(days, dict):
            continue
        genre = chart.split(":", 1)[1]
        for d, keys in sorted(days.items()):
            for i, k in enumerate(keys[:10]):
                cur = best.get((k, genre))
                if cur is None or i + 1 < cur[0]:
                    best[(k, genre)] = (i + 1, d)
    out = defaultdict(list)
    for (k, genre), (rk, d) in best.items():
        name = "All genres" if genre == "All" else genre
        out[k].append({"s": "TORCH", "c": ("No. 1 artist" if rk == 1 else f"Top 10 artist (peak #{rk})") + " · " + name,
                       "y": int(d[:4]), "d": d, "r": "win" if rk == 1 else "top", "w": "", "u": "#artists"})
    return out


HIST = ROOT / "data/award_history.json"
HIST_HAND = ROOT / "data/award_history.csv"
HIST_OUT = ROOT / "site/awhist.json"


def read_source(path):
    """data/award_sources/*.txt: hand-copied award lists. Header '#show=...' and '#source=...' ({year} is filled in),
    then '@year|category' and one line per entry: 'W Artist; Work' (winner) or 'N Artist; Work' (nominee).
    'W Artist [torchkey]; Work' links the entry to that TORCH artist when the name alone doesn't match."""
    show, src, y, cat, out, mode = "", "", None, "", [], ""
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line.startswith("#show="):
            show = line[6:].strip()
        elif line.startswith("#mode="):
            mode = line[6:].strip()
        elif line.startswith("#source="):
            src = line[8:].strip()
        elif line.startswith("@") and "|" in line:
            a, cat = line[1:].split("|", 1)
            y = int(a) if a.strip().isdigit() else None
        elif line[:2] in ("W ", "N ") and y and show:
            name, _, work = line[2:].partition(";")
            work = work.strip().strip('"“” ')
            m = re.match(r"(.*?)\s*\[([a-z0-9]+)\]$", name.strip())  # 'Name [torchkey]' pins the TORCH artist
            name, key = (m.group(1), m.group(2)) if m else (name.strip(), "")
            sh, c = show, cat.strip()
            if sh == "Rapzilla Awards" and c.lower().startswith("readers' choice:"):  # Philip (Dec 22): Reader's Choice is its own group
                sh, c = "Rapzilla Readers' Choice", c.split(":", 1)[1].strip()
            out.append({"s": sh, "y": y, "c": c, "n": name, "r": "win" if line[0] == "W" else "nom",
                        "w": work, "u": src.replace("{year}", str(y)), "k": key, "t": "", "o": mode == "winners"})
    return out


def history(artists, cache, nz):
    """site/awhist.json: every winner and nominee of every Christian/gospel category, year by year, for the award pages.
    Rows: [year, category, name, result, work, artist key or "", source index]. A show-year in data/award_history.csv
    (hand-checked from official sources) replaces the Wikipedia rows for that show-year."""
    shows = json.load(open(HIST, encoding="utf-8")).get("shows", {}) if HIST.exists() else {}
    hand = []
    if HIST_HAND.exists():
        for r in csv.DictReader(open(HIST_HAND, encoding="utf-8")):
            if (r.get("year") or "").strip().isdigit() and (r.get("show") or "").strip() and (r.get("name") or "").strip():
                hand.append({"s": r["show"].strip(), "y": int(r["year"]), "c": (r.get("category") or "").strip(), "n": r["name"].strip(),
                             "r": (r.get("result") or "nom").strip().lower(), "w": (r.get("work") or "").strip(), "u": (r.get("source") or "").strip(),
                             "k": (r.get("artist_key") or "").strip(), "t": ""})
    for f in sorted((ROOT / "data/award_sources").glob("*.txt")) if (ROOT / "data/award_sources").exists() else []:
        hand.extend(read_source(f))
    over = [e for e in hand if e.get("o")]  # winners-only lists: mark winners in the existing rows, replace nothing
    hand = [e for e in hand if not e.get("o")]
    official = {(e["s"], e["y"]) for e in hand}
    rows = [dict(e, s=s) for s, es in shows.items() for e in es if (s, e["y"]) not in official] + hand
    ck = lambda c: re.sub(r"ofthe(year)?|tied|year", "", nz(c.replace("&", "and")))
    for o in over:
        same = [e for e in rows if e["s"] == o["s"] and e["y"] == o["y"] and ck(e["c"]) == ck(o["c"])]
        m = [e for e in same if nz(e["n"]) == nz(o["n"]) or (o["w"] and nz(e["w"]) == nz(o["w"]))]
        if m:
            for e in m:
                e["r"] = "win"
        else:
            rows.append(dict(o, c=same[0]["c"] if same else o["c"]))
    keys = {a["key"] for a in artists}
    by_name = defaultdict(list)
    for a in artists:
        if nz(a["artist"]):
            by_name[nz(a["artist"])].append(a["key"])
    if (ROOT / "data/aliases.csv").exists():  # former names (Rawsrvnt -> Eddy Puyol)
        for r in csv.DictReader(open(ROOT / "data/aliases.csv", encoding="utf-8")):
            if r.get("key") in keys and nz(r.get("former")):
                by_name[nz(r["former"])].append(r["key"])
    by_title = {urllib.parse.unquote(u.rsplit("/", 1)[-1]).replace("_", " "): k for k, u in (cache.get("wiki") or {}).items()}
    urls, uix, out, art = [], {}, defaultdict(list), defaultdict(list)
    for e in rows:
        k = e.get("k") if e.get("k") in keys else by_title.get(e.get("t") or "")
        if not k:
            ks = by_name.get(nz(e["n"])) or (by_name.get(nz(e["t"])) if e.get("t") else None)
            k = ks[0] if ks and len(set(ks)) == 1 else ""
        e["k"] = k
    # Open (non-gospel) categories from whole-ceremony pages: keep one only when a TORCH artist is in it, with
    # everyone it was up against and who won (Philip, Dec 21).
    # Only artists with a real TORCH profile (a channel) open a category, so a stray name match
    # ('Symphony No. 5', a namesake) doesn't pull a whole secular category in.
    live = {a["key"] for a in artists if (a.get("channel_id") or "").strip()}
    hit = {(e["s"], e["y"], e["c"]) for e in rows if e["k"] in live}
    rows = [e for e in rows if not e.get("x") or (e["s"], e["y"], e["c"]) in hit]
    winners = defaultdict(list)
    for e in rows:
        if e["r"] == "win":
            winners[(e["s"], e["y"], nz(e["c"]))].append(e["n"] + (f" ({e['w']})" if e["w"] else ""))
    for e in rows:
        k = e["k"]
        if e["u"] not in uix:
            uix[e["u"]] = len(urls)
            urls.append(e["u"])
        out[e["s"]].append([e["y"], e["c"], e["n"], e["r"], e["w"][:140], k, uix[e["u"]]] + ([1] if e.get("x") else []))
        if k and e["r"] in ("win", "nom"):
            a = {"s": e["s"], "c": e["c"], "y": e["y"], "r": e["r"], "w": e["w"][:120], "u": e["u"]}
            if e["r"] == "nom" and winners.get((e["s"], e["y"], nz(e["c"]))):
                a["wn"] = "; ".join(winners[(e["s"], e["y"], nz(e["c"]))])[:160]
            art[k].append(a)
    for s in out:
        out[s].sort(key=lambda r: (-r[0], r[1], r[3] != "win", r[2]))
    HIST_OUT.write_text(json.dumps({"updated": date.today().isoformat(), "s": out, "u": urls}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Awards history: {sum(len(v) for v in out.values())} rows, {len(out)} shows, {sum(1 for v in out.values() for r in v if r[5])} matched to TORCH -> site/awhist.json")
    return {"_artist": art, "_winners": winners}


def main():
    artists = list(csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")))
    keys = {a["key"] for a in artists}
    cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}
    flag = os.environ.get("AWARDS_REFRESH", "")
    age = (date.today() - datetime.strptime(cache["updated"], "%Y-%m-%d").date()).days if cache.get("updated") else 999
    if flag == "1" or (flag != "0" and age >= REFRESH_DAYS):
        print(f"Awards: refreshing from Wikidata (cache {age} days old)")
        try:
            new = refresh(artists)
            if new["items"] or not cache.get("items"):
                cache = new
                json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True)
        except Exception as e:
            print("Awards: Wikidata refresh failed, keeping cache:", e)
    res = defaultdict(list)
    for k, es in cache.get("items", {}).items():
        if k in keys:
            res[k].extend(es)
    # Wikipedia award tables (scripts/awards_wiki.py): fuller Dove / GRAMMY gospel / Stellar lists, nominees included.
    import unicodedata
    nz = lambda t: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower())
    wp = ROOT / "data/awards_wiki.json"
    if wp.exists():
        for k, es in json.load(open(wp, encoding="utf-8")).get("items", {}).items():
            if k not in keys:
                continue
            have = {(x["s"], x["y"], nz(x["c"])) for x in res[k]}
            for e in es:
                kk = (e["s"], e["y"], nz(e["c"]))
                if kk in have:
                    if e["r"] == "win":  # Wikipedia says it won: trust that over a Wikidata nomination
                        for x in res[k]:
                            if (x["s"], x["y"], nz(x["c"])) == kk:
                                x["r"] = "win"
                    continue
                have.add(kk)
                res[k].append(e)
    hist = history(artists, cache, nz)
    winners = hist.pop("_winners")
    for k, es in hist.pop("_artist").items():
        # Full award lists (scripts/award_history.py) also catch TORCH artists on pages the other sources skip
        # (Billboard, BET, Soul Train, Juno, Latin GRAMMY, Covenant, SAMA...).
        have = {(x["s"], x["y"], nz(x["c"])) for x in res[k]}
        for e in es:
            kk = (e["s"], e["y"], nz(e["c"]))
            if kk not in have:
                have.add(kk)
                res[k].append(e)
    n_hand = 0
    if HAND.exists():
        # A show-year entered by hand from the official list (e.g. Dove Awards 2026) replaces everything else for that year.
        OFFICIAL = ("gospelmusic.org", "doveawards.com", "57th-annual-gma-dove-awards")
        official = {(r["award"].strip(), int(r["year"])) for r in csv.DictReader(open(HAND, encoding="utf-8"))
                    if (r.get("year") or "").isdigit() and any(o in (r.get("source") or "") for o in OFFICIAL)}
        for k in res:
            res[k] = [x for x in res[k] if (x["s"], x["y"]) not in official]
        for r in csv.DictReader(open(HAND, encoding="utf-8")):
            k = (r.get("artist_key") or "").strip()
            if k not in keys or not r.get("award"):
                continue
            y = int(r["year"]) if (r.get("year") or "").strip().isdigit() else None
            e = {"s": r["award"].strip(), "c": (r.get("category") or "").strip(), "y": y,
                 "r": (r.get("result") or "win").strip().lower(), "w": (r.get("work") or "").strip(), "u": (r.get("source") or "").strip()}
            # A hand entry replaces the same award from Wikidata (it is the checked one).
            res[k] = [x for x in res[k] if not (x["s"] == e["s"] and nz(x["c"]) == nz(e["c"]) and x["y"] == e["y"] and (nz(x["w"]) == nz(e["w"]) or not x["w"] or not e["w"]))]
            res[k].append(e)
            n_hand += 1
    for k, es in torch_honors().items():
        if k in keys:
            res[k].extend(es)
    out = {}
    for k, es in res.items():
        for e in es:  # a nomination says who won the category, so nobody has to look it up (Philip, Dec 21)
            if e.get("r") == "nom" and not e.get("wn") and winners.get((e["s"], e["y"], nz(e["c"]))):
                e["wn"] = "; ".join(winners[(e["s"], e["y"], nz(e["c"]))])[:160]
        es.sort(key=lambda e: (-(e["y"] or 0), e["s"] == "TORCH", e["r"] != "win", e["s"], e["c"]))
        out[k] = es
    shows = sorted({e["s"] for es in out.values() for e in es})
    OUT.write_text(json.dumps({"updated": cache.get("updated", ""), "shows": shows, "a": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    wins = sum(1 for es in out.values() for e in es if e["r"] == "win" and e["s"] != "TORCH")
    print(f"Awards: {len(out)} artists, {wins} wins from award shows, {n_hand} hand entries -> site/awards.json")


if __name__ == "__main__":
    main()
