"""Find Christian artists TORCH doesn't track yet, from record label rosters (past and present) and
Christian genre lists on Wikipedia, then match each one to its official YouTube channel.

- Candidates come only from Christian labels and Christian genre categories (see SOURCES), so
  mainstream acts are not pulled in. Names in data/discover_skip.txt (one per line) are never added.
- A candidate is added to data/artists.csv only when a YouTube channel's name matches the artist's
  name exactly (ignoring case, punctuation and "music"/"official"/"VEVO"/"band") and the channel
  has at least MIN_SUBS subscribers.
- Every candidate tried is logged in data/discovered.csv (added / nomatch / skip) so it isn't
  searched again for 30 days. Runs in the nightly GitHub Action; DISCOVER_BUDGET caps searches.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "data/artists.csv"
LOG = ROOT / "data/discovered.csv"
SKIP = ROOT / "data/discover_skip.txt"
CANDS = ROOT / "data/discover_candidates.csv"  # hand-researched names (e.g. Korean CCM), checked first
BUDGET = int(os.environ.get("DISCOVER_BUDGET", "80"))
MAX_SECONDS = int(os.environ.get("DISCOVER_SECONDS", str(10 * 60)))
MIN_SUBS = 1000
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept-Language": "en"}

# (Wikipedia category, genre on TORCH). Labels first (past and present), then genre lists.
SOURCES = [
    ("Tooth & Nail Records artists", "Rock & Metal"), ("Solid State Records artists", "Rock & Metal"),
    ("Facedown Records artists", "Rock & Metal"), ("BEC Recordings artists", "Rock & Metal"),
    ("5 Minute Walk Records artists", "Rock & Metal"), ("Flicker Records artists", "Rock & Metal"),
    ("Rode Dog Records artists", "Rock & Metal"), ("Strike First Records artists", "Rock & Metal"),
    ("Reach Records artists", "Hip-Hop"), ("Cross Movement Records artists", "Hip-Hop"),
    ("Lamp Mode Recordings artists", "Hip-Hop"), ("Humble Beast artists", "Hip-Hop"),
    ("Uprok Records artists", "Hip-Hop"), ("Clear Sight Music artists", "Hip-Hop"),
    ("Gotee Records artists", "CCM / Pop"), ("Sparrow Records artists", "CCM / Pop"),
    ("ForeFront Records artists", "CCM / Pop"), ("Essential Records (Christian) artists", "CCM / Pop"),
    ("Centricity Music artists", "CCM / Pop"), ("Provident Label Group artists", "CCM / Pop"),
    ("Word Records artists", "CCM / Pop"), ("Fair Trade Services artists", "CCM / Pop"),
    ("Inpop Records artists", "CCM / Pop"), ("Myrrh Records artists", "CCM / Pop"),
    ("Star Song Communications artists", "CCM / Pop"), ("Reunion Records artists", "CCM / Pop"),
    ("Benson Records artists", "CCM / Pop"), ("Capitol Christian Music Group artists", "CCM / Pop"),
    ("EMI Christian Music Group artists", "CCM / Pop"), ("Curb Word artists", "CCM / Pop"),
    ("Integrity Music artists", "Praise & Worship"), ("Hillsong Music artists", "Praise & Worship"),
    ("Bethel Music artists", "Praise & Worship"), ("Elevation Worship Records artists", "Praise & Worship"),
    ("Maranatha! Music artists", "Praise & Worship"), ("Vineyard Music artists", "Praise & Worship"),
    ("Verity Records artists", "Gospel"), ("Tyscot Records artists", "Gospel"),
    ("Motown Gospel artists", "Gospel"), ("RCA Inspiration artists", "Gospel"),
    ("EMI Gospel artists", "Gospel"), ("Malaco Records artists", "Gospel"),
    ("Daywind Records artists", "Gospel"), ("Gaither Music Group artists", "Gospel"),
    ("Spring Hill Music Group artists", "Gospel"),
    ("Christian hip hop musicians", "Hip-Hop"), ("Christian hip hop groups", "Hip-Hop"),
    ("American Christian rock groups", "Rock & Metal"), ("Christian metal musical groups", "Rock & Metal"),
    ("Christian punk groups", "Rock & Metal"), ("Christian hardcore musical groups", "Rock & Metal"),
    # Dropped Dec 22 (artist audit): "American performers of Christian music" and "Performers of contemporary
    # Christian music" list anyone who ever made one gospel record (Brenda Lee, Perry Como, Lou Gramm...).
    ("American gospel singers", "Gospel"), ("Southern gospel performers", "Gospel"),
    ("Performers of Christian rock music", "Rock & Metal"), ("Christian electronic dance music musicians", "Electronic & Dance"),
]
BAD_TITLE = re.compile(r"^(List of|Category:|Template:)|discography|\(album\)|\(song\)|\(EP\)|\bRecords\b|\bMusic Group\b", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"&", " and ", s)
    s = re.sub(r"\b(the|official|music|vevo|band|tv|channel|ministries|ministry)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def unorm(s):
    """Like norm, but keeps non-Latin letters (Hangul etc.) so Korean channel names can match."""
    s = unicodedata.normalize("NFKC", s or "").lower().replace("&", " and ")
    s = re.sub(r"\b(the|official|music|vevo|band|tv|channel|ministries|ministry)\b", " ", s)
    return re.sub(r"[\W_]+", "", s)


def slug(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)[:40] or "artist"


def name_of(title):
    return re.sub(r"\s*\((band|musician|rapper|singer|group|artist|American band|Christian band|singer-songwriter|hip hop group|[A-Za-z ]*band|[A-Za-z ]*musician|[A-Za-z ]*singer|[A-Za-z ]*rapper)\)\s*$", "", title).strip()


def get(url, tries=2):
    for a in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")
        except Exception:
            time.sleep(2 + 2 * a)
    return None


def wiki_members(cat):
    out, cont = [], ""
    while True:
        q = {"action": "query", "list": "categorymembers", "cmtitle": "Category:" + cat, "cmlimit": "500",
             "cmtype": "page", "format": "json"}
        if cont:
            q["cmcontinue"] = cont
        h = get("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q))
        if not h:
            break
        j = json.loads(h)
        out += [m["title"] for m in j.get("query", {}).get("categorymembers", [])]
        cont = j.get("continue", {}).get("cmcontinue")
        if not cont:
            break
    return out


def subs_num(t):
    m = re.search(r"([\d.,]+)\s*([KMB]?)\s*subscriber", t or "", re.I)
    if not m:
        return 0
    n = float(m.group(1).replace(",", ""))
    return int(n * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2).upper()])


_SEARCHES = [0]


def api_search(name):
    """search.list type=channel (counted against the project's separate 'Search Queries per day' limit of 100), then
    channels.list for subscriber counts (1 unit). None when this run's YT_SEARCH_MAX is used up or the API refuses."""
    import ytapi
    if not ytapi.KEY or _SEARCHES[0] >= int(os.environ.get("YT_SEARCH_MAX", "0")):
        return None
    global _YTS
    try:
        _YTS
    except NameError:
        _YTS = ytapi.Client(500)
    _SEARCHES[0] += 1
    r = _YTS.call("search", part="snippet", type="channel", q=name, maxResults=10)
    if r is None or "items" not in r:
        return None
    ids = [i["id"]["channelId"] for i in r["items"] if i.get("id", {}).get("channelId")]
    title = {i["id"]["channelId"]: i["snippet"]["title"] for i in r["items"] if i.get("id", {}).get("channelId")}
    subs = {}
    if ids:
        c = _YTS.call("channels", part="statistics", id=",".join(ids), maxResults=50) or {}
        subs = {i["id"]: (0 if i["statistics"].get("hiddenSubscriberCount") else int(i["statistics"].get("subscriberCount", 0) or 0)) for i in c.get("items", [])}
    return [(i, title[i], subs.get(i, 0)) for i in ids]


def yt_channels(name):
    """Channel results for a name: [(channel_id, title, subscribers)]."""
    import ytpause
    if ytpause.PAGES:  # youtube.com search pages are paused (data/youtube_pause.json): the API's search.list instead,
        return api_search(name)  # which has its own small daily limit (100 searches), so only when YT_SEARCH_MAX allows
    h = get("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": name, "sp": "EgIQAg=="}))
    if not h:
        return None
    out = []
    for m in re.finditer(r'"channelRenderer":\{"channelId":"(UC[\w-]{22})","title":\{"simpleText":"((?:[^"\\]|\\.)*)"\}', h):
        chunk = h[m.end(): m.end() + 3000]
        st = re.findall(r'"simpleText":"([^"]*subscribers?)"', chunk)
        title = json.loads('"' + m.group(2) + '"')
        out.append((m.group(1), title, subs_num(st[0]) if st else 0))
    return out


