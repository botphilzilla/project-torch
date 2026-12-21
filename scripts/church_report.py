"""Add churches and their songs from a setlist report (Philip's Gemini report, Dec 20 2026: data/church_report.csv).

data/church_report.csv  key,name,city,state,denomination,video,start,title
  one row per song sung (title + YouTube video + start second), or a row with no title for a church only.
Every video is checked with the YouTube API first, so a made-up or wrong link from a report is dropped:
- a church TORCH doesn't have yet is added to data/outlets.csv (section churches) with the channel that posted its
  video, plus a data/church_info.csv row (denomination, city). A channel TORCH already tracks is not added twice.
- the songs go to data/church_report_setlists.json, which church_songs.py adds to the Sung in Church chart.
- data/church_report_status.json lists what could not be checked (no video, or the video doesn't exist),
  so Philip can send the right links.
Needs YOUTUBE_API_KEY. Safe to run every night: checked videos are cached.
"""
import csv, json, os, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data/church_report.csv"
OUTLETS = ROOT / "data/outlets.csv"
INFO = ROOT / "data/church_info.csv"
SETS = ROOT / "data/church_report_setlists.json"
STATUS = ROOT / "data/church_report_status.json"
CACHE = ROOT / "data/church_report_videos.json"
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()


def videos(ids, cache):
    todo = [v for v in ids if v and v not in cache]
    for i in range(0, len(todo), 50):
        q = urllib.parse.urlencode({"part": "snippet", "id": ",".join(todo[i:i + 50]), "key": KEY})
        try:
            j = json.loads(urllib.request.urlopen("https://www.googleapis.com/youtube/v3/videos?" + q, timeout=30).read())
        except Exception as e:
            print("church report: YouTube lookup failed:", e)
            return
        got = {x["id"]: x["snippet"] for x in j.get("items", [])}
        for v in todo[i:i + 50]:
            s = got.get(v)
            cache[v] = {"ch": s["channelId"], "p": s["publishedAt"][:10], "t": s["title"][:200]} if s else {}


def main():
    if not REPORT.exists():
        return
    rows = list(csv.DictReader(REPORT.open(encoding="utf-8")))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if KEY:
        videos(sorted({r["video"] for r in rows}), cache)
        CACHE.write_text(json.dumps(cache, indent=0, sort_keys=True), encoding="utf-8")
    elif not cache:
        print("church report: no YOUTUBE_API_KEY, skipped")
        return
    with OUTLETS.open(encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols, outl = rd.fieldnames, list(rd)
    have = {r["key"]: r for r in outl}
    by_channel = {r["youtube"]: r["key"] for r in outl if r.get("youtube")}
    with INFO.open(encoding="utf-8") as f:
        rd = csv.DictReader(f)
        icols, info = rd.fieldnames, list(rd)
    ihave = {r["key"] for r in info}
    churches = defaultdict(list)
    for r in rows:
        churches[r["key"]].append(r)
    added, alias, missing = [], {}, []
    skp = ROOT / "data/outlet_skip.txt"
    SKIP = {l.strip() for l in skp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if skp.exists() else set()
    for k, rs in churches.items():
        ok = [cache.get(r["video"]) for r in rs if cache.get(r["video"])]
        if k in SKIP or any(o.get("ch") in SKIP for o in ok):
            continue  # Philip removed this church (data/outlet_skip.txt)
        if k in have:
            continue
        if not ok:
            missing.append({"key": k, "name": rs[0]["name"], "city": rs[0]["city"], "state": rs[0]["state"],
                            "why": "no video link" if not any(r["video"] for r in rs) else "video not found on YouTube"})
            continue
        ch = ok[0]["ch"]
        if ch in by_channel:
            alias[k] = by_channel[ch]
            continue
        r0 = rs[0]
        where = ", ".join(x for x in [r0["city"].strip(), r0["state"].strip()] if x)
        row = {c: "" for c in cols}
        row.update({"key": k, "name": r0["name"], "category": "North America", "country": "United States",
                    "youtube": ch, "section": "churches",
                    "bio": (f"{r0['denomination']} church" if r0["denomination"] else "Church") + (f" in {where}." if where else ".")})
        outl.append(row)
        have[k] = row
        by_channel[ch] = k
        added.append(k)
        if k not in ihave:
            ir = {c: "" for c in icols}
            ir.update({"key": k, "address": (where + ", United States") if where else "United States",
                       "denomination": r0["denomination"]})
            info.append(ir)
    if added:
        with OUTLETS.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(outl)
        with INFO.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=icols)
            w.writeheader()
            w.writerows(info)
    sets, bad = {}, []
    for r in rows:
        if not r["title"].strip():
            continue
        v = cache.get(r["video"])
        if not v:
            bad.append(r["name"] + ": " + r["title"])
            continue
        k = alias.get(r["key"], r["key"])
        if k not in have:
            continue
        e = sets.setdefault(r["video"], {"k": k, "p": v["p"], "t": v["t"], "s": []})
        st = int(r["start"]) if (r["start"] or "").strip().isdigit() else None
        e["s"].append([r["title"].strip(), "", "", st])
    SETS.write_text(json.dumps(sets, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    STATUS.write_text(json.dumps({"added": added, "same_channel_as": alias, "missing": missing,
                                  "songs_dropped": bad}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"church report: {len(added)} churches added, {sum(len(e['s']) for e in sets.values())} songs from "
          f"{len(sets)} videos, {len(missing)} churches need a link, {len(bad)} songs dropped")


if __name__ == "__main__":
    main()
