"""Find each tracked artist's (and creator, media outlet and church channel's) Instagram, TikTok, X, Facebook, Patreon and website from the links on their
YouTube channel (links and description), then from their website or link-in-bio page (Linktree,
Beacons and similar) when TikTok or another network is still missing. Cached in data/socials.json,
so each channel is read once (re-read after 60 days)."""
import csv, json, os, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

P = "data/socials.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "en"}
SITES = {"instagram.com": "ig", "tiktok.com": "tt", "twitter.com": "x", "x.com": "x", "facebook.com": "fb", "patreon.com": "pt"}
VER = 2  # 2 = Patreon added (Dec 20): channels read before that are read again
LINKHUB = re.compile(r"linktr\.ee|beacons\.ai|hoo\.be|solo\.to|campsite\.bio|lnk\.bio|bio\.link|linkin\.bio|fanlink\.(?:to|tv)|lnk\.to|ffm\.to|smarturl\.it|tap\.bio|stan\.store|komi\.io|allmylinks|carrd\.co", re.I)
SKIP = {"p", "reel", "explore", "share", "sharer", "intent", "hashtag", "watch", "groups", "events", "join", "login", "signup", "posts", "c", "home", "user", "checkout", "bePatron", "becomepatron"}
today = date.today()
cache = json.load(open(P)) if os.path.exists(P) else {}
rows = [r for r in csv.DictReader(open("data/artists.csv", encoding="utf-8")) if r["channel_id"]]
rows += [{"channel_id": o["youtube"]} for o in csv.DictReader(open("data/outlets.csv", encoding="utf-8")) if (o.get("youtube") or "").startswith("UC")]
todo = list(dict.fromkeys(r["channel_id"] for r in rows if r["channel_id"] not in cache or cache[r["channel_id"]].get("v", 1) < VER or (today - date.fromisoformat(cache[r["channel_id"]].get("d", "2000-01-01"))).days > 60))[:3000]


import sys  # noqa: E402
sys.path.insert(0, os.path.dirname(__file__))
import ytpause  # noqa: E402
DESC = {}
if ytpause.PAGES:  # About pages paused: the channel description from channels.list (50 channels a unit)
    import ytapi
    _C = ytapi.Client(100)
    for n in range(0, len(todo), 50):
        r = _C.call("channels", part="snippet", id=",".join(todo[n:n + 50]), maxResults=50)
        if r is None:
            break
        DESC.update({it["id"]: it["snippet"].get("description", "") for it in r.get("items", [])})
    todo = [c for c in todo if c in DESC]
    print(f"socials (API): {len(todo)} channel descriptions, {_C.used} units")


def one(cid):
    if ytpause.PAGES:
        h = DESC.get(cid)
        if h is None:
            return cid, None
        out = {"d": today.isoformat(), "v": VER, "api": 1}
        for u in re.findall(r"https?://[^\s\"'<>)]+", h):
            m = re.match(r"https?://(?:www\.|m\.)?([\w.]+\.com)/@?([\w.\-]+)", u)
            if m and m.group(1) in SITES and m.group(2).lower() not in SKIP:
                out.setdefault(SITES[m.group(1)], m.group(2))
            elif LINKHUB.search(u):
                out.setdefault("lt", u.split("?")[0])
            elif "web" not in out and not re.search(r"youtube|youtu\.be|google|spotify|apple|instagram|tiktok|twitter|x\.com|facebook|patreon|linktr\.ee", u):
                out["web"] = u.split("?")[0]
        m = re.search(r"tiktok\.com/@([\w.]+)", h)
        if m and "tt" not in out:
            out["tt"] = m.group(1).rstrip(".")
        return cid, out
    for a in range(2):
        try:
            h = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/channel/{cid}/about", headers=UA), timeout=25).read().decode("utf-8", "ignore")
            break
        except Exception:
            time.sleep(3)
    else:
        return cid, None
    out = {"d": today.isoformat(), "v": VER}
    urls = [urllib.parse.unquote(m) for m in re.findall(r"q=(https?%3A%2F%2F[^\"&\\\\]+)", h)]
    urls += re.findall(r'"(?:url|webCommandMetadata)"[^"]*"(https?://(?:www\.)?(?:instagram|tiktok|twitter|x|facebook|patreon)\.com/[^"]+)"', h)
    for u in urls:
        m = re.match(r"https?://(?:www\.|m\.)?([\w.]+\.com)/@?([\w.\-]+)", u)
        if m and m.group(1) in SITES and m.group(2).lower() not in SKIP:
            out.setdefault(SITES[m.group(1)], m.group(2))
        elif LINKHUB.search(u):
            out.setdefault("lt", u.split("?")[0])
        elif "web" not in out and not re.search(r"youtube|youtu\.be|google|spotify|apple|instagram|tiktok|twitter|x\.com|facebook|patreon|linktr\.ee", u):
            out["web"] = u.split("?")[0]
    # Handles written in the channel description, e.g. "TikTok: tiktok.com/@name".
    m = re.search(r"tiktok\.com(?:/|\\u002F|%2F)(?:@|%40)([\w.]+)", h)
    if m and "tt" not in out:
        out["tt"] = m.group(1).rstrip(".")
    m = re.search(r"patreon\.com(?:/|\\u002F|%2F)(?!c/|join|login|posts|user|bePatron)([A-Za-z0-9_\-]{2,60})", h)
    if m and "pt" not in out:
        out["pt"] = m.group(1)
    return cid, out


def from_page(url):
    """Social handles linked from a website or link-in-bio page."""
    try:
        h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read(800_000).decode("utf-8", "ignore")
    except Exception:
        return None
    found = {}
    for host, key in SITES.items():
        for m in re.finditer(r"(?<![\w.])(?:www\.|m\.)?" + re.escape(host) + r"(?:/|\\/|%2F)@?([\w.\-]+)", h):
            hnd = m.group(1).rstrip(".")
            if ".php" in hnd or hnd.lower().split(".")[0] in SKIP:
                continue
            if hnd.lower() not in SKIP and not hnd.lower().startswith(("tr", "plugins", "dialog", "embed", "v2", "oembed")) or key == "tt":
                if key == "tt" and hnd.lower() in ("embed", "tag", "music", "discover", "t"):
                    continue
                found.setdefault(key, hnd)
                break
    return found


def enrich(cid):
    v = cache[cid]
    got = {}
    for k in ("lt", "web"):
        if v.get(k):
            r = from_page(v[k])
            if r:
                for net, hnd in r.items():
                    if net not in v and net not in got:
                        got[net] = hnd
    return cid, got


with ThreadPoolExecutor(8) as ex:
    for i, (cid, v) in enumerate(ex.map(one, todo)):
        if v is not None:
            cache[cid] = {**cache.get(cid, {}), **v} if v.get("api") else v  # API reads only add links
        if i % 300 == 299:
            json.dump(cache, open(P, "w"))
# Second pass: website and link-in-bio pages for profiles still missing TikTok (each read once).
more = [c for c, v in cache.items() if "tt" not in v and not v.get("e") and (v.get("lt") or v.get("web"))][:1500]
added = 0
with ThreadPoolExecutor(12) as ex:
    for cid, got in ex.map(enrich, more):
        cache[cid].update(got)
        cache[cid]["e"] = 1
        added += int("tt" in got)
print(f"socials: checked {len(more)} websites and link pages, found {added} more TikToks")
json.dump(cache, open(P, "w"), separators=(",", ":"))
print(f"socials: read {len(todo)} channels, {sum(1 for v in cache.values() if len(v) > 1)} of {len(cache)} have links")
