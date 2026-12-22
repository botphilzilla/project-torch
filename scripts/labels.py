"""Record labels: find each artist's label from Apple Music album credits and build site/labels.json.

Runs in the GitHub Action after build.py. Deezer's public API (no key) is tried first and names each release's label. The Apple (iTunes)
Search API fills gaps but allows only about 20 calls a minute, so each run looks up a limited batch: artists on this
week's charts first, then everyone else with a YouTube channel, then refreshes the oldest.
Results are kept in data/labels.json. data/labels.csv (key,label) overrides a lookup by hand;
label "Independent" marks a self-released artist.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/labels.json"
BUDGET = int(os.environ.get("LABELS_BUDGET", "150"))  # lookups per run
MAX_SECONDS = 9 * 60  # stop looking up after this long
REFRESH_DAYS = 45
DZ_BUDGET = int(os.environ.get("LABELS_DZ_BUDGET", "3000"))
DZ_SECONDS = 14 * 60
STORE = {"Brazil": "br", "Mexico": "mx", "Colombia": "co", "Argentina": "ar", "Chile": "cl", "Peru": "pe", "Spain": "es",
         "Germany": "de", "France": "fr", "Nigeria": "ng", "South Africa": "za", "Ghana": "gh", "Kenya": "ke", "Poland": "pl",
         "Netherlands": "nl", "Italy": "it", "South Korea": "kr", "Japan": "jp", "Philippines": "ph", "Indonesia": "id",
         "Australia": "au", "United Kingdom": "gb", "Canada": "ca", "Puerto Rico": "us", "Guatemala": "gt", "Venezuela": "ve"}
# Distributors and self-release services are not labels: an artist using one is independent.
INDIE = re.compile(r"^(?:independent|self[- ]?released|distrokid|cd ?baby|tunecore|amuse|ditto|routenote|onerpm|symphonic|"
                   r"believe|united masters|unitedmasters|stem|awal|repost network|soundon|level|landr|spinnup|record union|"
                   r"fresh tunes|freshtunes|zimbalam|emubands|horus music|label worx|imusician|songcast|vydia|create music group|"
                   r"the orchard|empire)\b", re.I)
# Spellings of the same label, so they land on one page.
ALIAS = {
    "capitol cmg records": "Capitol CMG", "capitol cmg label group": "Capitol CMG", "capitol christian music group": "Capitol CMG",
    "capitol cmg": "Capitol CMG", "capitol cmg genesis": "Capitol CMG", "sparrow records": "Sparrow Records", "sparrow": "Sparrow Records",
    "forefront records": "ForeFront Records", "essential records": "Essential Records", "essential worship": "Essential Worship",
    "provident label group": "Provident Entertainment", "provident entertainment": "Provident Entertainment",
    "reunion records": "Reunion Records", "word entertainment": "Word Entertainment", "curb word entertainment": "Curb | Word",
    "curb word": "Curb | Word", "fair trade services": "Fair Trade Services", "integrity music": "Integrity Music",
    "integrity media": "Integrity Music", "centricity music": "Centricity Music", "bec recordings": "BEC Recordings",
    "tooth nail records": "Tooth & Nail Records", "solid state records": "Solid State Records", "gotee records": "Gotee Records",
    "reach records": "Reach Records", "maverick city music": "Maverick City Music", "tribl": "TRIBL", "tribl records": "TRIBL",
    "bethel music": "Bethel Music", "elevation worship records": "Elevation Worship Records", "elevation worship": "Elevation Worship Records",
    "hillsong music australia": "Hillsong Music", "hillsong music": "Hillsong Music", "hillsong music publishing": "Hillsong Music",
    "motown gospel": "Motown Gospel", "rca inspiration": "RCA Inspiration", "tyscot records": "Tyscot Records",
    "kingdom records": "Kingdom Records", "jesus culture music": "Jesus Culture Music", "passion": "sixstepsrecords",
    "sixstepsrecords": "sixstepsrecords", "sixsteps records": "sixstepsrecords", "dream records": "Dream Records",
    "red street records": "Red Street Records", "gaither music group": "Gaither Music Group", "daywind records": "Daywind Records",
    "spring hill music group": "Spring Hill Music Group", "stow town records": "StowTown Records", "stowtown records": "StowTown Records",
    "humble beast": "Humble Beast", "rmg": "RMG", "ccm": "", "music": "", "records": "",
    "mk music": "MK Music", "sony music entertainment brasil": "Sony Music Brasil", "sony music brasil": "Sony Music Brasil",
    "universal music ltda": "Universal Music Brasil", "todah music": "Todah Music", "graça music": "Graça Music", "onimusic": "ONimusic",
    "som livre": "Som Livre", "central gospel music": "Central Gospel Music", "musile records": "Musile Records",
    "gerth medien": "Gerth Medien", "bozon records": "Bozon Records", "air1": "", "k love": "",
}
# Imprints that belong to a bigger group, shown on the label page.
PARENT = {
    "Sparrow Records": "Capitol CMG", "ForeFront Records": "Capitol CMG", "Motown Gospel": "Capitol CMG", "sixstepsrecords": "Capitol CMG",
    "Hillsong Music": "Capitol CMG", "Essential Records": "Provident Entertainment", "Essential Worship": "Provident Entertainment",
    "Reunion Records": "Provident Entertainment", "RCA Inspiration": "Provident Entertainment", "Beach Street Records": "Provident Entertainment",
    "Elevation Worship Records": "Provident Entertainment", "Solid State Records": "Tooth & Nail Records", "Fair Trade Services": "Fair Trade Services",
    "Capitol CMG": "Universal Music Group", "Provident Entertainment": "Sony Music", "Sony Music Brasil": "Sony Music", "Universal Music Brasil": "Universal Music Group",
}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def slug(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def label_of(copyright, artist):
    """'℗ 2023 Essential Worship, a division of Provident Label Group LLC' -> 'Essential Worship'."""
    c = (copyright or "").replace("\u2117", "(P)").replace("\u00a9", "(C)")
    parts = re.split(r"\(P\)|\(C\)|\bP\s(?=\d{4})|\bC\s(?=\d{4})", c)
    text = next((p for p in parts[1:] if p.strip()), parts[0] if len(parts) == 1 else "")
    t = text.split(";")[0]
    t = re.sub(r"^\s*(?:this compilation\s*)?\s*\d{4}(?:\s*[-,/]\s*\d{4})*\s*", "", t, flags=re.I)
    t = re.split(r",?\s+(?:under (?:exclusive )?licen[cs]e|exclusively licen[cs]ed|a division of|a label of|an? [a-z ]*company|distributed by|marketed by|"
                 r"in association with|in partnership with|manufactured|all rights reserved|by arrangement)|,\s*(?:inc|llc|ltd)\b| / ", t, flags=re.I)[0]
    t = re.sub(r"\b(?:inc|llc|ltd|l\.l\.c|gmbh|s\.a|ltda|limited|co|corp|pty|plc|bv|ab|sarl|srl)\.?\s*$", "", t.strip(" .,"), flags=re.I).strip(" .,&-")
    t = re.sub(r"\s+", " ", t)
    if not t or len(t) > 60:
        return ""
    n = norm(t)
    if not n:
        return ""
    key = re.sub(r"[^a-z0-9 ]+", " ", unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower())
    key = re.sub(r"\s+", " ", key).strip()
    if key in ALIAS:
        return ALIAS[key] or ""
    if INDIE.match(t) or n in (norm(artist), norm(artist) + "music", norm(artist) + "llc"):
        return "Independent"
    return t


def dz_get(path):
    """Deezer's public API: no key, about 50 calls per 5 seconds."""
    for wait in (0, 6, 15):
        if wait:
            time.sleep(wait)
        try:
            req = urllib.request.Request("https://api.deezer.com" + path, headers={"User-Agent": "Torch charts"})
            j = json.loads(urllib.request.urlopen(req, timeout=20).read())
        except Exception:
            continue
        if isinstance(j, dict) and j.get("error"):
            if (j["error"].get("code") == 4):  # quota
                continue
            return {}
        time.sleep(0.12)
        return j
    return None


