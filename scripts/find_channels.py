"""Find a YouTube channel for every artist who has none yet (Philip, Dec 21): their own channel, even a small one,
or else their auto-made "Artist - Topic" channel (YouTube Music).

Same-name mix-ups (like the two Bodies) are the danger, so a channel is only accepted when it is verified:
- its name is the artist's name (optionally "- Topic", "Music", "Official", "VEVO", "TV"), and
- at least one of its songs matches a song from the artist's Deezer catalog (top tracks of the Deezer artist with
  that exact name). Artists Deezer doesn't know are left for later; nothing is guessed.
The matched Deezer id is saved too (data/disco_dz.json), so the discography fills in.

Results: data/artist_channels.csv (key,channel_id,kind,title,checked). kind = own | topic | - (none found, tried
again after 30 days). `python scripts/find_channels.py --apply` copies found channels into data/artists.csv
(only for artists still without one); the nightly update runs that before the snapshot.
Fix by hand: set kind to "-" and channel_id empty to block a wrong match, or put the right channel id in.
"""
import csv, json, os, re, sys, threading, time, urllib.parse, urllib.request
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import get, yt_channels  # noqa: E402
from build import core  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/artist_channels.csv"
ARTS = ROOT / "data/artists.csv"
COLS = ["key", "channel_id", "kind", "title", "checked"]
BUDGET = int(os.environ.get("CHANNELS_BUDGET", "150"))
MAX_SECONDS = int(os.environ.get("CHANNELS_SECONDS", "900"))
RETRY_DAYS = 30
BLOCK = ROOT / "data/channel_block.txt"  # wrong channels found in the artist audit: never matched again


def blocked():
    if not BLOCK.exists():
        return set()
    return {l.split("#")[0].strip() for l in BLOCK.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()}
SUFFIX = ("", "topic", "music", "official", "officialmusic", "vevo", "tv", "oficial")


def nrm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


DZ_LOCK, DZ_LAST, DZ_FAIL = threading.Lock(), [0.0], [0]


def dz(path):
    """Deezer answer, at most ~8 calls a second across all threads (Deezer allows 50 per 5 s and answers
    {"error": {"code": 4}} when that's passed). Retries on that and on network errors; None if it never answers."""
    for n in range(5):
        with DZ_LOCK:
            w = DZ_LAST[0] + 0.13 - time.time()
            if w > 0:
                time.sleep(w)
            DZ_LAST[0] = time.time()
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.deezer.com" + path, headers={"User-Agent": "TorchCharts/1.0"}), timeout=25).read())
        except Exception:
            time.sleep(2 + 3 * n)
            continue
        if isinstance(j, dict) and j.get("error"):
            time.sleep(3 + 3 * n)
            continue
        return j
    DZ_FAIL[0] += 1
    return None


def feed_titles(cid):
    out = []
    import ytpause
    for q in () if ytpause.RSS else (f"playlist_id=UULF{cid[2:]}", f"playlist_id=UULP{cid[2:]}", f"channel_id={cid}"):  # RSS paused: API only
        x = get("https://www.youtube.com/feeds/videos.xml?" + q)
        if x:
            out += [re.sub(r"&amp;", "&", t) for t in re.findall(r"<entry>.*?<title>([^<]*)</title>", x, re.S)]
        if len(out) >= 30:
            break
    if not out and re.fullmatch(r"UC[\w-]{22}", cid or ""):
        out = api_titles(cid)
    return out


API_USED = set()   # channels the API really answered for (an empty answer there means no public videos)
NO_ANSWER = set()  # channels the API didn't answer (quota, errors): not rejected, checked again next run
YT = None


