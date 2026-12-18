"""Every video on each creator's channel, from the YouTube Data API (free key, daily quota).

Needs the YOUTUBE_API_KEY secret; without it this does nothing. Reads the creators'
channel ids from the newest outlet snapshot and writes site/creators/<key>.json:
a list of {id, t (title), p (published date), v (views), d (seconds)}, newest first.
Cost is about 2 quota units per 50 videos, far under the 10,000 a day Google gives.
"""
import csv, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
API = "https://www.googleapis.com/youtube/v3/"
BUDGET = 8000
used = 0


def call(path, **q):
    global used
    used += 1
    q["key"] = KEY
    url = API + path + "?" + urllib.parse.urlencode(q)
    for n in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404):
                print(f"youtube api {path}: HTTP {e.code} {e.read()[:200]!r}")
                return None
            time.sleep(2 * (n + 1))
        except Exception:
            time.sleep(2 * (n + 1))
    return None


def secs(iso):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def channel(cid):
    ids, tok = [], None
    while used < BUDGET:
        q = {"part": "contentDetails", "playlistId": "UU" + cid[2:], "maxResults": 50}
        if tok:
            q["pageToken"] = tok
        r = call("playlistItems", **q)
        if not r:
            break
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids = []
    for n in range(0, len(ids), 50):
        if used >= BUDGET:
            break
        r = call("videos", part="snippet,statistics,contentDetails", id=",".join(ids[n:n + 50]), maxResults=50)
        for v in (r or {}).get("items", []):
            vids.append({"id": v["id"], "t": v["snippet"]["title"][:110], "p": v["snippet"]["publishedAt"][:10],
                         "v": int(v.get("statistics", {}).get("viewCount", 0)), "d": secs(v["contentDetails"].get("duration"))})
    vids.sort(key=lambda v: v["p"], reverse=True)
    return vids


def main():
    if not KEY:
        print("allvideos: no YOUTUBE_API_KEY yet, skipping")
        return
    rows = [r for r in csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8")) if r.get("section") == "creators"]
    snaps = sorted((ROOT / "data/outlet_snapshots").glob("*.json"))
    if not snaps:
        return
    cur = json.loads(snaps[-1].read_text(encoding="utf-8"))["outlets"]
    out = ROOT / "site/creators"
    out.mkdir(exist_ok=True)
    done = 0
    for o in rows:
        cid = ((cur.get(o["key"]) or {}).get("yt") or {}).get("id")
        if not cid or used >= BUDGET:
            continue
        vids = channel(cid)
        if vids:
            (out / f"{o['key']}.json").write_text(json.dumps(vids, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            done += 1
    print(f"allvideos: {done} creators, {used} quota units used")


if __name__ == "__main__":
    sys.exit(main())
