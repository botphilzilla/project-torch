"""Take this week's snapshot of the media outlets in data/outlets.csv.

For each outlet: finds its social links on its own website (when the CSV leaves them blank),
reads its YouTube channel (subscribers, recent uploads and their views), tries its public
Instagram follower count, and looks up its website in the free Tranco top-1M ranking.
Writes data/outlet_snapshots/YYYY-MM-DD.json. No API keys needed.
"""
import csv, html, io, json, os, re, time, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ytapi, ytpause  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "en-US,en"}
SKIP = {"youtube": {"channel", "c", "user", "watch", "embed", "results", "feed", "playlist", "shorts", "iframe_api"},
        "instagram": {"p", "reel", "explore", "stories", "accounts", "tv", "reels"},
        "facebook": {"sharer", "sharer.php", "share", "plugins", "tr", "dialog", "groups", "events", "watch", "profile.php", "pages", "people", "hashtag", "photo", "story.php", "permalink.php", "login", "help", "policies"},
        "tiktok": set(), "x": {"intent", "share", "home", "search", "hashtag", "i", "widgets", "login"}}


def get(url, tries=2, raw=False):
    for a in range(tries):
        try:
            b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read()
            return b if raw else b.decode("utf-8", "ignore")
        except Exception:
            time.sleep(2 + 3 * a)
    return None


def num(s):
    s = s.replace(",", "").strip()
    m = re.match(r"([\d.]+)\s*([KMB]?)", s, re.I)
    if not m:
        return None
    return int(float(m.group(1)) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9}[m.group(2).upper()])