def yt_page(url):
    """(channel_id, title, subscribers) read from an official channel link, or None."""
    import ytpause
    if ytpause.PAGES:  # youtube.com pages are paused: channels.list instead (1 unit)
        import ytapi
        if not ytapi.KEY:
            return None
        global _YTC
        try:
            _YTC
        except NameError:
            _YTC = ytapi.Client(300)
        got = ytapi.channel_lookup(_YTC, url)
        return got[:3] if got else None
    h = get(url if url.startswith("http") else "https://" + url)
    if not h:
        return None
    cid = re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', h) or re.search(r'<meta itemprop="identifier" content="(UC[\w-]{22})"', h)
    t = re.search(r'<meta property="og:title" content="([^"]*)"', h)
    st = re.search(r'"content":"([\d.,]+[KMB]?) subscribers"', h) or re.search(r'"subscriberCountText":\{"simpleText":"([^"]+)"', h) or re.search(r'([\d.,]+[KMB]?) subscribers', h)
    if not cid or not t:
        return None
    import html as _h
    return cid.group(1), _h.unescape(t.group(1)), subs_num((st.group(1) if st else "") + " subscribers")


def deezer_verified(name, cid):
    """True when the YouTube channel posts at least one song from the Deezer catalog of the artist with this exact
    name (the channel finder's check). Stops same-name strangers (baking, gaming, DIY channels) from being added."""
    from find_channels import dz, feed_titles, nrm as fnrm  # lazy: find_channels imports this module
    from build import core
    r = dz("/search/artist?" + urllib.parse.urlencode({"q": name, "limit": 10}))
    hits = [h for h in ((r or {}).get("data") or []) if fnrm(h.get("name")) == fnrm(name)]
    songs = set()
    for h in hits[:3]:
        t = dz(f"/artist/{h['id']}/top?limit=50") or {}
        songs |= {core({"a": name, "t": x.get("title", "")}) for x in t.get("data") or []}
    songs.discard("")
    if not songs:
        return False
    own = {core({"a": name, "t": t}) for t in feed_titles(cid)}
    own.discard("")
    return bool(own & songs)


