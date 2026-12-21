"""Release radar (Philip, Dec 19): new singles, EPs and albums as the Christian music press reports them.

Reads the outlet headlines that news.py just saved (site/news.json), plus the release round-up posts
(Rapzilla "Song & Album Drops", "New Music Friday" lists ...), and pulls out artist + title + type.

- Every release found is kept for 60 days in data/release_radar.json and shown on New Releases
  ("From the press"), each one linking to the article that reported it.
- An artist TORCH doesn't track yet is added to data/artists.csv even without a YouTube channel, so
  their profile page is ready when Spotify / Apple Music come in. Only music outlets that cover
  Christian artists can add artists (general-news and mixed rock sites can't). Names in
  data/discover_skip.txt are never added. Every artist added this way is logged in
  data/radar_added.csv (name, outlet, article) so Philip can review or remove them.
"""
import csv, html, json, re, time, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS = ROOT / "site/news.json"
OUT = ROOT / "data/release_radar.json"
SITE = ROOT / "site/radar.json"
ART = ROOT / "data/artists.csv"
ADDED = ROOT / "data/radar_added.csv"
SKIP = ROOT / "data/discover_skip.txt"
KEEP_DAYS = 60
MAX_NEW = 40          # new artists per night, at most
MAX_ROUNDUPS = 8      # round-up articles fetched per night
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}

# Outlets whose release posts are about Christian artists -> genre for artists they add.
MUSIC = {"rapzilla": "Hip-Hop", "holy-culture": "Hip-Hop", "trackstarz": "Hip-Hop",
         "newreleasetoday": "CCM / Pop", "ccm-magazine": "CCM / Pop", "christian-music-now": "CCM / Pop",
         "20-the-countdown-magazine": "CCM / Pop", "indie-vision-music": "Rock & Metal",
         "heaven-s-metal": "Rock & Metal", "hm-magazine": "Rock & Metal",
         "kgospel-music": "Afrogospel", "kingdomboiz": "Afrogospel", "gmusicplus": "Afrogospel", "gospelcentric": "Afrogospel",
         "ugospel": "Gospel", "journal-of-gospel-music": "Gospel", "positively-gospel": "Gospel",
         "step-fwd": "Gospel", "singing-news": "Gospel", "sgn-scoops": "Gospel", "root-magazine": "Gospel",
         "praiseworld-radio": "Gospel"}
COUNTRY = {"kgospel-music": "Nigeria", "kingdomboiz": "Nigeria", "gmusicplus": "Nigeria", "gospelcentric": "Nigeria",
           "step-fwd": "United Kingdom"}
# Mixed outlets: their releases are listed only when the artist is already on TORCH.
LISTED_ONLY = {"xs-rock", "today-s-christian-entertainment", "joy-fm", "way-fm", "ksbj"}

Q = "[\"“”‘’'«»]"
TYPES = r"(?:debut |new |live |deluxe |christmas |worship |holiday |sophomore |full[- ]length |\d+[- ]track )*(single|song|album|ep|lp|project|record|mixtape|music video|video|visuali[sz]er|lyric video|track|anthem|cover|remix|collection|medley)"
VERB = r"(?:releases?|drops?|shares?|unveils?|announces?|debuts?|premieres?|delivers?|unleashes?|returns? with|is back with|presents?|dropped|released|announced|shared|offers?|celebrates? .{0,40}? on|teams? up with .{1,40}? (?:for|on))"
GENERIC = re.compile(r"\b(new|music|friday|playlist|week|top|best|songs|chart|charts|review|interview|news|round ?up|picks?|christmas songs|podcast|tour|awards?|festival|church|god|jesus|lord|ministr(y|ies)|records|label|group|year|2026|2027)\b", re.I)


def get(url):
    try:
        return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf-8", "ignore")
    except Exception:
        return ""


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\b(the|official|music|band)\b", " ", s))


def slug(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)[:40] or "artist"


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip(" -–—|:•·,'\"“”‘’")


def kind_of(t):
    t = (t or "").lower()
    if re.search(r"\b(album|lp|record|project|collection|mixtape)\b", t): return "Album"
    if re.search(r"\bep\b", t): return "EP"
    if re.search(r"video|visuali[sz]er", t): return "Video"
    return "Single"


def split_artists(a):
    """'X and Y', 'X & Y', 'X x Y', 'X, Y' -> main artist first, rest as featured."""
    a = re.sub(r"\s+(ft\.?|feat\.?|featuring)\s+.*$", "", a, flags=re.I)
    parts = [p.strip() for p in re.split(r"\s*(?:,|&|\band\b|\bx\b|\bwith\b|\+)\s*", a) if p.strip()]
    return parts


