"""Take a snapshot of every tracked artist's latest YouTube uploads and their view counts.

Uses YouTube's public channel feeds (no API key). Writes data/snapshots/YYYY-MM-DD.json.

While RSS reads are paused (data/youtube_pause.json, Philip Dec 22 2026) it uses the YouTube Data API instead
(api_main below): playlistItems for each channel's newest uploads, videos.list for new videos, and
"fetch.py --views" after allvideos.py fills in today's views.
"""
import csv, html, json, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0"}


GONE = set()  # feeds that answered 404 (no such playlist or channel): answered at once, without slow in-call retries


def get(url):
    for attempt in range(3):
        try:
            x = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read().decode("utf-8", "ignore")
            return x if "<entry>" in x else ""
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                GONE.add(url)
                return None
            time.sleep(2 + attempt * 3)
        except Exception:
            time.sleep(2 + attempt * 3)
    return None


def parse(x, pop=False):
    vids = []
    for e in x.split("<entry>")[1:]:
        g = lambda p: (re.search(p, e) or [None, None])[1]
        v = {"id": g(r"<yt:videoId>([^<]+)"), "t": html.unescape(g(r"<title>([^<]*)") or ""),
             "p": (g(r"<published>([^<]+)") or "")[:10], "v": int(g(r'views="(\d+)"') or 0), "sh": "/shorts/" in e}
        if pop:
            v["pop"] = 1
        vids.append(v)
    return vids


def feed(row):
    """Latest 15 long-form uploads (no Shorts or live streams), the channel's 15 most popular uploads and its latest 15 Shorts,
    so an artist's biggest songs still count when their newest uploads are podcasts or devotionals."""
    cid = row["channel_id"]
    if not cid:
        return row["key"], None
    base = "https://www.youtube.com/feeds/videos.xml?"
    x = get(base + f"playlist_id=UULF{cid[2:]}") or get(base + f"channel_id={cid}")
    if not x:
        return row["key"], None
    vids = parse(x)
    seen = {v["id"] for v in vids}
    pop = get(base + f"playlist_id=UULP{cid[2:]}")
    if pop:
        vids += [v for v in parse(pop, True) if v["id"] not in seen]
        seen = {v["id"] for v in vids}
    # The latest 15 Shorts, for the Shorts chart (kept out of the song charts).
    sh = get(base + f"playlist_id=UUSH{cid[2:]}")
    if sh:
        for v in parse(sh):
            if v["id"] not in seen:
                v["sh"] = True
                vids.append(v)
    # YouTube Music plays: the artist's auto-generated "Artist - Topic" channel (data/topics.csv, found by topics.py).
    # Its art tracks are marked tp; build.py merges them with the artist's own upload of the same song.
    tid = TOPICS.get(row["key"])
    if tid:
        for url in (base + f"channel_id={tid}", base + f"playlist_id=UULP{tid[2:]}"):
            tx = get(url)
            for v in parse(tx) if tx else []:
                if v["id"] not in seen and not v["sh"]:
                    v["tp"] = 1
                    vids.append(v)
                    seen.add(v["id"])
    return row["key"], vids


TOPICS = {}