def main():
    t0 = time.time()
    rows = list(csv.DictReader(open(ART, encoding="utf-8")))
    fields = list(rows[0].keys())
    have = {norm(r["artist"]) for r in rows}
    keys = {r["key"] for r in rows}
    cids = {r["channel_id"] for r in rows if r["channel_id"]}
    bp = ROOT / "data/channel_block.txt"  # wrong channels from the artist audit
    if bp.exists():
        cids |= {l.split("#")[0].strip() for l in bp.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()}
    skip = {norm(l) for l in open(SKIP, encoding="utf-8").read().splitlines() if l.strip() and not l.startswith("#")} if SKIP.exists() else set()
    log = {r["name"]: r for r in csv.DictReader(open(LOG, encoding="utf-8"))} if LOG.exists() else {}
    retry = (date.today() - timedelta(days=30)).isoformat()

    cands = []
    seen = set()
    extra = {}
    if CANDS.exists():
        for c in csv.DictReader(open(CANDS, encoding="utf-8")):
            n = c["name"].strip()
            k = norm(n)
            if not n or k in have or k in skip or k in seen:
                continue
            seen.add(k)
            al = [a.strip() for a in c.get("aliases", "").split("|") if a.strip()]
            ok = {unorm(a) for a in al} | (set() if c.get("strict") == "yes" else {unorm(n)})
            ok |= {unorm(a) + unorm(b) for a in [n] + al for b in [n] + al if a != b}
            extra[n] = (ok, {f: c.get(f, "") for f in ("subgenre", "country", "lang")}, al[0] if al and c.get("strict") == "yes" else n, c.get("url", "").strip())
            cands.append((n, "candidates: " + c.get("source", ""), c["genre"], ""))
    # Artists from Christian award winner/nominee lists (scripts/awards_wiki.py), newest first.
    AWC = ROOT / "data/award_candidates.csv"
    if AWC.exists():
        for c in csv.DictReader(open(AWC, encoding="utf-8")):
            n = c["name"].strip()
            k = norm(n)
            if not n or k in have or k in skip or k in seen:
                continue
            seen.add(k)
            extra[n] = ({unorm(n)}, {"subgenre": c.get("subgenre", ""), "country": "", "lang": ""}, n, "")
            cands.append((n, f"award lists: {c.get('shows', '')} ({c.get('noms')} noms, {c.get('wins')} wins)", c["genre"], c.get("wiki", "")))
    for cat, genre in SOURCES:
        if time.time() - t0 > MAX_SECONDS / 3:
            break
        ms = wiki_members(cat)
        for t in ms:
            if BAD_TITLE.search(t):
                continue
            n = name_of(t)
            k = norm(n)
            if not k or k in have or k in seen or k in skip:
                continue
            seen.add(k)
            cands.append((n, cat.replace(" artists", ""), genre, t))
        print(f"discover: {cat}: {len(ms)} pages")
    todo = [c for c in cands if not (c[0] in log and log[c[0]]["checked"] >= retry)]
    print(f"discover: {len(cands)} artists not on TORCH yet, {len(todo)} to check")

    added = tried = 0
    for n, src, genre, wt in todo:
        if tried >= BUDGET or time.time() - t0 > MAX_SECONDS:
            break
        ok, more, q, link = extra.get(n, ({unorm(n)}, {}, n, ""))
        res = None
        if link:  # a researched channel link: accept it only if the channel's own name matches the artist
            pg = yt_page(link)
            res = [pg] if pg else None
        if not res:
            res = yt_channels(q)
        tried += 1
        time.sleep(1.5)
        if res is None:
            continue
        hit = next(((c, t, s) for c, t, s in res[:6] if (norm(t) == norm(n) if n not in extra else unorm(t) in ok) and s >= MIN_SUBS and c not in cids), None)
        status, cid, subs = "nomatch", "", 0
        if hit and not src.startswith("candidates") and not deezer_verified(n, hit[0]):
            hit, status = None, "unverified"  # Wikipedia / award-list names need a Deezer song match
        if hit:
            cid, _, subs = hit
            k = slug(n)
            while k in keys:
                k += "x"
            keys.add(k); cids.add(cid); have.add(norm(n))
            r = {f: "" for f in fields}
            r.update({"key": k, "artist": n, "genre": genre, "channel_id": cid,
                      "channel_url": f"https://www.youtube.com/channel/{cid}"})
            r.update({f: v for f, v in more.items() if f in fields and v})
            rows.append(r)
            status = "added"
            added += 1
        log[n] = {"name": n, "source": src, "wiki": wt, "genre": genre, "status": status, "channel_id": cid,
                  "subs": str(subs), "checked": date.today().isoformat()}

    w = csv.DictWriter(open(ART, "w", encoding="utf-8", newline=""), fieldnames=fields, lineterminator="\n")
    w.writeheader(); w.writerows(rows)
    lf = ["name", "source", "wiki", "genre", "status", "channel_id", "subs", "checked"]
    w = csv.DictWriter(open(LOG, "w", encoding="utf-8", newline=""), fieldnames=lf, lineterminator="\n")
    w.writeheader(); w.writerows(sorted(log.values(), key=lambda r: r["name"].lower()))
    print(f"discover: checked {tried}, added {added} new artists")


if __name__ == "__main__":
    main()
