"""Curated shows for the Podcasts page (Philip, Dec 22): video first, artist podcasts, then audio. Free for everyone.

Reads data/podcasts_curated.json. Official sources only: YouTube Data API by channel and video id, Podcast Index by feed
id, or a show's own RSS feed when rss_url is set. No page scraping.

  site/pod/shows.json   shows + the newest 3 videos of each (first screen)
  site/pod/more.json    older videos, up to 20 a show, loaded on "Show more" or when a show is opened
  site/pod/audio.json   audio feeds with their newest episodes (played from the publisher's own file)
  data/podcast_cache.json   video facts already looked up, so a day costs about 40-90 quota units (1 per show for its
                            uploads list + 1 per 50 videos). YouTube facts are never kept more than 30 days unchecked.
  data/podcast_review.json  what a person should look at: dead or quiet feeds, audio mirrors, duplicates, artist names
                            seen in titles that are not linked because nobody confirmed them
"""
import csv
import html
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import podcasts as PI

ROOT = Path(__file__).resolve().parent.parent
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
OUT = ROOT / "site/pod"
CACHE, REVIEW = ROOT / "data/podcast_cache.json", ROOT / "data/podcast_review.json"
BUDGET, PER_SHOW, FIRST = 150, 20, 3
QUIET, KEEP_DAYS, HIDE_AFTER = 60, 30, 3
used, dead = 0, False


def load(p, d):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def dump(p, x, **k):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, ensure_ascii=False, **(k or {"separators": (",", ":")})), encoding="utf-8")


def yt(path, **q):
    """One YouTube Data API call (1 quota unit). None = no answer, so the caller keeps what it already has."""
    global used, dead
    if not KEY or dead or used >= BUDGET:
        return None
    used += 1
    try:
        with urllib.request.urlopen("https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode({**q, "key": KEY}), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        b = e.read()[:400].lower()
        if e.code == 403 and b"quota" in b:
            dead = True
            print("  youtube: daily quota used up, keeping yesterday's videos")
            return None
        return {"items": []} if e.code == 404 else None
    except Exception as e:
        print("  youtube", path, str(e)[:80])
        return None


def secs(iso):
    d, h, m, s = (int(x or 0) for x in (re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "") or re.match("()()()()", "")).groups())
    return d * 86400 + h * 3600 + m * 60 + s