def dz_lookup(artist):
    """Newest releases' label credits from Deezer. None means Deezer could not be reached."""
    na = norm(artist)
    r = dz_get("/search/artist?" + urllib.parse.urlencode({"q": artist, "limit": 8}))
    if r is None:
        return None
    hits = [a for a in (r.get("data") or []) if norm(a.get("name")) == na]
    if not hits:
        return {"al": []}
    a = max(hits, key=lambda x: x.get("nb_fan") or 0)
    alb = dz_get(f"/artist/{a['id']}/albums?limit=50")
    if alb is None:
        return None
    rel = sorted((x for x in (alb.get("data") or []) if x.get("release_date")), key=lambda x: x["release_date"], reverse=True)
    al = []
    for x in rel[:4]:
        d = dz_get(f"/album/{x['id']}")
        if not d:
            continue
        if norm((d.get("artist") or {}).get("name")) != na:
            continue
        raw = re.sub(r"\s*\((?:[A-Z]{2,5}|[^)]*distribut[^)]*)\)\s*$", "", d.get("label") or "").strip()
        lab = label_of("\u2117 2000 " + raw, artist) if raw else ""
        if lab:
            al.append([d.get("release_date", "")[:10], lab, (d.get("title") or "")[:80]])
    al.sort(reverse=True)
    return {"al": al, "dz": a["id"]}


