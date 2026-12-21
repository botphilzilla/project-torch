"""Every video on each profile's channel (creators, media outlets and artists), from the
YouTube Data API (free key, 10,000 quota units a day).

Needs the YOUTUBE_API_KEY secret; without it this does nothing. Writes
site/videos/o-<outlet key>.json and site/videos/a-<artist key>.json: a list of
{id, t (title), p (published date), v (views), d (seconds)}, newest first.

A channel costs about 2 units per 50 videos. All channels together cost more than one
day's quota, so each run spends up to BUDGET units: first on channels never pulled
(creators, then media, then artists), then on the ones refreshed longest ago.
site/videos/_state.json remembers when each was last pulled. The folder is kept on the
"videos" branch, not on main, so daily view counts don't bloat the repository history.
"""
import csv, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
API = "https://www.googleapis.com/youtube/v3/"
BUDGET = 7500  # leaves room for catalog.py and church_live.py
MAXV = 5000  # newest videos kept for the very largest channels
OUT = ROOT / "site/videos"
lock = threading.Lock()
used = 0
dead = False


def call(path, **q):
    global used, dead
    with lock:
        if used >= BUDGET or dead:
            return None
        used += 1
    q["key"] = KEY
    url = API + path + "?" + urllib.parse.urlencode(q)
    for n in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read()[:300]
            if e.code == 403 and b"quota" in body.lower():
                print("youtube api: daily quota used up")
                dead = True
                return None
            if e.code in (400, 403, 404):
                return {}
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
    """The channel's videos, or None if the quota ran out part way (so no half list is saved)."""
    ids, tok = [], None
    while len(ids) < MAXV:
        q = {"part": "contentDetails", "playlistId": "UU" + cid[2:], "maxResults": 50}
        if tok:
            q["pageToken"] = tok
        r = call("playlistItems", **q)
        if r is None:
            return None
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    vids = []
    for n in range(0, len(ids), 50):
        r = call("videos", part="snippet,statistics,contentDetails", id=",".join(ids[n:n + 50]), maxResults=50)
        if r is None:
            return None
        for v in r.get("items", []):
            vids.append({"id": v["id"], "t": v["snippet"]["title"][:110], "p": v["snippet"]["publishedAt"][:10],
                         "v": int(v.get("statistics", {}).get("viewCount", 0)), "d": secs(v["contentDetails"].get("duration"))})
    vids.sort(key=lambda v: v["p"], reverse=True)
    return vids


def profiles():
    """(file name, channel id, group) for every profile, in pull priority order."""
    out = []
    rows = list(csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8")))
    snaps = sorted((ROOT / "data/outlet_snapshots").glob("*.json"))
    cur = json.loads(snaps[-1].read_text(encoding="utf-8"))["outlets"] if snaps else {}
    for sec in ("creators", "churches", "media"):
        for o in rows:
            cid = ((cur.get(o["key"]) or {}).get("yt") or {}).get("id")
            if (o.get("section") or "media") == sec and cid and o.get("youtube") != "-":
                out.append((f"o-{o['key']}", cid, sec))
    for a in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")):
        if a["channel_id"] and a.get("hub") != "1":
            out.append((f"a-{a['key']}", a["channel_id"], "artists"))
    return out


def main():
    if not KEY:
        print("allvideos: no YOUTUBE_API_KEY yet, skipping")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    sp = OUT / "_state.json"
    state = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    today = date.today().isoformat()
    allp = profiles()
    todo = [p for p in allp if state.get(p[0]) != today]
    todo.sort(key=lambda p: state.get(p[0], ""))  # never pulled first (stable sort keeps priority order), then oldest
    done = {"creators": 0, "churches": 0, "media": 0, "artists": 0}
    nvid = 0

    def one(p):
        if used >= BUDGET or dead:
            return p, None
        return p, channel(p[1])

    with ThreadPoolExecutor(4) as ex:
        for (name, cid, grp), vids in ex.map(one, todo):
            if vids is None:
                continue
            (OUT / f"{name}.json").write_text(json.dumps(vids, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            state[name] = today
            done[grp] += 1
            nvid += len(vids)
    sp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    left = sum(1 for p in allp if p[0] not in state)
    print(f"allvideos: pulled {done["creators"]} creators, {done["churches"]} churches, {done['media']} media, {done['artists']} artists "
          f"({nvid} videos, {used} quota units); {left} of {len(allp)} profiles not pulled yet")


if __name__ == "__main__":
    main()
