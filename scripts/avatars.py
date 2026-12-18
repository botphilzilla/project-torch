"""Look up each tracked channel's profile picture once and keep it in data/avatars.json."""
import csv, json, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
P = "data/avatars.json"
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}
av = json.load(open(P)) if os.path.exists(P) else {}
rows = [r for r in csv.DictReader(open("data/artists.csv", encoding="utf-8")) if r["channel_id"] and r["channel_id"] not in av]

def one(cid):
    for a in range(2):
        try:
            h = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/channel/{cid}", headers=UA), timeout=25).read().decode("utf-8", "ignore")
            m = re.search(r'og:image" content="https://yt3\.(?:googleusercontent|ggpht)\.com/([^"=]+)', h)
            return cid, m.group(1) if m else ""
        except Exception:
            time.sleep(3)
    return cid, None

with ThreadPoolExecutor(8) as ex:
    for i, (cid, v) in enumerate(ex.map(one, [r["channel_id"] for r in rows])):
        if v is not None: av[cid] = v
        if i % 200 == 199: json.dump(av, open(P, "w"))
json.dump(av, open(P, "w"), separators=(",", ":"))
print(f"avatars: {sum(1 for v in av.values() if v)} of {len(av)} channels")