def norm(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def days(d, today):
    try:
        return (today - date.fromisoformat(d[:10])).days
    except (TypeError, ValueError):
        return 9999


# ---- video ---------------------------------------------------------------------------------------------------

def wanted(s, v):
    """Is this upload an episode of the show? Shorts, clips, songs, private, blocked and unfinished live videos are not."""
    return (v.get("ok") and v["d"] >= s.get("min_sec", 480) and not re.search(r"#shorts?\b", v["t"], re.I)
            and not (s.get("include") and not re.search(s["include"], v["t"], re.I))
            and not (s.get("exclude") and re.search(s["exclude"], v["t"], re.I)))


def facts(ids, today):
    """{id: facts}, plus the ids YouTube really answered for (a deleted video is answered, but missing)."""
    got, asked = {}, set()
    for n in range(0, len(ids), 50):
        r = yt("videos", part="snippet,contentDetails,status", id=",".join(ids[n:n + 50]), maxResults=50)
        if r is None:
            break
        asked.update(ids[n:n + 50])
        import ytapi
        ytapi.note_kids(r.get("items", []))  # Made for Kids videos are never embedded on TORCH
        for v in r.get("items", []):
            sn, st = v["snippet"], v.get("status", {})
            got[v["id"]] = {"t": sn["title"], "p": sn["publishedAt"][:10], "d": secs(v["contentDetails"].get("duration")), "c": today,
                            "ok": int(st.get("privacyStatus") == "public" and st.get("embeddable", True) and sn.get("liveBroadcastContent", "none") == "none")}
    return got, asked


def videos(shows, cache, today, review):
    """{show key: [episodes, newest first]}; also fills in each show's channel picture."""
    chans, vids, lists = cache.setdefault("channels", {}), cache.setdefault("videos", {}), cache.setdefault("lists", {})
    iso = today.isoformat()
    ids = [s["youtube_channel_id"] for s in shows]
    for n in range(0, len(ids), 50):
        r = yt("channels", part="snippet,contentDetails", id=",".join(ids[n:n + 50]), maxResults=50)
        if r is None:
            continue
        found = {i["id"]: i for i in r.get("items", [])}
        for s in shows:
            i = found.get(s["youtube_channel_id"])
            if i:
                th = i["snippet"].get("thumbnails", {})
                chans[i["id"]] = {"n": i["snippet"]["title"], "im": (th.get("medium") or th.get("default") or {}).get("url", ""),
                                  "up": i["contentDetails"]["relatedPlaylists"]["uploads"], "c": iso}
            elif s["youtube_channel_id"] in ids[n:n + 50]:
                review["dead"].append({"show": s["key"], "what": "YouTube channel not found", "id": s["youtube_channel_id"]})
                chans.pop(s["youtube_channel_id"], None)
                lists.pop(s["key"], None)
    for s in shows:
        ch = chans.get(s["youtube_channel_id"])
        if not ch:
            continue
        new, tok = [], None
        for page in range(3):  # channels that also post songs or Shorts may need a second or third page
            r = yt("playlistItems", part="contentDetails", playlistId=ch["up"], maxResults=50, **({"pageToken": tok} if tok else {}))
            if r is None:
                new = None
                break
            pg = [i["contentDetails"]["videoId"] for i in r.get("items", [])]
            new += pg
            got, _ = facts([i for i in pg if i not in vids], iso)
            for v in got.values():
                if not v["ok"] or v["d"] < s.get("min_sec", 480):
                    v["t"] = ""  # never an episode: only remember that it was checked
            vids.update(got)
            tok = r.get("nextPageToken")
            if not tok or sum(1 for i in new if i in vids and wanted(s, vids[i])) >= 6:
                break
        if new is not None:
            old = [i for i in lists.get(s["key"], []) if i not in new]
            lists[s["key"]] = new + [i for i in old if i in vids and wanted(s, vids[i])][:PER_SHOW]
    keep = {i for l in lists.values() for i in l}
    for i in [i for i in vids if i not in keep]:
        vids.pop(i)
    pick = {}
    for s in shows:
        pick[s["key"]] = sorted((i for i in dict.fromkeys(lists.get(s["key"], [])) if i in vids and wanted(s, vids[i])), key=lambda i: vids[i]["p"], reverse=True)[:PER_SHOW]
    # Everything on the page is checked again each day, so a deleted or private video leaves the next morning.
    shown = [i for l in pick.values() for i in l if vids[i]["c"] != iso]
    got, asked = facts(shown, iso)
    for i in asked:
        if i in got:
            vids[i] = got[i]
        else:
            vids.pop(i)
    old = (today - timedelta(days=KEEP_DAYS)).isoformat()
    for i in [i for i, v in vids.items() if v["c"] < old]:  # not checked for 30 days: YouTube's rules say drop or refresh
        vids.pop(i)
    skip = {l.split("#")[0].strip() for l in (ROOT / "data/video_skip.txt").read_text(encoding="utf-8").splitlines()} if (ROOT / "data/video_skip.txt").exists() else set()
    return {k: [{"id": i, **vids[i]} for i in l if i in vids and vids[i]["ok"] and i not in skip] for k, l in pick.items()}


# ---- audio ---------------------------------------------------------------------------------------------------

def fetch(url, cap=1_500_000, timeout=20):
    """(status, first part of the body). 0 = no answer at all."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": PI.UA}), timeout=timeout) as r:
            return r.status, r.read(cap).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:
        return 0, ""


def playable(url):
    """Why an episode file can't be played as audio, or "". Only a clear answer counts: a host that blocks this
    server or times out may still work for listeners."""
    try:
        r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 " + PI.UA, "Range": "bytes=0-1"})
        with urllib.request.urlopen(r, timeout=20) as x:
            t = (x.headers.get("Content-Type") or "").lower()
            return "is a video file" if t.startswith("video/") else "is a web page" if t.startswith("text/html") else ""
    except urllib.error.HTTPError as e:
        return f"answers {e.code}" if e.code in (404, 410) else ""
    except Exception:
        return ""


def rss(url):
    """A show's own RSS feed (rss_url): only its head and newest items are read."""
    st, x = fetch(url)
    tag = lambda s, t: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{t}(?:\s[^>]*)?>(.*?)</{t}>", s, re.S) or [0, ""])[1])).strip()
    head, *items = re.split(r"<item[\s>]", x)
    eps = []
    for i in items[:12]:
        u = html.unescape((re.search(r'<enclosure[^>]*\burl="([^"]+)"', i) or [0, ""])[1])
        du = 0
        for n in tag(i, "itunes:duration").split(":"):
            du = du * 60 + int(float(n)) if re.fullmatch(r"\d+(\.\d+)?", n) else 0
        try:
            p = int(parsedate_to_datetime(tag(i, "pubDate")).timestamp())
        except (TypeError, ValueError):
            continue
        eps.append({"title": tag(i, "title"), "datePublished": p, "duration": du, "enclosureUrl": u})
    return {"url": url, "lastHttpStatus": st, "dead": 0, "image": html.unescape((re.search(r'<itunes:image[^>]*href="([^"]+)"', head) or [0, ""])[1])}, eps


def audio(s):
    """(feed facts, newest episodes) for one show, or (None, []) when there is no feed or no answer."""
    if s.get("rss_url"):
        return rss(s["rss_url"])
    if not PI.KEY or not PI.SECRET:
        return None, []
    if s.get("podcast_index_id"):
        f = PI.api("podcasts/byfeedid", id=s["podcast_index_id"]).get("feed")
    elif s.get("itunes_id"):
        f = PI.api("podcasts/byitunesid", id=s["itunes_id"]).get("feed")
    else:
        return None, []
    f = f if isinstance(f, dict) and f.get("id") else None
    eps = (PI.api("episodes/byfeedid", id=f["id"], max=12).get("items") or []) if f else []
    apple = s.get("itunes_id") or (f or {}).get("itunesId")
    if not eps and apple:  # Podcast Index lost the feed: ask Apple's free lookup where it lives now
        try:
            u = json.loads(fetch(f"https://itunes.apple.com/lookup?id={apple}&entity=podcast")[1])["results"][0]["feedUrl"]
            g, eps = rss(u)
            f = {**(f or {}), **{k: v for k, v in g.items() if v or k == "dead"}} if eps else f
        except (ValueError, LookupError):
            pass
    return f, eps


def mirror(vs, eps):
    """An automatic RSS-to-YouTube copy has the same titles AND the same lengths as the audio feed."""
    a = {norm(x.get("title")): x.get("duration") or 0 for x in eps}
    same = [v for v in vs[:10] if norm(v["t"]) in a]
    return len(same) >= 4 and sum(1 for v in same if abs(a[norm(v["t"])] - v["d"]) <= 4) >= .8 * min(len(vs), 10)


# ---- artist names in titles -----------------------------------------------------------------------------------

def artist_finder():
    """Full names (two words or more) that belong to exactly one TORCH artist."""
    names = {}
    for a in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")):
        w = re.findall(r"[^\W_]+", a["artist"])
        if len(w) > 1 and len("".join(w)) >= 7:
            names.setdefault(" ".join(w).lower(), []).append((a["key"], a["artist"]))

    def find(title):
        w, out, n = re.findall(r"[^\W_]+", title), [], 0
        while n < len(w):
            for k in range(5, 1, -1):
                m = names.get(" ".join(w[n:n + k]).lower())
                if m and n + k <= len(w) and all(x[:1].isupper() or x[:1].isdigit() or x.lower() in ("and", "of", "the", "y", "de") for x in w[n:n + k]):
                    out.append(m)
                    n += k - 1
                    break
            n += 1
        return out
    return find


def main():
    cur = load(ROOT / "data/podcasts_curated.json", {})
    shows = [s for s in cur.get("shows", []) if s.get("active")]
    if not shows:
        print("  no curated podcast shows")
        return
    today = datetime.now(timezone.utc).date()
    cache, was = load(CACHE, {}), load(REVIEW, {})
    review = {"asof": today.isoformat(), "dead": [], "quiet": [], "mirrors": [], "duplicates": was.get("duplicates", []), "artist_links_to_confirm": [], "raw_feeds": {}}
    vid = videos([s for s in shows if s.get("youtube_channel_id")], cache, today, review)
    with ThreadPoolExecutor(4) as ex:
        aud = dict(zip([s["key"] for s in shows], ex.map(audio, shows)))
    prev = {x["k"]: x for x in load(OUT / "audio.json", {}).get("shows", [])}
    gone = PI.apple_gone([(aud[s["key"]][0] or {}).get("itunesId") or s.get("itunes_id") for s in shows])
    keys = {a["key"]: a["artist"] for a in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    find, pinned, nobody = artist_finder(), cur.get("episode_links", {}), set(cur.get("not_artists", []))
    out, first, more, sound = [], [], [], []
    for s in sorted(shows, key=lambda s: s.get("featured_rank", 999)):
        k, vs, (f, eps) = s["key"], vid.get(s["key"], []), aud[s["key"]]
        for a in s.get("artist_links", []):
            if a not in keys:
                review["artist_links_to_confirm"].append({"show": k, "artist": a, "why": "no TORCH profile with this key"})
        al = [[a, keys[a]] for a in s.get("artist_links", []) if a in keys]
        src = s.get("source_type")
        if src != "rss_mirror" and vs and mirror(vs, eps):
            review["mirrors"].append({"show": k, "why": "same titles and lengths as its audio feed", "marked": src})
            if not s.get("video_checked"):  # ranked last until a person confirms it is real video
                src = "rss_mirror"
        newest = max([v["p"] for v in vs] + [datetime.fromtimestamp(e["datePublished"], timezone.utc).date().isoformat() for e in eps if e.get("datePublished")], default="")
        if (vs or eps) and days(newest, today) > QUIET:
            review["quiet"].append({"show": k, "last": newest})
        base = {"k": k, "t": s["title"], "h": s.get("host", ""), "ln": s["lane"], "tp": s.get("topics", []), "al": al}
        if s.get("lang"):
            base["lg"] = s["lang"]
        if s.get("youtube_channel_id") and not vs:
            review["dead"].append({"show": k, "what": "no episodes matched on its YouTube channel"})
        if f:
            if f.get("dead") or (f.get("lastHttpStatus") or 200) >= 400:
                review["dead"].append({"show": k, "what": f"audio feed answers {f.get('lastHttpStatus')}", "url": f.get("url")})
            rows = [[e["title"], datetime.fromtimestamp(e["datePublished"], timezone.utc).date().isoformat(), int(e.get("duration") or 0), e["enclosureUrl"]]
                    for e in eps if e.get("title") and e.get("datePublished") and str(e.get("enclosureUrl", "")).startswith("https://")][:8]
            with ThreadPoolExecutor(8) as ex:
                why = list(ex.map(lambda r: playable(r[3]), rows))
            for r, w in zip(rows, why):
                if w:
                    review["dead"].append({"show": k, "what": "episode file " + w, "title": r[0], "url": r[3]})
            rows = [r for r, w in zip(rows, why) if not w][:6]
            x = {**base, "im": f.get("artwork") or f.get("image") or "", "eps": rows}
            it = f.get("itunesId") or s.get("itunes_id")
            if str(it) in gone:
                review["dead"].append({"show": k, "what": "Apple Podcasts page is gone", "id": it})
            elif it:
                x["ap"] = f"https://podcasts.apple.com/podcast/id{it}"
            if f.get("id"):
                x["pi"] = f"https://podcastindex.org/podcast/{f['id']}"
            if vs:
                x["v"] = 1
            if rows or not vs:  # a feed with nothing to play adds nothing next to the show's videos
                sound.append(x)
        elif s.get("podcast_index_id") or s.get("itunes_id") or s.get("rss_url"):
            review["dead"].append({"show": k, "what": "audio feed gave no answer"})
            if k in prev:
                sound.append({**prev[k], **base})
        if not vs:
            continue
        ch = cache["channels"].get(s["youtube_channel_id"], {})
        n = len(out)
        x = {**base, "im": ch.get("im", ""), "ch": s["youtube_channel_id"], "n": len(vs), "au": int(bool(sound and sound[-1]["k"] == k))}
        if src == "rss_mirror":
            x["mr"] = 1
        out.append(x)
        for j, v in enumerate(vs):
            links = {a[0] for a in al}
            e = [v["id"], n, v["t"], v["p"], v["d"]]
            if v["id"] in pinned:
                g = [[a, keys[a]] for a in pinned[v["id"]] if a in keys]
            else:
                g = []
                for m in find(v["t"]):
                    if m[0][0] in links or m[0][0] in nobody:
                        continue
                    if s.get("music") and len(m) == 1:
                        g.append(list(m[0]))
                        links.add(m[0][0])
                    else:
                        review["artist_links_to_confirm"].append({"show": k, "video": v["id"], "title": v["t"], "artist": [a[0] for a in m], "why": "name in the title" if len(m) == 1 else "more than one artist has this name"})
            if g:
                e.append(g)
            (first if j < FIRST else more).append(e)
    if not out and (OUT / "shows.json").exists():
        print("  no video data today, keeping the last files")
    else:
        dump(OUT / "shows.json", {"asof": today.isoformat(), "shows": out, "eps": first})
        dump(OUT / "more.json", {"eps": more})
    if sound:
        dump(OUT / "audio.json", {"asof": today.isoformat(), "shows": sound})
    # The open chart's feeds: three failed days in a row and podcasts.py stops listing the show.
    raw = [x for x in load(ROOT / "site/podcasts.json", {}).get("l", []) if x.get("au_url")][:150]
    with ThreadPoolExecutor(16) as ex:
        st = list(ex.map(lambda x: fetch(x["au_url"], 2000, 8)[0], raw))
    old = was.get("raw_feeds", {})
    for x, c in zip(raw, st):
        if c in (404, 410) or c == 0:
            o = old.get(x["id"], {})
            review["raw_feeds"][x["id"]] = {"t": x["t"], "status": c, "days": o.get("days", 0) + (o.get("last") != today.isoformat()), "last": today.isoformat()}
    for i, o in old.items():  # already hidden feeds are not in the chart any more; try them again after two weeks
        if i not in review["raw_feeds"] and o.get("days", 0) >= HIDE_AFTER and days(o.get("last", ""), today) < 14:
            review["raw_feeds"][i] = o
    dump(CACHE, cache)
    dump(REVIEW, review, indent=1)
    line = (f"podcast shows: {len(out)} video shows, {len(first) + len(more)} videos, {len(sound)} audio feeds; {used} YouTube units; to review: "
            f"{len(review['dead'])} dead, {len(review['quiet'])} quiet, {len(review['mirrors'])} mirrors, {len(review['duplicates'])} duplicates, "
            f"{len(review['artist_links_to_confirm'])} artist links, {len(review['raw_feeds'])} chart feeds not answering")
    print("  " + line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(line + "\n\nDetails: data/podcast_review.json\n")


if __name__ == "__main__":
    main()
