"""Small YouTube Data API client with a per-run unit budget. Every call here costs 1 quota unit
(channels.list, playlistItems.list and videos.list); search.list is never used here."""
import json, os, threading, time, urllib.error, urllib.parse, urllib.request

KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
API = "https://www.googleapis.com/youtube/v3/"


class Client:
    def __init__(self, budget):
        self.budget, self.used, self.dead = budget, 0, False
        self.lock = threading.Lock()

    def left(self):
        return self.budget - self.used

    def call(self, path, **q):
        """JSON answer; {} for a clear 'no' (404/400, e.g. no such playlist); None when out of budget or quota."""
        if not KEY:
            return None
        with self.lock:
            if self.dead or self.used >= self.budget:
                return None
            self.used += 1
        q["key"] = KEY
        url = API + path + "?" + urllib.parse.urlencode(q)
        last = ""
        for n in range(3):
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                body = e.read()[:300].lower()
                if e.code in (403, 429) and b"quota" in body:
                    print(f"youtube api: daily quota used up ({path})")
                    self.dead = True
                    return None
                if e.code in (400, 403, 404):
                    if path == "search" or e.code != 404:
                        print(f"youtube api {path}: HTTP {e.code} {body[:200]!r}")
                    return {}
                last = f"HTTP {e.code} {body[:200]!r}"
                time.sleep(2 * (n + 1))
            except Exception as e:  # noqa: BLE001
                last = repr(e)[:200]
                time.sleep(2 * (n + 1))
        print(f"youtube api {path}: no answer after 3 tries ({last})")
        return None

    def uploads(self, cid, kind="UU", n=15):
        """Newest video ids of a channel's uploads playlist (UU all, UULF long-form, UULP popular, UUSH Shorts).
        None if unanswered, [] if the playlist doesn't exist."""
        r = self.call("playlistItems", part="contentDetails", playlistId=kind + cid[2:], maxResults=n)
        if r is None:
            return None
        if "items" not in r:
            return []
        return [i["contentDetails"]["videoId"] for i in r["items"]]

    def videos(self, ids, part="snippet,statistics,contentDetails,status"):
        """{id: item}; stops early (returns what it has, plus False) when the budget or quota runs out."""
        out, ok = {}, True
        ids = list(dict.fromkeys(ids))
        for n in range(0, len(ids), 50):
            r = self.call("videos", part=part, id=",".join(ids[n:n + 50]), maxResults=50)
            if r is None:
                ok = False
                break
            for v in r.get("items", []):
                out[v["id"]] = v
        return out, ok


def secs(iso):
    import re
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


MFK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data/made_for_kids.json")


def note_kids(items):
    """Remember videos YouTube marks Made for Kids (status.madeForKids), so the site never embeds them.
    data/made_for_kids.json = {video id: date first seen}; a video that is no longer marked is removed."""
    from datetime import date
    try:
        mk = json.load(open(MFK, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        mk = {}
    ch = False
    for v in items:
        st = v.get("status") or {}
        if "madeForKids" not in st:
            continue
        if st["madeForKids"] and v["id"] not in mk:
            mk[v["id"]] = date.today().isoformat(); ch = True
        elif not st["madeForKids"] and v["id"] in mk:
            mk.pop(v["id"]); ch = True
    if ch:
        json.dump(mk, open(MFK, "w", encoding="utf-8"), sort_keys=True, separators=(",", ":"))
    return mk


def channel_lookup(client, ref):
    """(channel_id, title, subscribers, thumbnail url, country) for a channel link, UC id or @handle, via channels.list
    (1 unit). /c/ custom URLs have no API lookup and give None."""
    import re
    ref = (ref or "").strip()
    m = re.search(r"(UC[\w-]{22})", ref)
    h = re.search(r"(?:youtube\.com/)?(@[\w.\-]+)", ref)
    u = re.search(r"youtube\.com/user/([\w.\-]+)", ref)
    q = {"id": m.group(1)} if m else {"forHandle": h.group(1)} if h else {"forUsername": u.group(1)} if u else None
    if not q:
        return None
    r = client.call("channels", part="snippet,statistics", **q)
    it = ((r or {}).get("items") or [None])[0]
    if not it:
        return None
    sn, st = it.get("snippet", {}), it.get("statistics", {})
    th = (sn.get("thumbnails", {}).get("high") or sn.get("thumbnails", {}).get("default") or {}).get("url", "")
    subs = 0 if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0)
    return it["id"], sn.get("title", ""), subs, th, sn.get("country", "")
