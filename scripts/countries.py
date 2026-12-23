"""Look up the country each tracked YouTube channel lists on its About page; cached in data/countries.json."""
import csv, json, os, re, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
P = "data/countries.json"
UA = {"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}
cc = json.load(open(P)) if os.path.exists(P) else {}
rows = [r for r in csv.DictReader(open("data/artists.csv", encoding="utf-8")) if r["channel_id"] and r["channel_id"] not in cc]
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
import ytpause  # noqa: E402
if ytpause.PAGES:  # About pages paused: the channel's country from channels.list snippet, 50 channels a unit
    import ytapi
    C = ytapi.Client(100)
    ids = [r["channel_id"] for r in rows]
    for n in range(0, len(ids), 50):
        r = C.call("channels", part="snippet", id=",".join(ids[n:n + 50]), maxResults=50)
        if r is None:
            break
        got = {it["id"]: it["snippet"].get("country", "") for it in r.get("items", [])}
        for cid in ids[n:n + 50]:
            cc[cid] = got.get(cid, "")
    json.dump(cc, open(P, "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"countries (API): {sum(1 for v in cc.values() if v)} of {len(cc)} channels; {C.used} units")
    sys.exit(0)

def one(cid):
    for a in range(2):
        try:
            h = urllib.request.urlopen(urllib.request.Request(f"https://www.youtube.com/channel/{cid}/about", headers=UA), timeout=25).read().decode("utf-8", "ignore")
            m = re.search(r'"country":"([^"]+)"', h)
            return cid, m.group(1) if m else ""
        except Exception:
            time.sleep(3)
    return cid, None

with ThreadPoolExecutor(8) as ex:
    for cid, v in ex.map(one, [r["channel_id"] for r in rows]):
        if v is not None: cc[cid] = v
json.dump(cc, open(P, "w"), ensure_ascii=False, separators=(",", ":"))
print(f"countries: {sum(1 for v in cc.values() if v)} of {len(cc)} channels")