def plausible(name):
    n = name.strip()
    if not (2 <= len(n) <= 40) or len(n.split()) > 5: return False
    if GENERIC.search(n) and len(n.split()) > 1: return False
    if re.search(r"[?!:;]|\d{3,}|https?|www\.", n): return False
    if n.lower() in {"he", "she", "they", "we", "you", "this", "it", "watch", "listen", "stream", "hear", "new"}: return False
    return bool(re.search(r"[A-Za-z]", n))


def from_headline(t, k):
    """Return (artist string, title, type word) or None."""
    t = clean(t)
    # KGospel: "[Music + Video] Title - Artist"
    m = re.match(r"^\[(?:music|video|audio)[^\]]*\]\s*(.+?)\s+[-–—]\s+(.+)$", t, re.I)
    if m:
        return (m.group(2), m.group(1), ("video" if "video" in t[:20].lower() else "single") + "|amb")
    # Kingdomboiz: "DOWNLOAD Mp3: Artist – Title"
    m = re.match(r"^(?:download\s+)?(?:mp3|music|video)\s*:\s*(.+?)\s+[-–—]\s+(.+?)(?:\s*\[.*\])?$", t, re.I)
    if m:
        return (m.group(1), m.group(2), "single")
    # GospelCentric: 'Artist – “Title” ||'
    m = re.match(rf"^(.+?)\s+[-–—]\s+{Q}(.+?){Q}\s*(?:\|\|)?\s*$", t)
    if m:
        return (m.group(1), m.group(2), "single")
    # "Artist Releases New Single 'Title'" / "Artist Drops “Title” ft. X" / "Artist Shares Official Visualiser for ‘Title’"
    m = re.match(rf"^(.+?)\s+{VERB}\s+(?:(?:his|her|their|the|a|an|its|official|new|first|latest|brand[- ]new)\s+)*(?:{TYPES}\s+)?(?:(?:for|of|titled|called|entitled)\s+)?(?:{TYPES}\s*,?\s*)?{Q}(.+?){Q}(?=\s|$|[,.;:!?)|])", t, re.I)
    if m:
        typ = " ".join(x for x in m.groups()[1:-1] if x) or "single"
        return (m.group(1), m.groups()[-1], typ)
    # "Artist Announces Upcoming Album, Title" / "Releases Disc One Of Her New Live Worship Project, 'X'"
    m = re.match(rf"^(.+?)\s+{VERB}\s+(?:\w+\s+){{0,6}}?{TYPES}\s*[,:]\s*{Q}?([^'\"“”‘’]+?){Q}?$", t, re.I)
    if m:
        return (m.group(1), m.group(3), m.group(2))
    return None


def from_roundup(page):
    """Release lists inside round-up articles: lines like 'Artist – Title' in headings, bold text or list items."""
    out = []
    body = re.split(r"<(?:footer|aside)\b", page, maxsplit=1)[0]
    m = re.search(r"<(?:article|div)[^>]+(?:entry-content|post-content|article-content|td-post-content)[^>]*>(.*)", body, re.S | re.I)
    body = m.group(1) if m else body
    for chunk in re.findall(r"<(?:h2|h3|h4|strong|b|li|p)\b[^>]*>(.*?)</(?:h2|h3|h4|strong|b|li|p)>", body, re.S | re.I):
        line = clean(chunk)
        if not (4 < len(line) < 140):
            continue
        mm = re.match(rf"^(?:\d+[.)]\s*)?(.+?)\s+[-–—]\s+{Q}?(.+?){Q}?(?:\s*\((single|ep|album|lp|project|video)\))?$", line, re.I)
        if mm and not re.search(r"https?:|listen|stream|follow|subscribe|click", line, re.I):
            out.append((mm.group(1), mm.group(2), mm.group(3) or "single"))
    return out[:80]


