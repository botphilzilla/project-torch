"""Find each artist's YouTube "Artist - Topic" channel, so YouTube Music plays count on TORCH.

YouTube Music streams land as views on the auto-generated "Topic" art tracks. fetch.py reads these channels' feeds
next to the artist's own channel, and build.py merges a Topic track with the artist's own upload of the same song
(same artist + same song title = one chart entry, views summed), so nothing is counted twice.

A Topic channel is accepted only when its name is exactly "<artist> - Topic" AND at least one of its tracks matches a
song title from the artist's own channel, so a namesake's Topic channel is never added.
Results: data/topics.csv (key,topic_id,checked). topic_id "-" = none found (checked again after 60 days).
Fix by hand: put the right Topic channel ID in topic_id (or "-" to block).
"""
import csv, json, os, re, sys, time, urllib.parse
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import get, yt_channels  # noqa: E402
from build import core  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/topics.csv"
BUDGET = int(os.environ.get("TOPICS_BUDGET", "250"))
MAX_SECONDS = int(os.environ.get("TOPICS_SECONDS", "600"))
RETRY_DAYS = 60


def nrm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def topic_titles(cid):
    x = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    if not x:
        return []
    return [re.sub(r"&amp;", "&", t) for t in re.findall(r"<entry>.*?<title>([^<]*)</title>", x, re.S)]


def main():
    import ytpause
    if ytpause.RSS:  # this lookup only works through RSS feeds
        return ytpause.note("topic channel lookup")
    arts = [r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")) if r["channel_id"] and not r.get("hub")]
    old = {r["key"]: r for r in csv.DictReader(open(OUT, encoding="utf-8"))} if OUT.exists() else {}
    snaps = sorted((ROOT / "data/snapshots").glob("*.json"))
    latest = json.loads(snaps[-1].read_text(encoding="utf-8"))["artists"] if snaps else {}
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8")) if (ROOT / "site/data.json").exists() else {}
    charting = {x["k"] for l in (D.get("artists") or {}).values() for x in l}
    cutoff = (date.today() - timedelta(days=RETRY_DAYS)).isoformat()
    todo = [a for a in arts if a["key"] not in old or (old[a["key"]]["topic_id"] == "-" and old[a["key"]].get("checked", "") < cutoff and not old[a["key"]].get("hand"))]
    todo.sort(key=lambda a: (a["key"] not in charting, a["key"] in old))
    t0, tried, found = time.time(), 0, 0
    for a in todo:
        if tried >= BUDGET or time.time() - t0 > MAX_SECONDS:
            break
        own = {core({"a": a["artist"], "t": v["t"]}) for v in latest.get(a["key"], [])}
        own.discard("")
        if not own:
            continue  # no uploads to verify against yet
        res = yt_channels(a["artist"] + " - Topic")
        tried += 1
        if res is None:
            print("topics: YouTube search unavailable, stopping")
            break
        want = nrm(a["artist"]) + "topic"
        tid = "-"
        for cid, title, _ in res:
            if nrm(title) == want and cid != a["channel_id"]:
                ts = topic_titles(cid)
                if any(core({"a": a["artist"], "t": t}) in own for t in ts):
                    tid = cid
                break
        old[a["key"]] = {"key": a["key"], "topic_id": tid, "checked": date.today().isoformat(), "hand": ""}
        found += tid != "-"
        time.sleep(0.8)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["key", "topic_id", "checked", "hand"])
        w.writeheader()
        for k in sorted(old):
            w.writerow({c: old[k].get(c, "") for c in ["key", "topic_id", "checked", "hand"]})
    have = sum(1 for r in old.values() if r["topic_id"] not in ("-", ""))
    print(f"topics: checked {tried}, found {found} new Topic channels; {have} artists have one; {len(todo) - tried} left to check")


if __name__ == "__main__":
    main()
