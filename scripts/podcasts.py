"""Christian podcast chart from Podcast Index (Philip, Dec 21). Free API, needs a key + secret:
GitHub secrets PODCASTINDEX_KEY and PODCASTINDEX_SECRET (sign up free at api.podcastindex.org). Skips until then.

  - Shows: Podcast Index "trending" feeds in the Christianity category (up to 1,000), ranked by
    Podcast Index's trend score (recent listening and new episodes across podcast apps).
  - A show's audio feed and its video feed count as ONE show (same title once "video" words are removed, same
    author): the chart row links both, so listeners pick audio or video.
  - Links: the show's own feed/site, Apple Podcasts (iTunes id) and Podcast Index. Episodes are never copied.
  -> site/podcasts.json {"asof", "l": [{t, au, im, sc, lang, ep, au_url, vid_url, ap, pi, lw, pk, wk}]}
  Chart history (for last week / peak / weeks) in data/podcast_history.json.
"""
import hashlib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEY, SECRET = os.environ.get("PODCASTINDEX_KEY", ""), os.environ.get("PODCASTINDEX_SECRET", "")
UA = "TorchCharts/1.0"
VIDEO = re.compile(r"\s*[\(\[\|\-–:]?\s*\b(?:video(?: podcast| version| edition)?|vodcast|on video|tv)\b\s*[\)\]]?\s*$", re.I)


def api(path, **q):
    now = str(int(time.time()))
    h = {"User-Agent": UA, "X-Auth-Key": KEY, "X-Auth-Date": now,
         "Authorization": hashlib.sha1((KEY + SECRET + now).encode()).hexdigest()}
    u = "https://api.podcastindex.org/api/1.0/" + path + "?" + urllib.parse.urlencode(q)
    for a in range(3):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=40).read())
        except Exception as e:
            print("  podcast index retry", a + 1, str(e)[:100])
            time.sleep(5 * (a + 1))
    return {}


def apple_gone(ids):
    """Apple Podcasts ids that Apple's free lookup no longer knows, so the page never links to a missing show.
    A batch without any answer proves nothing and drops nothing."""
    ids, gone = sorted({str(i) for i in ids if str(i).isdigit()}), set()
    for n in range(0, len(ids), 150):
        part = ids[n:n + 150]
        try:
            r = urllib.request.Request("https://itunes.apple.com/lookup?entity=podcast&id=" + ",".join(part), headers={"User-Agent": UA})
            got = {str(x.get("collectionId")) for x in json.loads(urllib.request.urlopen(r, timeout=30).read()).get("results", [])}
        except Exception as e:
            print("  apple lookup failed:", str(e)[:100])
            continue
        if len(got & set(part)) >= len(part) / 2:
            gone |= set(part) - got
        time.sleep(1)
    return gone


def name(t):
    return re.sub(r"[^a-z0-9]", "", VIDEO.sub("", t or "").lower())


