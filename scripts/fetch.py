"""Take a snapshot of every tracked artist's latest YouTube uploads and their view counts.

Uses YouTube's public channel feeds (no API key). Writes data/snapshots/YYYY-MM-DD.json.
"""
import csv, html, json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0"}


def feed(row):
    cid = row["channel_id"]
    if not cid:
        return row["key"], None
    # The "UULF" playlist is the channel's long-form uploads only: no Shorts, no live streams.
    x = None
    for url in (f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{cid[2:]}",
                f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"):
        for attempt in range(3):
            try:
                x = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")
                break
            except Exception:
                x = None
                time.sleep(2 + attempt * 3)
        if x and "<entry>" in x:
            break
    if not x:
        return row["key"], None
    vids = []
    for e in x.split("<entry>")[1:]:
        g = lambda p: (re.search(p, e) or [None, None])[1]
        vids.append({
            "id": g(r"<yt:videoId>([^<]+)"),
            "t": html.unescape(g(r"<title>([^<]*)") or ""),
            "p": (g(r"<published>([^<]+)") or "")[:10],
            "v": int(g(r'views="(\d+)"') or 0),
            "sh": "/shorts/" in e,
        })
    return row["key"], vids


def main():
    rows = list(csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")))
    out = {}
    with ThreadPoolExecutor(6) as ex:
        for k, vids in ex.map(feed, rows):
            if vids:
                out[k] = vids
    day = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    path = ROOT / f"data/snapshots/{day}.json"
    path.write_text(json.dumps({"date": day, "artists": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{day}: {len(out)} channels, {sum(len(v) for v in out.values())} videos")


if __name__ == "__main__":
    main()
