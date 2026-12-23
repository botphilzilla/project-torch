"""Catalog songs: every artist's older songs count on the charts too, not only the newest uploads.

The nightly snapshot (fetch.py) reads YouTube's public feeds, which list only a channel's 15 newest and
15 most popular uploads. This adds every other song with at least MINV views, taken from the full video
lists on the videos branch (allvideos.py), with today's view count from the YouTube Data API
(videos.list costs 1 quota unit per 50 videos). The songs are added to today's snapshot, so build.py
ranks them by the views they gain, exactly like new songs.

Needs YOUTUBE_API_KEY and site/videos (the workflow fetches the videos branch first).
"""
import csv, json, os, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
MINV = 100_000
BUDGET = 1500  # quota units (x50 videos)


def stats(ids):
    q = urllib.parse.urlencode({"part": "statistics", "id": ",".join(ids), "key": KEY})
    for _ in range(3):
        try:
            j = json.loads(urllib.request.urlopen("https://www.googleapis.com/youtube/v3/videos?" + q, timeout=30).read())
            return {x["id"]: int(x.get("statistics", {}).get("viewCount", 0) or 0) for x in j.get("items", [])}
        except Exception as e:
            err = e
    print("catalog: lookup failed:", err)
    return {}


def main():
    if not KEY:
        print("catalog: no YOUTUBE_API_KEY, skipped")
        return
    snaps = sorted((ROOT / "data/snapshots").glob("*.json"))
    if not snaps or snaps[-1].stem != date.today().isoformat():
        print("catalog: no snapshot from today, skipped")
        return
    path = snaps[-1]
    snap = json.loads(path.read_text(encoding="utf-8"))
    keys = [r["key"] for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")) if r.get("channel_id")]
    have = {v["id"] for vids in snap["artists"].values() for v in vids}
    want = []  # (key, video)
    for k in keys:
        f = ROOT / f"site/videos/a-{k}.json"
        if not f.exists() or k not in snap["artists"]:
            continue
        try:
            vids = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for v in vids:
            if v.get("id") and v["id"] not in have and (v.get("v") or 0) >= MINV and (v.get("d") or 999) > 60:
                want.append((k, v))
                have.add(v["id"])
    want.sort(key=lambda x: -(x[1].get("v") or 0))
    if snap.get("views_pending"):
        # API snapshot (RSS paused): "fetch.py --views" fills today's views after allvideos.py has refreshed them,
        # so no quota is spent here; songs YouTube no longer returns are dropped there.
        for k, v in want:
            snap["artists"][k].append({"id": v["id"], "t": v.get("t", ""), "p": v.get("p", ""), "v": v.get("v") or 0, "sh": False, "cat": 1})
        path.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"catalog: {len(want)} older songs added to {path.name} (views filled in later, 0 quota units)")
        return
    want = want[:BUDGET * 50]
    chunks = [want[i:i + 50] for i in range(0, len(want), 50)]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda c: stats([v["id"] for _, v in c]), chunks))
    n = 0
    for c, got in zip(chunks, res):
        for k, v in c:
            if v["id"] in got:  # gone or private videos are left out
                snap["artists"][k].append({"id": v["id"], "t": v.get("t", ""), "p": v.get("p", ""), "v": got[v["id"]], "sh": False, "cat": 1})
                n += 1
    path.write_text(json.dumps(snap, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"catalog: {n} older songs added to {path.name} ({len(chunks)} quota units)")


if __name__ == "__main__":
    main()
