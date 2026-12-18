"""Find each tracked artist's Instagram, TikTok, X, Facebook and website from the links on their
YouTube channel. Cached in data/socials.json, so each channel is read once (re-read after 60 days)."""
import csv, json, os, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date

P = "data/socials.json"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "en"}
SITES = {"instagram.com": "ig", "tiktok.com": "tt", "twitter.com": "x", "x.com": "x", "facebook.com": "fb"}
SKIP = {"p", "reel", "explore", "share", "sharer", "intent", "hashtag", "watch", "groups", "events"}
today = date.today()
cache = json.load(open(P)) if os.path.exists(P) else {}
rows = [r for r in csv.DictReader(open("data/artists.csv", encoding="utf-8")) if r["channel_id"]]
todo = [r["channel_id"] for r in rows if r["channel_id"] not in cache or (today - date.fromisoformat(cache[r["channel_id"]].get("d", "2000-01-01"))).days > 60][:3000]


def one(cid):
    for a in range(2):
        try:
            h = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/channel/{cid}/about", headers=UA), timeout=25).read().decode("utf-8", "ignore")
            break
        except Exception:
            time.sleep(3)
    else:
        return cid, None
    out = {"d": today.isoformat()}
    urls = [urllib.parse.unquote(m) for m in re.findall(r"q=(https?%3A%2F%2F[^\"&\\\\]+)", h)]
    urls += re.findall(r'"(?:url|webCommandMetadata)"[^"]*"(https?://(?:www\.)?(?:instagram|tiktok|twitter|x|facebook)\.com/[^"]+)"', h)
    for u in urls:
        m = re.match(r"https?://(?:www\.|m\.)?([\w.]+\.com)/@?([\w.\-]+)", u)
        if m and m.group(1) in SITES and m.group(2).lower() not in SKIP:
            out.setdefault(SITES[m.group(1)], m.group(2))
        elif "web" not in out and not re.search(r"youtube|youtu\.be|google|spotify|apple|instagram|tiktok|twitter|x\.com|facebook|linktr\.ee", u):
            out["web"] = u.split("?")[0]
    return cid, out


with ThreadPoolExecutor(8) as ex:
    for i, (cid, v) in enumerate(ex.map(one, todo)):
        if v is not None:
            cache[cid] = v
        if i % 300 == 299:
            json.dump(cache, open(P, "w"))
json.dump(cache, open(P, "w"), separators=(",", ":"))
print(f"socials: read {len(todo)} channels, {sum(1 for v in cache.values() if len(v) > 1)} of {len(cache)} have links")
