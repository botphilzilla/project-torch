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
import csv, json, os, re, sys, time, urllib.parse, urllib.request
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


def dz(path):
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.deezer.com" + path, headers={"User-Agent": "TorchCharts/1.0"}), timeout=25).read())
    except Exception:
        return None
    time.sleep(0.15)
    return j


def feed_titles(cid):
    out = []
    for q in (f"playlist_id=UULF{cid[2:]}", f"playlist_id=UULP{cid[2:]}", f"channel_id={cid}"):
        x = get("https://www.youtube.com/feeds/videos.xml?" + q)
        if x:
            out += [re.sub(r"&amp;", "&", t) for t in re.findall(r"<entry>.*?<title>([^<]*)</title>", x, re.S)]
        if len(out) >= 30:
            break
    return out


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
    with open(ARTS, encoding="utf-8") as f:
        rd = csv.DictReader(f)
        cols, rows = rd.fieldnames, list(rd)
    used = {r["channel_id"] for r in rows if r["channel_id"]} | blocked()
    n = 0
    for r in rows:
        x = found.get(r["key"])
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
    print(f"channels: {n} artists got a YouTube channel")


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
    todo.sort(key=lambda a: nrm(a["artist"]) not in fix)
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
    if re.search(r"youtube\.com/(@|c/|user/)", u):
        x = get(u.split("?")[0])
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', x or "")
        if m:
            return m.group(1)
    return ""


def gemini():
    """Check channels Gemini suggested. Only a channel whose uploads share a song title with the
    artist's Deezer songs is saved; everything else goes to data/gemini_channels_review.csv."""
    if not GEM.exists():
        return
    arts = {r["key"]: r for r in csv.DictReader(open(ARTS, encoding="utf-8"))}
    used = {r["channel_id"] for r in arts.values() if r["channel_id"]} | blocked()
    old = load()
    review = {r["key"]: r for r in csv.DictReader(open(GEM_REVIEW, encoding="utf-8"))} if GEM_REVIEW.exists() else {}
    t0, ok, bad = time.time(), 0, 0
    for f in sorted(GEM.glob("*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            k = (r.get("key") or "").strip()
            a = arts.get(k)
            if not a or a["channel_id"] or (old.get(k) or {}).get("kind") in ("own", "topic"):
                continue
            if k in review and review[k].get("src") == f.name:
                continue
            if time.time() - t0 > MAX_SECONDS:
                break
            cid = gem_cid(r)
            why = ""
            if not cid:
                why = "no channel id"
            elif cid in used:
                why = "channel already used by another artist (or blocked)"
            else:
                name = a["artist"]
                hits = [h for h in ((dz("/search/artist?" + urllib.parse.urlencode({"q": name, "limit": 10})) or {}).get("data") or []) if nrm(h.get("name")) == nrm(name)]
                songs = set()
                for h in hits[:3]:
                    songs |= {core({"a": name, "t": x.get("title", "")}) for x in (dz(f"/artist/{h['id']}/top?limit=50") or {}).get("data") or []}
                songs.discard("")
                own = {core({"a": name, "t": t}) for t in feed_titles(cid)}
                own.discard("")
                if not songs:
                    why = "artist not found on Deezer, check by hand"
                elif not own:
                    why = "channel has no public videos"
                elif not own & songs:
                    why = "no song titles match the artist's Deezer songs"
            if why:
                review[k] = {"key": k, "artist": a["artist"], "channel_id": cid, "channel_url": r.get("channel_url", ""), "gemini_note": r.get("note", "") or r.get("confidence", ""), "reason": why, "src": f.name}
                bad += 1
            else:
                kind = "topic" if "topic" in (r.get("kind") or "").lower() else "own"
                old[k] = {"key": k, "channel_id": cid, "kind": kind, "title": "gemini", "checked": date.today().isoformat()}
                used.add(cid)
                review.pop(k, None)
                ok += 1
    save(old)
    with open(GEM_REVIEW, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["key", "artist", "channel_id", "channel_url", "gemini_note", "reason", "src"])
        w.writeheader()
        w.writerows(review[k] for k in sorted(review))
    print(f"gemini channels: {ok} verified, {bad} sent to review")


if __name__ == "__main__":
    if "--apply" in sys.argv:
        apply()
    elif "--gemini" in sys.argv:
        gemini()
    else:
        main()
