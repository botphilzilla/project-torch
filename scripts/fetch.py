"""Take a snapshot of every tracked artist's latest YouTube uploads and their view counts.

Uses YouTube's public channel feeds (no API key). Writes data/snapshots/YYYY-MM-DD.json.
"""
import csv, html, json, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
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


if __name__ == "__main__":
    main()