def search(artist, store):
    q = urllib.parse.urlencode({"term": artist, "entity": "album", "attribute": "artistTerm", "limit": 50, "country": store})
    req = urllib.request.Request("https://itunes.apple.com/search?" + q, headers={"User-Agent": "Torch charts"})
    for wait in (0, 20, 60):
        if wait:
            time.sleep(wait)
        try:
            return json.loads(urllib.request.urlopen(req, timeout=20).read()).get("results", [])
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                continue
            return []
        except Exception:
            continue
    return None  # rate limited: stop for this run


def lookup(artist, country):
    stores = ["us"] + ([STORE[country]] if STORE.get(country, "us") != "us" else [])
    na = norm(artist)
    for i, store in enumerate(stores):
        if i:
            time.sleep(3.1)
        res = search(artist, store)
        if res is None:
            return None
        albums = []
        for r in res:
            if r.get("wrapperType") != "collection" or norm(r.get("artistName")) != na:
                continue
            lab = label_of(r.get("copyright"), artist)
            if lab:
                albums.append([(r.get("releaseDate") or "")[:10], lab, r.get("collectionName", "")[:80]])
        if albums:
            albums.sort(reverse=True)
            return {"al": albums[:40], "id": next((r.get("artistId") for r in res if norm(r.get("artistName")) == na), None)}
    return {"al": []}