def main():
    news = json.loads(NEWS.read_text(encoding="utf-8")).get("items", []) if NEWS.exists() else []
    radar = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"items": []}
    skp = ROOT / "data/outlet_skip.txt"  # outlets Philip removed: drop their releases too
    gone = {l.strip() for l in skp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if skp.exists() else set()
    radar["items"] = [x for x in radar["items"] if x.get("ok") not in gone]
    news = [it for it in news if it.get("k") not in gone]
    seen = {(norm(x["a"]), norm(x["t"])) for x in radar["items"]}
    rows = list(csv.DictReader(ART.open(encoding="utf-8")))
    fields = list(rows[0].keys())
    have = {norm(r["artist"]): r["key"] for r in rows}
    # Former names (data/aliases.csv) point at the artist's current profile, never at a new one.
    alp = ROOT / "data/aliases.csv"
    if alp.exists():
        for r in csv.DictReader(open(alp, encoding="utf-8")):
            have[norm(r["former"])] = r["key"]
    keys = {r["key"] for r in rows}
    skip = {norm(l) for l in SKIP.read_text(encoding="utf-8").splitlines() if l.strip()} if SKIP.exists() else set()
    added_log = list(csv.DictReader(ADDED.open(encoding="utf-8"))) if ADDED.exists() else []
    new_items, new_artists, roundups = [], [], 0

    def take(artist_s, title, typ, it):
        nonlocal new_artists
        if typ.endswith("|amb"):   # "Title - Artist" or "Artist - Title"? only trust it when one side is an artist we know
            typ = typ[:-4]
            a_known = any(norm(p) in have for p in split_artists(clean(artist_s)))
            t_known = any(norm(p) in have for p in split_artists(clean(title)))
            if t_known and not a_known:
                artist_s, title = title, artist_s
            elif not a_known:
                return
        parts = split_artists(clean(artist_s))
        title = re.split(r"\s+\|\s+|\s*\(@|\s+by\s+[A-Za-z]", title)[0]
        title = clean(re.sub(r"\s*[\(\[]?\s*(ft\.?|feat\.?|featuring)\s+.*$", "", title, flags=re.I))
        if not parts or not title or len(title) > 90 or "?" in title:
            return
        if not plausible(parts[0]) and norm(parts[0]) not in have:
            return
        main_a = parts[0]
        if (norm(main_a), norm(title)) in seen or norm(main_a) in skip:
            return
        k = it.get("k", "")
        key = have.get(norm(main_a))
        if not key:
            if k not in MUSIC or len(new_artists) >= MAX_NEW:
                return
            key = slug(main_a)
            while key in keys:
                key += "x"
            r = {f: "" for f in fields}
            r.update({"key": key, "artist": main_a, "genre": MUSIC[k], "country": COUNTRY.get(k, "")})
            rows.append(r); keys.add(key); have[norm(main_a)] = key
            new_artists.append(main_a)
            added_log.append({"artist": main_a, "key": key, "genre": MUSIC[k], "outlet": it.get("o", ""),
                              "article": it.get("u", ""), "added": datetime.now(timezone.utc).date().isoformat()})
        feats = [have[norm(p)] for p in parts[1:] if norm(p) in have]
        seen.add((norm(main_a), norm(title)))
        new_items.append({"a": main_a, "k": key, "ks": feats, "t": title, "y": kind_of(typ), "d": (it.get("d") or "")[:10],
                          "o": it.get("o", ""), "ok": k, "u": it.get("u", "")})

    for it in news:
        k = it.get("k", "")
        if k not in MUSIC and k not in LISTED_ONLY:
            continue
        t = it.get("t", "")
        if re.search(r"(drops|new releases|new music friday|release radar|submission picks|songs? of the (day|week)|pick of the week|round ?up)", t, re.I):
            if roundups < MAX_ROUNDUPS and it.get("u") and not any(x.get("u") == it["u"] for x in radar["items"]):
                roundups += 1
                for a, ti, ty in from_roundup(get(it["u"])):
                    take(a, ti, ty, it)
                time.sleep(1)
            continue
        hit = from_headline(t, k)
        if hit:
            a, ti, ty = hit
            if k in LISTED_ONLY and norm(split_artists(clean(a))[0] if split_artists(clean(a)) else "") not in have:
                continue
            take(a, ti, ty, it)

    cutoff = (datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)).date().isoformat()
    items = sorted(new_items + [x for x in radar["items"] if (x.get("d") or "9") >= cutoff], key=lambda x: x.get("d", ""), reverse=True)
    blob = json.dumps({"asof": datetime.now(timezone.utc).isoformat(timespec="minutes"), "items": items[:600]},
                      ensure_ascii=False, separators=(",", ":"))
    OUT.write_text(blob, encoding="utf-8")
    SITE.write_text(blob, encoding="utf-8")
    if new_artists:
        with ART.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
        with ADDED.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["artist", "key", "genre", "outlet", "article", "added"]); w.writeheader(); w.writerows(added_log)
    print(f"release radar: {len(new_items)} new releases ({roundups} round-ups read), {len(new_artists)} new artists: {', '.join(new_artists[:40])}")


if __name__ == "__main__":
    main()