def api_titles(cid):
    """Song titles from the channel's uploads, through the Data API (1-2 units). Topic channels sometimes have no
    UU playlist through the API, so channels.list (videoCount + the real uploads playlist) is asked next."""
    global YT
    import ytapi
    if YT is None:
        YT = ytapi.Client(int(os.environ.get("CHANNELS_API_BUDGET", "1200")))
    r = YT.call("playlistItems", part="snippet", playlistId="UU" + cid[2:], maxResults=50)
    if r is None:
        NO_ANSWER.add(cid)
        return []
    if r.get("items"):
        API_USED.add(cid)
        return [i["snippet"]["title"] for i in r["items"]]
    c = YT.call("channels", part="statistics,contentDetails", id=cid)
    if c is None:
        NO_ANSWER.add(cid)
        return []
    it = (c.get("items") or [{}])[0]
    up = ((it.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    n = int((it.get("statistics") or {}).get("videoCount") or 0)
    if up and n and up != "UU" + cid[2:]:
        r = YT.call("playlistItems", part="snippet", playlistId=up, maxResults=50)
        if r and r.get("items"):
            API_USED.add(cid)
            return [i["snippet"]["title"] for i in r["items"]]
    if it and not n:
        # "Artist - Topic" channels show 0 videos through the API: their songs sit in album playlists
        # (playlists.list + playlistItems, 1 unit each)
        pl = YT.call("playlists", part="id", channelId=cid, maxResults=10)
        if pl is None:
            NO_ANSWER.add(cid)
            return []
        out = []
        for p in (pl.get("items") or [])[:3]:
            x = YT.call("playlistItems", part="snippet", playlistId=p["id"], maxResults=50)
            out += [i["snippet"]["title"] for i in ((x or {}).get("items") or [])]
        API_USED.add(cid)
        print(f"channel check: {cid} shows 0 videos; {len(pl.get('items') or [])} playlists, {len(out)} songs in them")
        return out
    elif n:
        NO_ANSWER.add(cid)  # has videos the API won't list: leave for a later check, don't reject
        print(f"channel check: {cid} has {n} videos but no readable uploads list")
    return []


def load():
    return {r["key"]: r for r in csv.DictReader(open(OUT, encoding="utf-8"))} if OUT.exists() else {}


def save(rows):
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        for k in sorted(rows):
            w.writerow({c: rows[k].get(c, "") for c in COLS})


def apply():
    found = {k: r for k, r in load().items() if r.get("kind") in ("own", "topic") and re.fullmatch(r"UC[\w-]{22}", r.get("channel_id", ""))}
    if GEM_OK.exists():
        for r in csv.DictReader(open(GEM_OK, encoding="utf-8")):
            if re.fullmatch(r"UC[\w-]{22}", r.get("channel_id", "")):
                found.setdefault(r["key"], r)
    with open(ARTS, encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols, rows = rd.fieldnames, list(rd)
    used = {r["channel_id"] for r in rows if r["channel_id"]} | blocked()
    n = 0
    # Until Google raises the YouTube quota, each new channel costs ~3 units a day for good, so only data/channel_add_cap.json
    # "cap" new channels go live in all ("added" counts them); verified ones past the cap wait (raise the cap after approval).
    capf = ROOT / "data/channel_add_cap.json"
    cap = json.loads(capf.read_text(encoding="utf-8")) if capf.exists() else {"cap": 10 ** 9, "added": 0}
    waiting = 0
    for r in rows:
        x = found.get(r["key"])
        if x and not r["channel_id"] and x["channel_id"] not in used and cap["added"] + n >= cap["cap"]:
            waiting += 1
            continue
        if x and not r["channel_id"] and x["channel_id"] not in used:
            r["channel_id"] = x["channel_id"]
            r["channel_url"] = "https://www.youtube.com/channel/" + x["channel_id"]
            used.add(x["channel_id"])
            n += 1
    if n:
        with open(ARTS, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
    cap["added"] += n
    capf.write_text(json.dumps(cap), encoding="utf-8")
    print(f"channels: {n} artists got a YouTube channel; {waiting} verified ones wait for more quota ({cap['added']} of {cap['cap']} added)")


def main():
    arts = [r for r in csv.DictReader(open(ARTS, encoding="utf-8")) if not r["channel_id"] and not r.get("hub")]
    used = {r["channel_id"] for r in csv.DictReader(open(ARTS, encoding="utf-8")) if r["channel_id"]} | blocked()
    old = load()
    dzp = ROOT / "data/disco_dz.json"
    DZ = json.loads(dzp.read_text(encoding="utf-8")) if dzp.exists() else {}
    cutoff = (date.today() - timedelta(days=RETRY_DAYS)).isoformat()
    todo = [a for a in arts if a["key"] not in old or (old[a["key"]].get("kind") == "-" and old[a["key"]].get("checked", "") < cutoff)]
    # Artists whose wrong channel was just cleared (named in channel_block.txt) are searched first.
    fix = {nrm(l.split("#", 1)[1]) for l in BLOCK.read_text(encoding="utf-8").splitlines() if "#" in l and not l.startswith("#")} if BLOCK.exists() else set()
    # Philip (Dec 22): best-known (a Wikipedia page) and older (first release before 2010) artists first.
    wd = (json.loads((ROOT / "data/wikidata.json").read_text(encoding="utf-8")).get("f", {}) if (ROOT / "data/wikidata.json").exists() else {})
    def first(k):
        try:
            ys = [x["d"][:4] for x in json.loads((ROOT / f"site/disco/{k}.json").read_text(encoding="utf-8")).get("al", []) if x.get("d")]
            return min(ys) if ys else "9999"
        except (OSError, ValueError):
            return "9999"
    sf = ROOT / "data/search_first.txt"  # artists the Bing search found nothing for: the daily API searches go to them first
    first_keys = set(sf.read_text(encoding="utf-8").split()) if sf.exists() else set()
    todo.sort(key=lambda a: (a["key"] not in first_keys, nrm(a["artist"]) not in fix, not (wd.get(a["key"]) or {}).get("wp"), first(a["key"]) >= "2010"))
    t0, tried, found = time.time(), 0, 0
    for a in todo:
        if tried >= BUDGET or time.time() - t0 > MAX_SECONDS:
            break
        name = a["artist"]
        tried += 1
        ta = time.time()
        rec = {"key": a["key"], "channel_id": "", "kind": "-", "title": "", "checked": date.today().isoformat()}
        # 1. The artist's songs, from Deezer (exact name; exact capitals first)
        r = dz("/search/artist?" + urllib.parse.urlencode({"q": name, "limit": 10}))
        if r is None:
            print("channels: Deezer unreachable, stopping")
            break
        hits = [h for h in (r.get("data") or []) if nrm(h.get("name")) == nrm(name)]
        hits.sort(key=lambda h: (h.get("name") != name, -(h.get("nb_fan") or 0)))
        songs, dzid = {}, None
        for h in hits[:3]:
            t = dz(f"/artist/{h['id']}/top?limit=50") or {}
            ts = {core({"a": name, "t": x.get("title", "")}) for x in t.get("data") or []}
            ts.discard("")
            if ts:
                songs[h["id"]] = ts
        if not songs:
            old[a["key"]] = rec
            continue
        # 2. YouTube channels with the artist's name: own channel first, then the Topic channel
        best = None
        for q in (name, name + " - Topic"):
            res = yt_channels(q)
            if res is None:
                print("channels: YouTube search unavailable, stopping")
                save(old)
                return
            for cid, title, subs in res:
                if cid in used:
                    continue
                tn = nrm(title)
                if not any(tn == nrm(name) + s for s in SUFFIX):
                    continue
                kind = "topic" if tn.endswith("topic") else "own"
                own = {core({"a": name, "t": t}) for t in feed_titles(cid)}
                own.discard("")
                m = [i for i, ts in songs.items() if own & ts]
                if m:
                    cand = (kind == "own", subs, cid, title, m[0])
                    if not best or cand > best:
                        best = cand
            if best and best[0]:
                break  # own channel verified: no need for the Topic search
            time.sleep(0.8)
        if best:
            rec.update({"channel_id": best[2], "kind": "own" if best[0] else "topic", "title": best[3]})
            used.add(best[2])
            if not (DZ.get(a["key"]) or {}).get("dz"):
                DZ[a["key"]] = {"t": date.today().isoformat(), "dz": best[4]}
            found += 1
        old[a["key"]] = rec
        if time.time() - ta > 20:
            print(f"  slow: {name} took {time.time() - ta:.0f}s")
    save(old)
    dzp.write_text(json.dumps(DZ, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    have = sum(1 for r in old.values() if r.get("kind") in ("own", "topic"))
    print(f"channels: checked {tried}, verified {found} new; {have} found so far; {len(todo) - tried} left to check")


GEM = ROOT / "data/gemini_channels"  # CSV files of channels Gemini suggested (see /mnt/project-files/artist-channels/)
GEM_REVIEW = ROOT / "data/gemini_channels_review.csv"


def gem_cid(r):
    """Channel id from a Gemini row: the channel_id column, a /channel/UC... URL, or an @handle page."""
    for v in (r.get("channel_id", ""), r.get("channel_url", "")):
        m = re.search(r"UC[\w-]{22}", v or "")
        if m:
            return m.group(0)
    u = (r.get("channel_url") or "").strip()
    key = os.environ.get("YOUTUBE_API_KEY", "")
    m = re.search(r"youtube\.com/(@[\w.\-]+|user/[\w.\-]+)", u)
    bare = re.search(r"youtube\.com/(?:c/)?([\w.\-]+)/?$", u.split("?")[0]) if not m else None
    if key and bare and bare.group(1).lower() not in ("channel", "watch", "results", "playlist"):
        m = re.match(r"(.*)", "@" + bare.group(1))  # old custom URL (youtube.com/name): usually the same @handle now
    if key and m:  # channels.list forHandle / forUsername: 1 quota unit
        h = m.group(1)
        q = {"forHandle": h} if h.startswith("@") else {"forUsername": h.split("/", 1)[1]}
        x = get("https://www.googleapis.com/youtube/v3/channels?" + urllib.parse.urlencode({"part": "id", "key": key, **q}))
        try:
            items = json.loads(x or "{}").get("items") or []
        except ValueError:
            items = []
        if items:
            return items[0]["id"]
    import ytpause
    if not ytpause.PAGES and re.search(r"youtube\.com/(@|c/|user/)", u):  # channel pages paused: API lookup above only
        x = get(u.split("?")[0])
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', x or "")
        if m:
            return m.group(1)
    return ""


GEM_OK = ROOT / "data/gemini_channels_ok.csv"  # verified Gemini channels (own file, so it never clashes with the hourly finder)


def gem_check(r, a, used):
    """Returns (channel_id, reason); reason is "" when the channel is verified."""
    cid = gem_cid(r)
    if not cid:
        return "", "no channel id", None
    if cid in used:
        return cid, "channel already used by another artist (or blocked)", None
    name = a["artist"]
    sr = dz("/search/artist?" + urllib.parse.urlencode({"q": name, "limit": 10}))
    hits_unanswered = sr is None
    hits = [h for h in ((sr or {}).get("data") or []) if nrm(h.get("name")) == nrm(name)]
    alias = re.search(r"under the name (.+?)\s*$", r.get("note") or "")  # found-04: the channel (and often Deezer) uses another name
    if not hits and alias:
        al = alias.group(1).strip()
        hits = [h for h in ((dz("/search/artist?" + urllib.parse.urlencode({"q": al, "limit": 10})) or {}).get("data") or []) if nrm(h.get("name")) == nrm(al)]
        name = al
    by = {}
    for h in hits[:3]:
        t = {core({"a": name, "t": x.get("title", "")}) for x in (dz(f"/artist/{h['id']}/top?limit=50") or {}).get("data") or []}
        t.discard("")
        if t:
            by[h["id"]] = t
    own = {core({"a": name, "t": t}) for t in feed_titles(cid)}
    own.discard("")
    if not by and hits_unanswered:
        return cid, "NO_ANSWER", None
    if not by:
        # Philip (Dec 22, "Yes, if Wikidata lists it"): a channel that Wikidata lists for this artist's own entry (P2397)
        # goes live without the Deezer song match, as long as it really has public videos. Marked dz="wikidata" in the
        # verified list so Philip can review or remove these later.
        if own and "wikidata p2397" in (r.get("note") or "").lower():
            return cid, "", "wikidata"
        return cid, "artist not found on Deezer, check by hand", None
    if not own and cid in NO_ANSWER:
        return cid, "NO_ANSWER", None
    if not own:
        return cid, "channel has no public videos" + (" (API)" if cid in API_USED else ""), None
    # The Deezer artist whose songs match the channel is the right one (same-name artists are common, like Bodie)
    best = max(by, key=lambda i: len(own & by[i]))
    if not own & by[best]:
        return cid, "no song titles match the artist's Deezer songs", None
    return cid, "", best


DFIX = ROOT / "data/disco_fix.csv"


def gem_group(rows, a, used):
    """Check every candidate row of one artist. One verified channel: take it. Several: the own channel wins
    (Philip: own first, Topic only if none); two different matching channels of the same kind = pick by hand.
    Returns (row, (channel_id, reason, deezer id))."""
    res = [(r, gem_check(r, a, used)) for r in rows]
    if len(res) == 1:
        return res[0]
    good = [x for x in res if not x[1][1] and x[1][0] not in used]
    if not good:
        if any(x[1][1] == "NO_ANSWER" for x in res):
            return rows[0], ("", "NO_ANSWER", None)
        return res[0][0], (res[0][1][0], res[0][1][1] + f" ({len(rows)} candidates)", None)
    if len({x[1][0] for x in good}) == 1:
        return good[0]
    own = [x for x in good if (x[0].get("kind") or "").lower() == "own"]
    if len(own) == 1:
        return own[0]
    return good[0][0], (good[0][1][0], f"{len(good)} different channels match the artist's songs, pick by hand", None)


def pin_disco(k, dzid):
    """Philip (Dec 21): make sure the artist's songs and albums are the same artist as the verified channel.
    If the discography came from another Deezer artist with the same name, pin the matching one in
    data/disco_fix.csv (discography.py then fetches it again)."""
    if not dzid or dzid == "wikidata":
        return
    rows = list(csv.DictReader(open(DFIX, encoding="utf-8"))) if DFIX.exists() else []
    if any(r["key"] == k for r in rows):
        return  # a hand fix always wins
    cur = None
    f = ROOT / f"site/disco/{k}.json"
    if f.exists():
        try:
            cur = json.loads(f.read_text(encoding="utf-8")).get("dz")
        except ValueError:
            pass
    if cur is None:
        cur = (json.loads((ROOT / "data/disco_dz.json").read_text(encoding="utf-8")).get(k) or {}).get("dz") if (ROOT / "data/disco_dz.json").exists() else None
    if cur is not None and str(cur) == str(dzid):
        return
    with LOCK:
        with open(DFIX, "a", encoding="utf-8", newline="") as fh:
            csv.writer(fh).writerow([k, dzid, f"auto {date.today().isoformat()}: Deezer artist matching the verified YouTube channel (was {cur or 'none'})"])
    print(f"  discography fix: {k} -> Deezer {dzid} (was {cur})")


import threading  # noqa: E402
LOCK = threading.Lock()


def gemini():
    """Check channels Gemini suggested (data/gemini_channels/*.csv), 8 at a time. Only a channel whose uploads share
    a song title with the artist's Deezer songs goes to data/gemini_channels_ok.csv (applied by --apply);
    everything else goes to data/gemini_channels_review.csv for Philip."""
    from concurrent.futures import ThreadPoolExecutor
    if not GEM.exists():
        return
    arts = {r["key"]: r for r in csv.DictReader(open(ARTS, encoding="utf-8"))}
    used = {r["channel_id"] for r in arts.values() if r["channel_id"]} | blocked()
    old = load()
    ok = {r["key"]: r for r in csv.DictReader(open(GEM_OK, encoding="utf-8"))} if GEM_OK.exists() else {}
    review = {r["key"]: r for r in csv.DictReader(open(GEM_REVIEW, encoding="utf-8"))} if GEM_REVIEW.exists() else {}
    used |= {r["channel_id"] for r in ok.values()}
    todo = []
    for f in sorted(GEM.glob("*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            k = (r.get("key") or "").strip()
            a = arts.get(k)
            if not a or a["channel_id"] or k in ok or (old.get(k) or {}).get("kind") in ("own", "topic"):
                continue
            if k in review and review[k].get("src") == f.name and review[k].get("reason") != "channel has no public videos":
                continue  # checked already; "no public videos" without "(API)" came from failed reads, so it's checked once more
            if not (r.get("channel_url") or r.get("channel_id") or "").strip():
                review[k] = {"key": k, "artist": a["artist"], "channel_id": "", "channel_url": "", "gemini_note": r.get("note", ""), "reason": "Gemini found no channel", "src": f.name}
                continue
            todo.append((f.name, k, r, a))
    # Several rows for one artist in one file (same-name ties, or a possible own channel next to the Topic one) are
    # checked together: one artist = one item.
    groups = {}
    for src, k, r, a in todo:
        groups.setdefault((src, k), (src, k, [], a))[2].append(r)
    todo = list(groups.values())
    import ytpause
    if ytpause.RSS:
        # Dec 23 finding: "Artist - Topic" channels show 0 videos through the Data API and their album playlists come
        # back empty, so they can't be checked (or charted) without the paused RSS reads. Only own channels are
        # checked for now; Topic rows wait (not rejected) until YouTube reads resume.
        todo = [(src, k, [r for r in rows if (r.get("kind") or "").lower() != "topic"], a) for src, k, rows, a in todo]
        todo = [x for x in todo if x[2]]
    todo.sort(key=lambda x: not x[0].startswith("found-"))  # the channel-search batches first, then old re-checks
    import ytpause
    if ytpause.RSS:  # each check now costs YouTube API units instead of free RSS reads: at most 150 checks a day
        dp = ROOT / "data/find_channels_day.json"
        try:
            day = json.loads(dp.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            day = {}
        today = date.today().isoformat()
        n = min(int(os.environ.get("FIND_GEMINI_MAX", "30")), max(0, int(os.environ.get("FIND_DAY_MAX", "150")) - day.get(today, 0)))
        todo = todo[:n]
        dp.write_text(json.dumps({today: day.get(today, 0) + len(todo)}), encoding="utf-8")
    t0, nok, nbad = time.time(), 0, 0

    def save_all():
        with open(GEM_OK, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["key", "channel_id", "kind", "dz", "checked"])
            w.writeheader()
            w.writerows(ok[k] for k in sorted(ok))
        with open(GEM_REVIEW, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["key", "artist", "channel_id", "channel_url", "gemini_note", "reason", "src"])
            w.writeheader()
            w.writerows(review[k] for k in sorted(review))

    with ThreadPoolExecutor(8) as ex:
        for i in range(0, len(todo), 40):
            if time.time() - t0 > MAX_SECONDS:
                break
            chunk = todo[i:i + 40]
            for (src, k, _rows, a), (r, (cid, why, dzid)) in zip(chunk, ex.map(lambda x: gem_group(x[2], x[3], used), chunk)):
                if k in ok:
                    continue  # verified from another file in this run
                if why == "NO_ANSWER":
                    continue  # the API didn't answer: checked again next run
                if not why and cid in used:
                    why = "channel already used by another artist (or blocked)"
                if why:
                    review[k] = {"key": k, "artist": a["artist"], "channel_id": cid, "channel_url": r.get("channel_url", ""), "gemini_note": r.get("note", "") or r.get("confidence", ""), "reason": why, "src": src}
                    nbad += 1
                else:
                    ok[k] = {"key": k, "channel_id": cid, "kind": "topic" if "topic" in (r.get("kind") or "").lower() else "own", "dz": dzid, "checked": date.today().isoformat()}
                    pin_disco(k, dzid)
                    used.add(cid)
                    review.pop(k, None)
                    nok += 1
            save_all()
            print(f"  {i + len(chunk)}/{len(todo)} checked, {nok} verified so far")
    save_all()
    print(f"gemini channels: {nok} verified, {nbad} sent to review, {len(todo) - nok - nbad} left for the next run ({len(NO_ANSWER)} unanswered by the API, {DZ_FAIL[0]} Deezer calls unanswered); {len(ok)} verified in all")


if __name__ == "__main__":
    if "--apply" in sys.argv:
        apply()
    elif "--gemini" in sys.argv:
        gemini()
    else:
        main()