def main():
    artists = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    over = {}
    op = ROOT / "data/labels.csv"
    if op.exists():
        over = {r["key"]: r["label"].strip() for r in csv.DictReader(open(op, encoding="utf-8")) if r.get("key")}
    data = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    idx = {x["k"]: x for x in data["index"]}

    # Who is on the charts this week (any chart), with their best spots.
    charted = defaultdict(list)
    for chart in ("songs", "artists"):
        for g, lst in data[chart].items():
            for i, e in enumerate(lst):
                charted[e["k"]].append((chart, g, i + 1, e))
    today = date.today()

    def stale(k):
        c = cache.get(k)
        if not c:
            return True
        return (today - date.fromisoformat(c["t"])).days > REFRESH_DAYS

    real = [k for k, a in artists.items() if not a.get("hub") and k in idx and not idx[k].get("nc")]
    order = [k for k in real if k in charted and not cache.get(k)] + [k for k in real if k not in charted and not cache.get(k)]
    # Old misses that Deezer has not tried yet.
    order += [k for k in real if cache.get(k) and not cache[k].get("al") and not cache[k].get("dzt") and not stale(k)]
    order += sorted([k for k in real if cache.get(k) and stale(k)], key=lambda k: cache[k]["t"])
    # Deezer first: it is fast (about 4 calls an artist) and names the label directly.
    start, done, dz_done, apple_left = time.time(), 0, 0, BUDGET
    dz_ok = BUDGET > 0
    apple_q = []
    for k in order:
        if not dz_ok or time.time() - start > DZ_SECONDS or dz_done >= DZ_BUDGET:
            apple_q.append(k)
            continue
        r = dz_lookup(artists[k]["artist"])
        if r is None:
            print("Deezer is not answering; using Apple only for the rest")
            dz_ok = False
            apple_q.append(k)
            continue
        dz_done += 1
        if r["al"]:
            cache[k] = {**r, "t": today.isoformat(), "src": "dz"}
        else:
            cache.setdefault(k, {"al": [], "t": today.isoformat()})["dzt"] = 1
            if cache[k].get("src") != "apple":
                apple_q.append(k)
    # Apple for the rest (about 20 calls a minute).
    start = time.time()
    for k in apple_q:
        if done >= BUDGET or time.time() - start > MAX_SECONDS:
            break
        r = lookup(artists[k]["artist"], idx[k].get("c", ""))
        if r is None:
            print("Apple search is rate limiting; stopping for this run")
            break
        cache[k] = {**r, "t": today.isoformat(), "src": "apple", **({"dzt": 1} if (cache.get(k) or {}).get("dzt") else {})}
        done += 1
        time.sleep(3.1)
    print(f"Deezer lookups: {dz_done}")
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"Label lookups this run: {done}; cached artists: {len(cache)}; still to look up: {sum(1 for k in real if not cache.get(k))}")

    # Each artist's current label (their newest release) and earlier labels.
    hubs = {slug(a["artist"]): a for a in artists.values() if a.get("hub")}
    roster = defaultdict(dict)
    by = {}
    for k in real:
        if k in over:
            cur, hist = over[k], {}
        else:
            al = (cache.get(k) or {}).get("al") or []
            if not al:
                continue
            recent = [x for x in al if x[0] >= al[0][0][:4]] or al[:1]  # releases from the newest year
            cur = Counter(x[1] for x in recent).most_common(1)[0][0]
            hist = {}
            for d0, lab, _ in al:
                y = d0[:4]
                h = hist.setdefault(lab, [y, y])
                h[0], h[1] = min(h[0], y), max(h[1], y)
        if not cur:
            continue
        lk = slug(cur)
        by[k] = lk
        roster[lk][k] = "now"
        for lab in hist:
            if lab != cur and lab != "Independent":
                roster[slug(lab)].setdefault(k, "past")
        names = roster.setdefault("_names", {})
        names[lk] = cur
        for lab in hist:
            names.setdefault(slug(lab), lab)
    # Hand-listed former rosters (data/label_past.csv: key,label), e.g. Syntax Records' roster from its own site
    # (Philip, Dec 22). These only add "past" members; an artist's current label still comes from their releases.
    pp = ROOT / "data/label_past.csv"
    if pp.exists():
        for r in csv.DictReader(open(pp, encoding="utf-8")):
            if r.get("key") in real and r.get("label", "").strip():
                lk = slug(r["label"].strip())
                if roster.get(lk, {}).get(r["key"]) != "now":
                    roster[lk][r["key"]] = "past"
                roster.setdefault("_names", {}).setdefault(lk, r["label"].strip())
    names = roster.pop("_names", {})

    labels = []
    HOT = data["songs"].get("All", [])[:100]
    hot = {e["id"]: i + 1 for i, e in enumerate(HOT)}
    for lk, members in roster.items():
        name = names[lk]
        now = [k for k, s in members.items() if s == "now"]
        past = [k for k, s in members.items() if s == "past"]
        songs, seen = [], set()
        for k in now:
            for chart, g, rank, e in charted.get(k, []):
                if chart != "songs" or e["id"] in seen:
                    continue
                seen.add(e["id"])
                c = {}
                for chart2, g2, r2, e2 in charted[k]:
                    if chart2 == "songs" and e2["id"] == e["id"]:
                        c["Torch Hot 100" if g2 == "All" else f"{g2} Hot 50"] = r2
                songs.append({"id": e["id"], "t": e["t"], "k": k, "a": e["a"], "v": e.get("v"), "w": e.get("w"), "sc": e.get("sc", 0), "c": c})
        songs.sort(key=lambda s: -(s["sc"] or 0))
        arts = []
        for k in now:
            best = min((r for ch, g, r, e in charted.get(k, []) if ch == "artists" and g == "All"), default=None)
            arts.append({"k": k, "a": idx[k]["a"], "g": idx[k]["g"], "c": idx[k].get("c", ""), "r": best, "n": sum(1 for s in songs if s["k"] == k)})
        arts.sort(key=lambda x: (-x["n"], x["r"] or 999, x["a"].lower()))
        hub = hubs.get(lk)
        labels.append({
            "k": lk, "n": name, "pa": PARENT.get(name, ""), "ind": int(name == "Independent"),
            "yt": hub["channel_url"] if hub else "",
            "arts": arts, "past": sorted(({"k": k, "a": idx[k]["a"]} for k in past), key=lambda x: x["a"].lower()),
            "songs": songs[:60], "hot": sum(1 for s in songs if s["id"] in hot),
            "ones": sum(1 for s in songs if s["c"].get("Torch Hot 100") == 1 or 1 in s["c"].values()), "best": min((min(s["c"].values()) for s in songs if s["c"]), default=None),
            "sc": sum(s["sc"] or 0 for s in songs),
            "gen": Counter(a["g"] for a in arts).most_common(), "cn": Counter(a["c"] for a in arts if a["c"]).most_common(8),
        })
    # Philip (Dec 21): a label with only one artist on TORCH gets a page only when that artist is well known
    # (a Wikipedia page, or in the top 150 of the all-genre artist chart). Others are still named on the
    # artist's profile, as plain text ("pg": 0).
    wpf = ROOT / "data/wikidata.json"
    wp = {k for k, v in (json.loads(wpf.read_text(encoding="utf-8")).get("f") or {}).items() if v.get("wp")} if wpf.exists() else set()
    top = {e["k"] for e in data["artists"].get("All", [])[:150]}
    for l in labels:
        if not l["ind"] and len(l["arts"]) + len(l["past"]) <= 1 and not any(a["k"] in wp or a["k"] in top for a in l["arts"]):
            l["pg"] = 0
            l["songs"] = []
    labels.sort(key=lambda l: (-l["sc"], -len(l["arts"]), l["n"].lower()))
    hot_total = len(HOT)
    known_hot = sum(1 for e in HOT if e["k"] in by)
    out = {"asof": data["asof"], "labels": labels, "by": by, "hot_total": hot_total, "hot_known": known_hot,
           "looked_up": sum(1 for k in real if cache.get(k)), "artists": len(real)}
    (ROOT / "site/labels.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(labels)} labels, {len(by)} artists with a label, {known_hot}/{hot_total} Hot 100 songs credited to a label")


if __name__ == "__main__":
    main()
