"""Finds artist-hosted and Christian talk shows for a person to check (Philip, Dec 22). Nothing goes live from here.

  data/podcast_queue.json   one row per find. Set "status" to "yes" once it is in data/podcasts_curated.json, or "no" to
                            never see it again; the script never changes a status and never re-adds a "no".

Three sources, cheapest first:
  1. TORCH's own video lists: artists who keep posting long talk videos on their channel. No API calls.
  2. Podcast Index: feeds whose author is a TORCH artist. Free; goes through the artists a part at a time.
  3. YouTube search (100 quota units each, at most SEARCHES a run): rotates hip-hop, worship, Latin and Afrogospel.
"""
import csv
import json
import os
import re
import time
from datetime import date, timedelta
from pathlib import Path

import podcast_shows as PS
import podcasts as PI

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "data/podcast_queue.json"
SEARCHES = int(os.environ.get("PODCAST_SEARCHES", "2"))
ARTISTS = int(os.environ.get("PODCAST_ARTISTS", "150"))
TALK = re.compile(r"podcast|episod|\bep\.? ?#?\d|\bs\d+ ?e\d+|interview|entrevista|convers|talk show|sits? down with", re.I)
MUSIC = re.compile(r"official (music )?video|lyric|letra|\balbum\b|visuali[sz]er|worship night|\blive (at|from|in)\b|\bservice\b|sermon|devotion", re.I)
QUERIES = [("Christian hip hop podcast hosted by rapper", "en", "CHH"), ("worship leader podcast hosted by artist", "en", "worship"),
           ("podcast cristiano de cantante cristiano", "es", "Latin"), ("afrogospel podcast hosted by gospel artist", "en", "Afrogospel"),
           ("Christian rap interview show", "en", "CHH"), ("gospel singer podcast conversations faith", "en", "gospel"),
           ("podcast música cristiana urbana entrevistas", "es", "Latin"), ("Nigeria gospel artist talk show faith culture", "en", "Afrogospel")]


def main():
    q = PS.load(QUEUE, {"about": "Shows to check by hand. status: new | yes (added to podcasts_curated.json) | no (never again).", "turn": 0, "at": 0, "l": []})
    cur = PS.load(ROOT / "data/podcasts_curated.json", {}).get("shows", [])
    known = {s.get("youtube_channel_id") for s in cur} | {str(s.get("podcast_index_id")) for s in cur} | {x["id"] for x in q["l"]}
    skip = (ROOT / "data/outlet_skip.txt").read_text(encoding="utf-8").split() if (ROOT / "data/outlet_skip.txt").exists() else []
    known |= set(skip)
    today, n0 = date.today(), len(q["l"])

    def add(i, **x):
        if i and i not in known:
            known.add(i)
            q["l"].append({"id": i, "status": "new", "found": today.isoformat(), **x})

    A = [a for a in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")) if a.get("hub") != "1"]
    cut = (today - timedelta(days=180)).isoformat()
    for a in A:
        v = PS.load(ROOT / f"site/videos/a-{a['key']}.json", []) if a["channel_id"] else []
        t = [x for x in v if x["p"] >= cut and x["d"] >= 900 and TALK.search(x["t"]) and not MUSIC.search(x["t"])]
        if len(t) >= 4:
            add(a["channel_id"], lane="artist_hosted", artist=a["key"], name=a["artist"], genre=a["genre"], source="own video lists",
                why=f"{len(t)} long talk videos in 6 months", sample=[x["t"] for x in t[:3]], url="https://www.youtube.com/channel/" + a["channel_id"])

    if PI.KEY and PI.SECRET:
        old = time.time() - 180 * 86400
        for a in [A[(q["at"] + i) % len(A)] for i in range(min(ARTISTS, len(A)))]:
            me = PS.norm(a["artist"])
            if len(me) < 6:  # short names match too many other people
                continue
            for f in PI.api("search/byterm", q=a["artist"], max=8).get("feeds") or []:
                if PS.norm(f.get("author")) == me and (f.get("newestItemPublishTime") or f.get("newestItemPubdate") or 0) > old and (f.get("episodeCount") or 0) >= 4 and not f.get("dead"):
                    add(str(f["id"]), lane="artist_hosted", artist=a["key"], name=f["title"], genre=a["genre"], source="Podcast Index",
                        why="the feed's author has this artist's name; check it is the same person", url=f"https://podcastindex.org/podcast/{f['id']}", rss=f.get("url"))
            time.sleep(.25)
        q["at"] = (q["at"] + ARTISTS) % len(A)

    byc = {a["channel_id"]: a["key"] for a in A if a["channel_id"]}
    for _ in range(SEARCHES if PS.KEY else 0):
        term, lang, lane = QUERIES[q["turn"] % len(QUERIES)]
        r = PS.yt("search", part="snippet", q=term, type="channel", maxResults=25, relevanceLanguage=lang)
        if r is None:
            break
        q["turn"] += 1
        ids = [i["id"]["channelId"] for i in r.get("items", [])]
        for i in (PS.yt("channels", part="snippet,statistics", id=",".join(ids), maxResults=50) or {}).get("items", []) if ids else []:
            sn, n = i["snippet"], int(i["statistics"].get("videoCount", 0))
            if n >= 10 and re.search(r"podcast|interview|entrevista|talk|convers", sn["title"] + " " + sn.get("description", ""), re.I) and re.search(r"christ|cristian|gospel|faith|\bfe\b|jesus|jesús|worship|god|dios", sn["title"] + " " + sn.get("description", ""), re.I):
                add(i["id"], lane="artist_hosted" if i["id"] in byc else "video_interview", artist=byc.get(i["id"], ""), name=sn["title"], genre=lane, source="YouTube search",
                    why=term, sample=[sn.get("description", "")[:160]], url="https://www.youtube.com/channel/" + i["id"])
    PS.dump(QUEUE, q, indent=1)
    print(f"  podcast queue: {len(q['l']) - n0} new, {sum(1 for x in q['l'] if x['status'] == 'new')} waiting for a person")


if __name__ == "__main__":
    main()
