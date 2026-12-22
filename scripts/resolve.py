"""Fill in the channel_id for artists added by YouTube link (@handle or /c/ or /user/ URL)."""
import csv, re, time, urllib.request
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "data/artists.csv"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36", "Accept-Language": "en"}
rows = list(csv.DictReader(open(P, encoding="utf-8")))
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ytapi  # noqa: E402
API = ytapi.Client(200)
done = 0
for r in rows:
    url = r.get("channel_url", "")
    if r["channel_id"] or "youtube.com/" not in url:
        continue
    m = re.search(r"/channel/(UC[\w-]{22})", url)
    if m:
        r["channel_id"] = m.group(1)
        done += 1
        continue
    import ytpause
    if ytpause.PAGES:  # youtube.com pages paused: ask the Data API (channels.list, 1 unit)
        import ytapi
        got = ytapi.channel_lookup(API, url) if ytapi.KEY else None
        if got:
            r["channel_id"] = got[0]
            done += 1
        continue
    for a in range(2):
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")
            m = re.search(r'"externalId":"(UC[\w-]{22})"', h) or re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', h)
            if m:
                r["channel_id"] = m.group(1)
                done += 1
            break
        except Exception:
            time.sleep(3)
w = csv.DictWriter(open(P, "w", encoding="utf-8", newline=""), fieldnames=list(rows[0].keys()), lineterminator="\n")
w.writeheader()
w.writerows(rows)
print(f"resolve: {done} channel ids filled in")
