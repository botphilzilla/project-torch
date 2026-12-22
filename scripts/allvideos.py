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
BUDGET = int(os.environ.get("ALLVIDEOS_BUDGET", "6000"))  # the nightly job spends ~2,800 before this; leaves ~1,200 a day for church_live.py (~100-450/day) and the rest
MAXV = 5000  # newest videos kept for the very largest channels
OUT = ROOT / "site/videos"
lock = threading.Lock()
KIDS = []  # videos.list answers, for the Made for Kids list (ytapi.note_kids); status costs no extra quota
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
        r = call("videos", part="snippet,statistics,contentDetails,status", id=",".join(ids[n:n + 50]), maxResults=50)
        if r is None:
            return None
        KIDS.extend({"id": x["id"], "status": {"madeForKids": (x.get("status") or {}).get("madeForKids")}} for x in r.get("items", []) if "madeForKids" in (x.get("status") or {}))
        for v in r.get("items", []):
            vids.append({"id": v["id"], "t": v["snippet"]["title"][:110], "p": v["snippet"]["publishedAt"][:10],
                         "v": int(v.get("statistics", {}).get("viewCount", 0)), "d": secs(v["contentDetails"].get("duration"))})
    vids.sort(key=lambda v: v["p"], reverse=True)
    return vids


def profiles():
    """(file name, channel id, group) for every profile, in pull priority order."""
    out = []
    skp = ROOT / "data/outlet_skip.txt"
    skip = {l.strip() for l in skp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if skp.exists() else set()
    rows = [o for o in csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8")) if o["key"] not in skip]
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


# Philip (Dec 21): save quota. Songs matter most, so every artist song's views refresh daily;
# whole channel lists (talks, podcasts, sermons, vlogs, new uploads) are re-pulled weekly or monthly.
# New uploads already reach the charts every day through fetch.py (free RSS feeds).
NOSONG = re.compile(r"(?i)podcast|interview|episode|\bep\.? ?\d|vlog|sermon|livestream|live stream|q ?& ?a|reaction|behind the scenes|#shorts|devotional|teaching|\btalk")
FULL_DAYS = {"artists": 30, "creators": 7, "churches": 30, "media": 30}


def songlike(x):
    return 60 <= (x.get("d") or 0) <= 900 and not NOSONG.search(x.get("t") or "")


def views(ids):
    """({id: views}, ids YouTube really answered for), or None if the quota ran out part way. A batch that
    errored counts as unanswered, so its videos are never treated as deleted."""
    out, answered = {}, set()
    for n in range(0, len(ids), 50):
        batch = ids[n:n + 50]
        r = call("videos", part="statistics,status", id=",".join(batch), maxResults=50)
        if r is None:
            return None
        if "items" not in r:
            continue
        KIDS.extend({"id": x["id"], "status": {"madeForKids": (x.get("status") or {}).get("madeForKids")}} for x in r["items"] if "madeForKids" in (x.get("status") or {}))
        answered.update(batch)
        for v in r["items"]:
            out[v["id"]] = int(v.get("statistics", {}).get("viewCount", 0))
    return out, answered


def days_since(d, today):
    try:
        return (date.fromisoformat(today) - date.fromisoformat(d)).days
    except (TypeError, ValueError):
        return 10 ** 6


def main():
    if not KEY:
        print("allvideos: no YOUTUBE_API_KEY yet, skipping")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    sp, vp = OUT / "_state.json", OUT / "_views.json"
    state = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    vstate = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {}
    today = date.today().isoformat()
    allp = profiles()
    names = {p[0] for p in allp}
    # Removed artists / outlets / churches: delete their stored lists so nothing is pulled or shown again
    gone = 0
    for f in OUT.glob("[ao]-*.json"):
        if f.stem not in names:
            f.unlink(); gone += 1
    state = {k: v for k, v in state.items() if k in names}
    vstate = {k: v for k, v in vstate.items() if k in names}
    done = {"creators": 0, "churches": 0, "media": 0, "artists": 0}
    nvid, nview = 0, 0

    vsp = ROOT / "data/video_skip.txt"  # videos taken off TORCH by hand: never stored again
    VSKIP = {l.split("#")[0].strip() for l in vsp.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()} if vsp.exists() else set()

    def save(name, vids):
        vids = [x for x in vids if x["id"] not in VSKIP]
        (OUT / f"{name}.json").write_text(json.dumps(vids, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    def full(todo):
        nonlocal nvid
        def one(p):
            if used >= BUDGET or dead:
                return p, None
            return p, channel(p[1])
        with ThreadPoolExecutor(4) as ex:
            for (name, cid, grp), vids in ex.map(one, todo):
                if vids is None:
                    continue
                save(name, vids)
                state[name] = today
                vstate[name] = {"songs": today}
                done[grp] += 1
                nvid += len(vids)

    def refresh():
        """Every artist song's views, every day (Philip, Dec 21: so the daily chart misses nothing). Ids from all
        artists are packed 50 to a call, so this costs about one unit per 50 songs."""
        nonlocal nview
        todo = []
        for name, cid, grp in allp:
            f = OUT / f"{name}.json"
            if grp == "artists" and name in state and f.exists() and (vstate.get(name) or {}).get("songs") != today:
                todo.append(((vstate.get(name) or {}).get("songs", ""), name, f))
        todo.sort()
        lists, queue = {}, []
        for _, name, f in todo:
            vids = json.loads(f.read_text(encoding="utf-8"))
            lists[name] = vids
            queue += [(name, x["id"]) for x in vids if songlike(x)]
        got, asked = {}, set()
        for n in range(0, len(queue), 50):
            res = views([i for _, i in queue[n:n + 50]])
            if res is None:
                queue = queue[:n]
                break
            got.update(res[0]); asked |= res[1]
        finished = {nm for nm, _ in queue}
        if queue:  # the last artist in the queue may be only part done; it goes first again tomorrow
            last = queue[-1][0]
            if any(i not in asked for nm, i in queue if nm == last):
                finished.discard(last)
        for name in finished:
            # deleted or made private on YouTube: no longer returned, so it leaves the stored list
            vids = [x for x in lists[name] if x["id"] not in asked or x["id"] in got]
            for x in vids:
                if x["id"] in got:
                    x["v"] = got[x["id"]]
            save(name, vids)
            vstate.setdefault(name, {})["songs"] = today
        nview += len(got)

    # 1. today's song views (all songs), 2. profiles never pulled, 3. channel lists that are due
    refresh()
    full([p for p in allp if p[0] not in state])
    due = [p for p in allp if p[0] in state and days_since(state[p[0]], today) >= FULL_DAYS[p[2]]]
    due.sort(key=lambda p: state.get(p[0], ""))
    full(due)
    import ytapi
    mk = ytapi.note_kids(KIDS)
    print(f"allvideos: {len(mk)} videos marked Made for Kids (never embedded on TORCH)")
    sp.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
    vp.write_text(json.dumps(vstate, separators=(",", ":")), encoding="utf-8")
    left = sum(1 for p in allp if p[0] not in state)
    print(f"allvideos: {gone} removed profiles deleted; song views refreshed for {nview} videos; full lists pulled for "
          f"{done['creators']} creators, {done['churches']} churches, {done['media']} media, {done['artists']} artists "
          f"({nvid} videos); {used} quota units; {left} of {len(allp)} profiles not pulled yet")


if __name__ == "__main__":
    main()