def main():
    import ytpause
    if ytpause.RSS:
        return api_main()
    if "--views" in sys.argv:  # only needed while RSS is paused
        return
    tp = ROOT / "data/topics.csv"
    if tp.exists():
        TOPICS.update({r["key"]: r["topic_id"] for r in csv.DictReader(open(tp, encoding="utf-8")) if r["topic_id"].startswith("UC")})
    rows = list(csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")))
    out = {}
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        for k, vids in ex.map(feed, rows):
            if vids:
                out[k] = vids
    # YouTube's feeds fail now and then under load: try the misses again, slower.
    for wait, workers in ((20, 3), (60, 2)):
        miss = [r for r in rows if r["channel_id"] and r["key"] not in out]
        if not miss or time.time() - t0 > 25 * 60:
            break
        time.sleep(wait)
        with ThreadPoolExecutor(workers) as ex:
            for k, vids in ex.map(feed, miss):
                if vids:
                    out[k] = vids
        print(f"retry: {len(miss)} channels tried again, {sum(1 for r in miss if r['key'] in out)} recovered")
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    path = ROOT / f"data/snapshots/{day}.json"
    path.write_text(json.dumps({"date": day, "artists": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dead = sorted(r["key"] for r in rows if r["channel_id"] and r["key"] not in out and "https://www.youtube.com/feeds/videos.xml?channel_id=" + r["channel_id"] in GONE)
    if dead:
        print(f"{len(dead)} channel IDs do not exist on YouTube: {', '.join(dead[:40])}")
    print(f"{day}: {len(out)} channels, {sum(len(v) for v in out.values())} videos")


# ---------------------------------------------------------------------------------------------------------------
# YouTube Data API version (RSS paused). Quota per day, about: one playlistItems call for each channel that uploaded
# in the last 120 days, a third of the quiet ones, a seventh of all channels for their popular and Shorts lists,
# one videos.list call per 50 new videos, then "--views" for videos allvideos.py did not refresh today.
import hashlib, os  # noqa: E402

ACTIVE_DAYS = 120


def _rot(key, n, day):
    return int(hashlib.md5(key.encode()).hexdigest(), 16) % n == date.fromisoformat(day).toordinal() % n


def _prev(day):
    for f in sorted((ROOT / "data/snapshots").glob("*.json"), reverse=True):
        if f.stem < day:
            try:
                return json.loads(f.read_text(encoding="utf-8")).get("artists", {})
            except ValueError:
                continue
    return {}


def _vid(item, **flags):
    sn, stt = item.get("snippet", {}), item.get("statistics", {})
    v = {"id": item["id"], "t": sn.get("title", ""), "p": sn.get("publishedAt", "")[:10], "v": int(stt.get("viewCount", 0) or 0), "sh": False}
    v.update({k: x for k, x in flags.items() if x})
    return v


def api_main():
    import ytapi
    day = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "--views" else date.today().isoformat()
    if "--views" in sys.argv:
        return api_views(day)
    if not ytapi.KEY:
        print("fetch: RSS paused and no YOUTUBE_API_KEY, keeping yesterday's lists")
    budget = int(os.environ.get("FETCH_BUDGET", "3000"))
    from zoneinfo import ZoneInfo
    from datetime import datetime
    if datetime.now(ZoneInfo("America/Los_Angeles")).weekday() == 6:
        budget = budget * 3 // 4  # Sunday (quota day = Pacific time): church LIVE checks use more, so the quiet channels wait
    C = ytapi.Client(budget)
    gp = ROOT / "data/yt_gone.json"  # channels with no uploads playlist: looked at again after a week
    try:
        gone_old = json.loads(gp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        gone_old = {}
    wk = (date.fromisoformat(day) - timedelta(days=7)).isoformat()
    rows = [r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")) if r["channel_id"]]
    prev = _prev(day)
    cut = (date.fromisoformat(day) - timedelta(days=ACTIVE_DAYS)).isoformat()
    def active(k):
        return any(v.get("p", "") >= cut and not v.get("pop") for v in prev.get(k, []))
    plan = []
    for r in rows:
        k = r["key"]
        lf = (k not in prev and gone_old.get(k, "") < wk) or active(k) or _rot(k, 3, day)
        more = _rot(k, 7, day)
        plan.append((0 if k not in prev else 1 if active(k) else 2, k, r["channel_id"], lf, more))
    plan.sort()
    lists, gone = {}, []
    def one(p):
        _, k, cid, lf, more = p
        got = {}
        if lf:
            ids = C.uploads(cid, "UULF")
            if ids == []:
                ids = C.uploads(cid, "UU")
                if ids == []:
                    gone.append(k)
            got["lf"] = ids
        if more:
            got["pop"] = C.uploads(cid, "UULP")
            got["sh"] = C.uploads(cid, "UUSH")
        return k, got
    total = C.budget
    C.budget = max(0, total - 300)  # keep 300 units for videos.list on the new videos
    with ThreadPoolExecutor(8) as ex:
        for k, got in ex.map(one, plan):
            lists[k] = got
    C.budget = total
    known = {v["id"]: v for vids in prev.values() for v in vids}
    new = [i for got in lists.values() for ids in got.values() if ids for i in ids if i not in known]
    info, _ = C.videos(new)
    ytapi.note_kids(info.values())
    out = {}
    for _, k, cid, lf, more in plan:
        old, got = prev.get(k, []), lists.get(k, {})
        def take(ids, **fl):
            res = []
            for i in ids:
                if i in info:
                    res.append(_vid(info[i], **fl))
                elif i in known:
                    res.append({**known[i], **{f: x for f, x in fl.items() if x}})
            return res
        oldlf = [v for v in old if not v.get("pop") and not v.get("sh")]
        lfv = take(got["lf"]) if got.get("lf") is not None else oldlf
        if got.get("lf") and len(lfv) < len(got["lf"]):  # some new videos had no details (budget): keep the old list too
            lfv += oldlf
        popv = take(got["pop"], pop=1) if got.get("pop") is not None else [v for v in old if v.get("pop")]
        shv = take(got["sh"], sh=True) if got.get("sh") is not None else [v for v in old if v.get("sh")]
        vids, seen = [], set()
        for v in lfv + popv + shv:
            if v["id"] not in seen:
                seen.add(v["id"]); vids.append(v)
        if vids:
            out[k] = vids
    gone_old = {k: d for k, d in gone_old.items() if k not in out and d >= (date.fromisoformat(day) - timedelta(days=60)).isoformat()}
    gone_old.update({k: day for k in gone})
    gp.write_text(json.dumps(gone_old, sort_keys=True, indent=0), encoding="utf-8")
    path = ROOT / f"data/snapshots/{day}.json"
    path.write_text(json.dumps({"date": day, "artists": out, "views_pending": True}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    listed = sum(1 for g in lists.values() if g)
    if gone:
        print(f"{len(gone)} channels have no uploads playlist on YouTube: {', '.join(sorted(gone)[:40])}")
    print(f"{day}: {len(out)} channels ({listed} listed today through the API), {sum(len(v) for v in out.values())} videos, "
          f"{len(new)} new; {C.used} quota units (views are filled in after allvideos.py with fetch.py --views)")


def api_views(day):
    """Today's views for every video in today's snapshot: from allvideos.py's lists when it refreshed them today,
    otherwise videos.list (Shorts and popular uploads older than 90 days keep their last count)."""
    import ytapi
    path = ROOT / f"data/snapshots/{day}.json"
    if not path.exists():
        print("fetch --views: no snapshot today")
        return
    snap = json.loads(path.read_text(encoding="utf-8"))
    vd = ROOT / "site/videos"
    try:
        vstate = json.loads((vd / "_views.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        vstate = {}
    try:
        pulled = json.loads((vd / "_state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pulled = {}
    from allvideos import songlike  # the songs allvideos.py refreshes every day
    fresh = {}
    for k in snap["artists"]:
        f = vd / f"a-{k}.json"
        if (vstate.get(f"a-{k}") or {}).get("songs") == day and f.exists():
            whole = pulled.get(f"a-{k}") == day  # the whole list was pulled today: every count is new
            try:
                fresh.update({x["id"]: x.get("v") for x in json.loads(f.read_text(encoding="utf-8")) if whole or songlike(x)})
            except ValueError:
                pass
    old = (date.fromisoformat(day) - timedelta(days=90)).isoformat()
    need = [v["id"] for vids in snap["artists"].values() for v in vids if v["id"] not in fresh and not ((v.get("sh") or v.get("pop")) and v.get("p", "") < old)]
    C = ytapi.Client(int(os.environ.get("VIEWS_BUDGET", "900")))
    info, ok = C.videos(need, part="statistics,status")
    ytapi.note_kids(info.values())
    n_fresh = n_api = n_gone = 0
    for k, vids in list(snap["artists"].items()):
        if ok:  # every batch answered: videos YouTube no longer returns are deleted or private, so they leave
            keep = [v for v in vids if fresh.get(v["id"]) is not None or v["id"] in info or v["id"] not in need]
            n_gone += len(vids) - len(keep)
            snap["artists"][k] = vids = keep
        for v in vids:
            if fresh.get(v["id"]) is not None:
                v["v"] = fresh[v["id"]]; n_fresh += 1
            elif v["id"] in info:
                v["v"] = int(info[v["id"]].get("statistics", {}).get("viewCount", v.get("v", 0)) or 0); n_api += 1
    snap.pop("views_pending", None)
    path.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"fetch --views {day}: {n_fresh} from allvideos, {n_api} from videos.list, {len(need) - n_api - n_gone} kept their last count, {n_gone} gone from YouTube; "
          f"{C.used} quota units{'' if ok else ' (budget reached)'}")


if __name__ == "__main__":
    main()