def links_from_site(site):
    """Social profile links the outlet lists on its own homepage."""
    h = get("https://" + site) or get("http://" + site)
    out = {}
    if not h:
        return out
    h = html.unescape(h)
    # A church's street address, when its homepage carries schema.org data (most church site builders add it).
    for m in re.finditer(r'"streetAddress"\s*:\s*"([^"]{3,120})"[^{}]*?"addressLocality"\s*:\s*"([^"]{2,60})"(?:[^{}]*?"addressRegion"\s*:\s*"([^"]{2,40})")?', h):
        out["addr"] = ", ".join(x for x in m.groups() if x)
        break
    lg = (re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', h) or re.search(r'<link[^>]+rel="apple-touch-icon[^"]*"[^>]+href="([^"]+)"', h) or [None, None])[1]
    if lg:
        out["logo"] = lg if lg.startswith("http") else urllib.parse.urljoin("https://" + site + "/", lg)
    # Social icons usually appear in both header and footer, while embedded videos link to other
    # channels once, so take the most-linked channel rather than the first.
    yts = [m.group(1) for m in re.finditer(r"youtube\.com/(channel/UC[\w-]{22}|@[\w.-]+|c/[\w.-]+|user/[\w.-]+)", h)]
    if yts:
        out["youtube"] = max(set(yts), key=yts.count)
    for k, pat in (("tiktok", r"tiktok\.com/@([\w.]+)"), ("instagram", r"instagram\.com/([\w.]+)"), ("facebook", r"facebook\.com/([\w.-]+)"), ("x", r"(?<![\w-])(?:twitter|x)\.com/(\w+)")):
        for m in re.finditer(pat, h):
            v = m.group(1).strip(".")
            if v and v.lower() not in SKIP[k]:
                out[k] = v
                break
    return out


_PREV, _YT, _SEC = {}, None, {}


def youtube_api(ref, key):
    """youtube.com pages and RSS paused (data/youtube_pause.json): the channel id from the last snapshot or
    channels.list, and its newest 15 long-form uploads from playlistItems (creators daily, others once a week;
    in between the last list is kept). Titles, dates and views are filled in for every outlet at once in main()."""
    import hashlib
    old = (_PREV.get(key) or {}).get("yt") or {}
    cid = old.get("id") or (re.search(r"(UC[\w-]{22})", ref) or [None, None])[1]
    if not cid:
        got = ytapi.channel_lookup(_YT, ref)
        cid = got[0] if got else None
    if not cid:
        return None
    rec = {k: v for k, v in old.items() if k in ("subs", "im", "views", "nv")}
    rec["id"] = cid
    rec["tt"] = ((_PREV.get(key) or {}).get("links") or {}).get("tiktok")  # was read from the channel page
    due = _SEC.get(key) == "creators" or not old.get("vids") or int(hashlib.md5(key.encode()).hexdigest(), 16) % 7 == date.today().toordinal() % 7
    ids = _YT.uploads(cid, "UULF") if due else None
    if due and ids == []:
        ids = _YT.uploads(cid, "UU")
    rec["vids"] = [{"id": i} for i in ids] if ids is not None else [{"id": v["id"]} for v in old.get("vids", []) if v.get("id")]
    return rec


def youtube(ref, key=None):
    """Channel id, subscribers, photo and the last 15 long-form uploads with their views."""
    if ytpause.PAGES or ytpause.RSS:
        return youtube_api(ref, key) if ytapi.KEY else None
    url = "https://www.youtube.com/" + (ref if not ref.startswith("UC") else "channel/" + ref)
    h = get(url)
    if not h:
        return None
    cid = (re.search(r'"externalId":"(UC[\w-]{22})"', h) or re.search(r'channel/(UC[\w-]{22})', h) or [None, None])[1]
    if not cid:
        return None
    head = h[h.find("pageHeaderViewModel"):] if "pageHeaderViewModel" in h else h
    subs = re.search(r'"([\d.,]+\s?[KMB]?) subscribers?"', head) or re.search(r'([\d.,]+\s?[KMB]?) subscribers', head)
    img = re.search(r'og:image" content="https://yt3\.(?:googleusercontent|ggpht)\.com/([^"=]+)', h)
    vids = []
    x = get(f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{cid[2:]}") or get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}") or ""
    for e in x.split("<entry>")[1:]:
        g = lambda p: (re.search(p, e) or [None, None])[1]
        vids.append({"id": g(r"<yt:videoId>([^<]+)"), "t": html.unescape(g(r"<title>([^<]*)") or "")[:110],
                     "p": (g(r"<published>([^<]+)") or "")[:10], "v": int(g(r'views="(\d+)"') or 0)})
    tt = re.search(r"tiktok\.com(?:/|%2F)(?:@|%40)([\w.]+)", h)
    rec = {"tt": tt.group(1) if tt else None, "id": cid, "subs": num(subs.group(1)) if subs else None, "im": img.group(1) if img else "", "vids": vids}
    # The About panel has the channel's lifetime views across every video, and its video count.
    a = get(f"https://www.youtube.com/channel/{cid}/about") or ""
    tv = re.search(r'"viewCountText":"([\d,.]+) views?"', a) or re.search(r'"viewCountText":\{"simpleText":"([\d,.]+) views?"', a)
    vc = re.search(r'"videoCountText":"([\d,.]+[KMB]?) videos?"', a)
    if tv:
        rec["views"] = int(re.sub(r"\D", "", tv.group(1)))
    if vc:
        rec["nv"] = num(vc.group(1))
    return rec


def instagram(handle):
    """Public follower count from the profile page's description, when Instagram serves it."""
    h = get(f"https://www.instagram.com/{handle}/", tries=1)
    m = re.search(r'content="([\d.,]+[KMB]?) Followers', h or "", re.I)
    return num(m.group(1)) if m else None


def tiktok(handle):
    """Public follower count from the profile page's embedded data, when TikTok serves it."""
    h = get(f"https://www.tiktok.com/@{handle}", tries=1)
    m = re.search(r'"followerCount":(\d+)', h or "")
    return int(m.group(1)) if m else None


def tranco():
    b = get("https://tranco-list.eu/top-1m.csv.zip", raw=True)
    if not b:
        return {}
    z = zipfile.ZipFile(io.BytesIO(b))
    ranks = {}
    for line in io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8"):
        r, d = line.strip().split(",", 1)
        ranks[d] = int(r)
    return ranks


def domain(site):
    return re.sub(r"^www\.", "", site.lower().split("/")[0])


def one(o):
    links = {k: o[k] for k in ("youtube", "instagram", "facebook", "x", "tiktok") if o.get(k)}
    if o["website"]:
        for k, v in links_from_site(o["website"]).items():
            links.setdefault(k, v)
    # "-" in a CSV column means the outlet has no account there: ignore what the website links to.
    links = {k: v for k, v in links.items() if v != "-"}
    logo = links.pop("logo", None)
    addr = links.pop("addr", None)
    rec = {"links": links}
    if addr and o.get("section") == "churches":
        rec["addr"] = addr
    if logo:
        rec["logo"] = logo
    if links.get("youtube"):
        y = youtube(links["youtube"], o["key"])
        if y:
            tt = y.pop("tt", None)
            rec["yt"] = y
            if tt:
                links.setdefault("tiktok", tt)
    if links.get("tiktok"):
        n = tiktok(links["tiktok"])
        if n:
            rec["tt"] = n
    if links.get("instagram"):
        n = instagram(links["instagram"])
        if n:
            rec["ig"] = n
    return o["key"], rec


def api(path, **q):
    q["key"] = os.environ.get("YOUTUBE_API_KEY", "").strip()
    try:
        with urllib.request.urlopen("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(q), timeout=30) as r:
            return json.load(r)
    except Exception as e:
        print(f"youtube api {path}: {e}")
        return None


def api_fix(rows, out):
    """With the YouTube API key: exact subscriber, view and video counts, and the channel
    a CSV @handle really points to (forHandle). Channels that look wrong (a handle that
    resolves to a tiny channel) get the best name search result written to
    data/channel_check.json for a person to review."""
    if not os.environ.get("YOUTUBE_API_KEY"):
        return
    for o in rows:  # handles in the CSV are the truth: resolve them exactly
        h = (o.get("youtube") or "").strip()
        if h.startswith("@") and o["key"] in out:
            r = api("channels", part="id", forHandle=h)
            cid = ((r or {}).get("items") or [{}])[0].get("id")
            y = out[o["key"]].get("yt")
            if cid and y and y.get("id") != cid:
                print(f"{o['key']}: {h} is {cid}, page scrape had {y.get('id')}")
                y["id"] = cid
    ids = [(k, r["yt"]["id"]) for k, r in out.items() if r.get("yt", {}).get("id")]
    for n in range(0, len(ids), 50):
        part = dict(ids[n:n + 50])
        r = api("channels", part="statistics,snippet", id=",".join(part.values()), maxResults=50) or {}
        st = {i["id"]: i for i in r.get("items", [])}
        for k, cid in part.items():
            i = st.get(cid)
            if not i:
                continue
            s, y = i["statistics"], out[k]["yt"]
            if not s.get("hiddenSubscriberCount"):
                y["subs"] = int(s.get("subscriberCount", 0))
            y["views"], y["nv"] = int(s.get("viewCount", 0)), int(s.get("videoCount", 0))
            th = (i["snippet"].get("thumbnails", {}).get("high") or {}).get("url", "")
            m = re.search(r"yt3\.(?:googleusercontent|ggpht)\.com/([^=]+)", th)
            if m:
                y["im"] = m.group(1)
    cp = ROOT / "data/channel_check.json"
    try:
        check = json.loads(cp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        check = {}
    low = set()
    for o in rows:
        y = out.get(o["key"], {}).get("yt") or {}
        if o.get("section") in ("creators", "churches") and y and (y.get("subs") or 0) < 5000:
            low.add(o["key"])
            if (check.get(o["key"]) or {}).get("now") == y.get("id"):
                continue  # already searched for this channel: search.list costs 100 units, so only once per channel
            r = api("search", part="snippet", type="channel", q=o["name"], maxResults=3) or {}
            check[o["key"]] = {"now": y.get("id"), "subs": y.get("subs"),
                               "search": [{"id": i["id"]["channelId"], "title": i["snippet"]["title"]} for i in r.get("items", [])]}
    check = {k: v for k, v in check.items() if k in low}
    (ROOT / "data/channel_check.json").write_text(json.dumps(check, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"api: exact counts for {len(ids)} channels, {len(check)} creators to check")



def _skipped():
    f = ROOT / "data/outlet_skip.txt"  # outlets Philip removed: never come back
    return {l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if f.exists() else set()

def main():
    rows = list(csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8")))
    rows = [r for r in rows if r["key"] not in _skipped() and r.get("youtube", "") not in _skipped()]
    ranks = tranco()
    global _YT
    _YT = ytapi.Client(int(os.environ.get("OUTLETS_BUDGET", "400")))
    _SEC.update({r["key"]: r.get("section") or "media" for r in rows})
    old = [f for f in sorted((ROOT / "data/outlet_snapshots").glob("*.json")) if f.stem < date.today().isoformat()]
    if old:
        _PREV.update(json.loads(old[-1].read_text(encoding="utf-8")).get("outlets", {}))
    out = {}
    with ThreadPoolExecutor(6) as ex:
        for k, rec in ex.map(one, rows):
            out[k] = rec
    for o in rows:
        if o["website"] and ranks:
            d = domain(o["website"])
            out[o["key"]]["tranco"] = ranks.get(d) or ranks.get("www." + d)
    if ytpause.PAGES or ytpause.RSS:  # titles, dates and today's views for every listed upload, 50 a unit
        ids = [v["id"] for r in out.values() for v in (r.get("yt") or {}).get("vids", [])]
        info, _ = _YT.videos(ids, part="snippet,statistics,status")
        ytapi.note_kids(info.values())
        pv = {v["id"]: v for r in _PREV.values() for v in ((r.get("yt") or {}).get("vids") or []) if v.get("id")}
        for r in out.values():
            y = r.get("yt")
            if not y:
                continue
            keep = []
            for v in y.get("vids", []):
                i = info.get(v["id"])
                if i:
                    keep.append({"id": v["id"], "t": i["snippet"]["title"][:110], "p": i["snippet"]["publishedAt"][:10], "v": int(i.get("statistics", {}).get("viewCount", 0) or 0)})
                elif v["id"] in pv:
                    keep.append(pv[v["id"]])
            y["vids"] = keep
        print(f"outlets (API, pages and RSS paused): {len(ids)} uploads, {_YT.used} quota units before the channel counts")
    api_fix(rows, out)
    p = ROOT / "data/outlet_snapshots"
    p.mkdir(exist_ok=True)
    day = date.today().isoformat()
    (p / f"{day}.json").write_text(json.dumps({"date": day, "tranco_ok": bool(ranks), "outlets": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    yt = sum(1 for r in out.values() if r.get("yt"))
    ig = sum(1 for r in out.values() if r.get("ig"))
    tr = sum(1 for r in out.values() if r.get("tranco"))
    tl = sum(1 for r in out.values() if r["links"].get("tiktok"))
    tt = sum(1 for r in out.values() if r.get("tt"))
    tv = sum(1 for r in out.values() if (r.get("yt") or {}).get("views"))
    print(f"outlets {day}: {len(out)} outlets, {yt} YouTube channels, {tv} with total views, {ig} Instagram counts, {tl} TikTok links, {tt} TikTok counts, {tr} Tranco ranks")


if __name__ == "__main__":
    main()