def without_curated(rows):
    """Shows picked by hand (data/podcasts_curated.json) have their own place at the top of the page, so the open chart
    leaves them out, re-uploads under the same title included. Feeds that failed 3 days in a row are left out too."""
    def load(p, d):
        try:
            return json.loads((ROOT / p).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return d
    cur = [s for s in load("data/podcasts_curated.json", {}).get("shows", []) if s.get("active")]
    ids = {str(s["podcast_index_id"]) for s in cur if s.get("podcast_index_id")}
    urls = {s["rss_url"] for s in cur if s.get("rss_url")}
    apple = {str(s["itunes_id"]) for s in cur if s.get("itunes_id")}
    titles = {name(s["title"]): s["key"] for s in cur if len(name(s["title"])) >= 12}  # short titles are often shared by chance
    rev = load("data/podcast_review.json", {})
    gone = {i for i, o in rev.get("raw_feeds", {}).items() if o.get("days", 0) >= 3}
    out, dup = [], []
    for x in rows:
        if x["id"] in ids or x["au_url"] in urls or x.get("ap", "").rsplit("id", 1)[-1] in apple:
            dup.append({"id": x["id"], "t": x["t"], "au": x["au"], "why": "same feed as a curated show"})
        elif name(x["t"]) in titles:
            dup.append({"id": x["id"], "t": x["t"], "au": x["au"], "why": "same title as " + titles[name(x["t"])]})
        elif x["id"] not in gone:
            out.append(x)
    rev["duplicates"] = dup
    (ROOT / "data/podcast_review.json").write_text(json.dumps(rev, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  podcasts: {len(dup)} curated shows or copies left out of the open chart, {len(gone)} dead feeds hidden")
    return out


def main():
    if not KEY or not SECRET:
        print("  no PODCASTINDEX_KEY / PODCASTINDEX_SECRET yet; skipping the podcast chart")
        return
    feeds = {}
    for cat in ("Christianity",):
        for f in (api("podcasts/trending", max=1000, cat=cat, since=int(time.time()) - 30 * 86400).get("feeds") or []):
            feeds[f["id"]] = f
        time.sleep(1)
    groups = {}
    for f in feeds.values():
        cats = " ".join((f.get("categories") or {}).values()).lower()
        if "christianity" not in cats or re.search(r"islam|judaism|buddhism|hinduism", cats):  # Christian shows only
            continue
        g = groups.setdefault((name(f.get("title")), re.sub(r"[^a-z0-9]", "", (f.get("author") or "").lower())), [])
        g.append(f)
    rows = []
    for (n, au), fs in groups.items():
        if not n:
            continue
        fs.sort(key=lambda f: -(f.get("trendScore") or 0))
        main_f = next((f for f in fs if not VIDEO.search(f.get("title") or "")), fs[0])
        vid = next((f for f in fs if f is not main_f and VIDEO.search(f.get("title") or "")), None)
        x = {"t": VIDEO.sub("", main_f.get("title") or "").strip(), "au": main_f.get("author") or "", "im": main_f.get("artwork") or main_f.get("image") or "",
             "sc": max(f.get("trendScore") or 0 for f in fs), "lang": (main_f.get("language") or "")[:2].lower(),
             "ep": max(f.get("newestItemPublishTime") or 0 for f in fs), "au_url": main_f.get("url") or "", "pi": f"https://podcastindex.org/podcast/{main_f['id']}",
             "id": str(main_f["id"])}
        if main_f.get("itunesId"):
            x["ap"] = f"https://podcasts.apple.com/podcast/id{main_f['itunesId']}"
        if vid:
            x["vid_url"] = vid.get("url") or ""
            x["vpi"] = f"https://podcastindex.org/podcast/{vid['id']}"
        rows.append(x)
    rows.sort(key=lambda x: (-x["sc"], -x["ep"]))
    rows = without_curated(rows)[:500]
    gone = apple_gone(x["ap"].rsplit("id", 1)[-1] for x in rows if x.get("ap"))
    for x in rows:
        if x.get("ap", "").rsplit("id", 1)[-1] in gone:
            x.pop("ap")
    print(f"  podcasts: {len(gone)} missing Apple Podcasts pages not linked")
    hp = ROOT / "data/podcast_history.json"
    try:
        hist = json.loads(hp.read_text())
    except Exception:
        hist = {}
    today = date.today().isoformat()
    hist[today] = [x["id"] for x in rows[:100]]
    for t in sorted(hist)[:-120]:
        hist.pop(t)
    prev = [t for t in sorted(hist) if t <= (date.today() - timedelta(days=7)).isoformat()]
    last = hist[prev[-1]] if prev else []
    for x in rows[:100]:
        x["lw"] = last.index(x["id"]) + 1 if x["id"] in last else None
        ranks = [hist[t].index(x["id"]) + 1 for t in hist if x["id"] in hist[t]]
        x["pk"], x["wk"] = min(ranks), len(ranks)
    hp.write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")
    (ROOT / "site/podcasts.json").write_text(json.dumps({"asof": today, "l": rows}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  podcasts: {len(rows)} Christian shows ({sum(1 for x in rows if x.get('vid_url'))} with audio + video)")


if __name__ == "__main__":
    main()
