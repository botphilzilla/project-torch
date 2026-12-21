"""Record label logos and social links from every open source we have (Philip, Dec 21).

For each label with a roster on TORCH (biggest roster first), this gathers:
  - Wikidata (item found by label_logos.py): X, Instagram, Facebook, YouTube, TikTok, Bandcamp, SoundCloud,
    website, MusicBrainz and Discogs label ids.
  - MusicBrainz label (exact-name match, or the Wikidata id): its url links (homepage, socials, a Commons logo).
  - Discogs label (exact-name match, or the Wikidata id): its url list (website and socials only; no images,
    no profile text, so only CC0 facts are kept).
  - The label's own website: social links on the page, and logo candidates (a header <img> with "logo" in
    it, the apple-touch-icon, then og:image).
A name with more than one exact match on MusicBrainz or Discogs is skipped: a wrong label is worse than none.
-> data/label_info.json {key: {t, mb, dc, ws, so: {ig, x, fb, yt, tt, bc, sc}, lc: [logo urls, best first]}}
label_logos.py merges it into site/labels.json. Stops after LABELS_SECONDS; each label is redone after 60 days.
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
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site/labels.json"
LOGOS = ROOT / "data/label_logos.json"
OUT = ROOT / "data/label_info.json"
SECONDS = int(os.environ.get("LABELS_SECONDS", "1200"))
UA = "TORCHCharts/1.0 ( https://torchcharts.com )"
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
TOKEN = os.environ.get("DISCOGS_TOKEN", "")
KEY, SECRET = os.environ.get("DISCOGS_KEY", ""), os.environ.get("DISCOGS_SECRET", "")
DAUTH = ("Discogs token=" + TOKEN) if TOKEN else (f"Discogs key={KEY}, secret={SECRET}" if KEY and SECRET else "")
LAST = {}
SKIP_SITES = ("distrokid", "tunecore", "cdbaby", "spotify", "apple.com", "deezer", "amazon", "linktr.ee", "wikipedia", "discogs", "musicbrainz", "youtube.com", "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com", "bandcamp.com", "soundcloud.com")


def load(p, d):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return d


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(records|recordings|music|group|entertainment|label|inc|llc|ltd|the)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def fetch(u, host, gap, headers=None, raw=False, tries=3):
    for a in range(tries):
        wait = gap - (time.time() - LAST.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        LAST[host] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, **(headers or {})}), timeout=20)
            b = r.read(1_500_000)
            return (b.decode("utf-8", "ignore"), r.geturl()) if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 410, 401):
                return None
            time.sleep(15 if e.code in (429, 503) else 3 * (a + 1))
        except Exception:  # noqa: BLE001
            time.sleep(3 * (a + 1))
    return None


# Social links: (network, pattern that captures the handle)
NETS = [
    ("ig", r"instagram\.com/([A-Za-z0-9._]{2,30})"),
    ("x", r"(?:twitter|x)\.com/(?!intent|share|home|search|hashtag)([A-Za-z0-9_]{2,15})"),
    ("fb", r"facebook\.com/(?!sharer|share|dialog|plugins|tr\b|events|groups)(?:pg/)?([A-Za-z0-9.\-]{3,80})"),
    ("yt", r"youtube\.com/((?:channel/UC[\w-]{22})|(?:@[\w.\-]{2,60})|(?:c/[\w.\-]{2,60})|(?:user/[\w.\-]{2,60}))"),
    ("tt", r"tiktok\.com/@([A-Za-z0-9._]{2,30})"),
    ("bc", r"([a-z0-9\-]{2,60})\.bandcamp\.com"),
    ("sc", r"soundcloud\.com/([A-Za-z0-9_\-]{2,60})"),
]
BAD = {"p", "reel", "explore", "accounts", "watch", "embed", "home", "profile.php", "pages", "people", "share", "intent", "www", "about", "legal", "privacy"}


def socials(urls, so):
    for u in urls:
        for k, pat in NETS:
            if k in so:
                continue
            m = re.search(pat, u or "", re.I)
            if m and m.group(1).lower() not in BAD:
                so[k] = m.group(1).rstrip(".")


def wikidata(qids, info):
    props = {"P2002": "x", "P2003": "ig", "P2013": "fb", "P2397": "yt", "P7085": "tt", "P3283": "bc", "P3040": "sc"}
    q = list(qids)
    for i in range(0, len(q), 50):
        e = fetch("https://www.wikidata.org/w/api.php?" + urllib.parse.urlencode({"action": "wbgetentities", "ids": "|".join(q[i:i + 50]), "props": "claims", "format": "json"}), "wd", 0.5)
        for qid, ent in ((e or {}).get("entities") or {}).items():
            k = qids[qid]
            cl = ent.get("claims") or {}
            val = lambda p: next((c["mainsnak"]["datavalue"]["value"] for c in cl.get(p, []) if c["mainsnak"].get("datavalue")), "")  # noqa: E731
            r = info.setdefault(k, {})
            so = r.setdefault("so", {})
            for p, n in props.items():
                v = val(p)
                if v and n not in so:
                    so[n] = ("channel/" + v) if n == "yt" else v
            r["mb"] = r.get("mb") or val("P966")
            r["dc"] = r.get("dc") or val("P1955")
            r["ws"] = r.get("ws") or val("P856")


def musicbrainz(name, r):
    mid = r.get("mb")
    if not mid:
        j = fetch("https://musicbrainz.org/ws/2/label?" + urllib.parse.urlencode({"query": 'label:"' + name + '"', "fmt": "json", "limit": "10"}), "mb", 1.1)
        if j is None:
            return
        ex = [x for x in j.get("labels") or [] if norm(x.get("name")) == norm(name) and int(x.get("score", 0)) >= 90]
        if len(ex) != 1:
            return
        mid = ex[0]["id"]
    j = fetch(f"https://musicbrainz.org/ws/2/label/{mid}?inc=url-rels&fmt=json", "mb", 1.1)
    if not j:
        return
    r["mb"] = mid
    urls = []
    for rel in j.get("relations") or []:
        u = ((rel.get("url") or {}).get("resource")) or ""
        t = rel.get("type", "")
        if t == "logo" and "commons.wikimedia.org" in u:
            f = u.split("File:")[-1]
            r.setdefault("lc_mb", "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(urllib.parse.unquote(f)) + "?width=240")
        elif t == "official homepage" and not r.get("ws"):
            r["ws"] = u
        elif t == "discogs" and not r.get("dc"):
            m = re.search(r"/label/(\d+)", u)
            if m:
                r["dc"] = m.group(1)
        urls.append(u)
    socials(urls, r.setdefault("so", {}))


def discogs(name, r):
    if not DAUTH:
        return
    hd = {"Authorization": DAUTH}
    did = r.get("dc")
    if not did:
        j = fetch("https://api.discogs.com/database/search?" + urllib.parse.urlencode({"type": "label", "q": name, "per_page": "10"}), "dc", 1.1, hd)
        if j is None:
            return
        ex = [x for x in j.get("results") or [] if norm(re.sub(r"\s*\(\d+\)$", "", x.get("title", ""))) == norm(name)]
        if len(ex) != 1:
            return
        did = str(ex[0]["id"])
    j = fetch(f"https://api.discogs.com/labels/{did}", "dc", 1.1, hd)
    if not j:
        return
    r["dc"] = str(did)
    urls = j.get("urls") or []
    socials(urls, r.setdefault("so", {}))
    if not r.get("ws"):
        r["ws"] = next((u for u in urls if u.startswith("http") and not any(s in u.lower() for s in SKIP_SITES)), "")


def website(r):
    ws = r.get("ws")
    if not ws or not ws.startswith("http"):
        return
    got = fetch(ws, "site:" + urllib.parse.urlparse(ws).netloc, 0, {"User-Agent": BROWSER, "Accept": "text/html"}, raw=True, tries=1)
    if not got:
        return
    page, final = got
    abs_ = lambda u: urllib.parse.urljoin(final, html.unescape(u.strip()))  # noqa: E731
    socials([abs_(u) for u in re.findall(r'href=["\']([^"\']+)["\']', page)], r.setdefault("so", {}))
    lc = []
    head = page[: page.lower().find("</header>") + 9] if "</header>" in page.lower() else page[:60000]
    for tag in re.findall(r"<img\b[^>]*>", head, re.I):
        if re.search(r"logo", tag, re.I):
            m = re.search(r'\s(?:src|data-src)=["\']([^"\']+)["\']', tag, re.I)
            if m and not m.group(1).startswith("data:"):
                lc.append(abs_(m.group(1)))
                break
    for pat in (r'<link[^>]+rel=["\']apple-touch-icon[^"\']*["\'][^>]*>', r'<meta[^>]+property=["\']og:image["\'][^>]*>'):
        for tag in re.findall(pat, page, re.I)[:1]:
            m = re.search(r'(?:href|content)=["\']([^"\']+)["\']', tag, re.I)
            if m:
                lc.append(abs_(m.group(1)))
    r["lc_site"] = [u for u in lc if u.startswith("https://")][:3]


def main():
    if not SITE.exists():
        return
    labs = [l for l in json.loads(SITE.read_text(encoding="utf-8"))["labels"] if not l.get("ind") and l.get("arts") and l.get("pg", 1)]
    labs.sort(key=lambda l: -len(l["arts"]))
    logos = load(LOGOS, {})
    info = load(OUT, {})
    hand = {}
    hp = ROOT / "data/label_logos.csv"
    if hp.exists():
        hand = {r["label"].strip().lower(): r for r in csv.DictReader(open(hp, encoding="utf-8")) if r.get("label")}
    redo = (date.today() - timedelta(days=60)).isoformat()
    todo = [l for l in labs if (info.get(l["k"]) or {}).get("t", "") < redo]
    # Wikidata socials for every label with an item, in batches of 50
    qids = {(logos.get(l["k"]) or {}).get("q"): l["k"] for l in todo if (logos.get(l["k"]) or {}).get("q")}
    qids.pop(None, None)
    fresh = {}
    wikidata(qids, fresh)
    t0, n = time.time(), 0
    for l in todo:
        if time.time() - t0 > SECONDS:
            break
        r = fresh.get(l["k"], {})
        r.setdefault("so", {})
        r["ws"] = r.get("ws") or (hand.get(l["n"].lower()) or {}).get("website", "").strip() or (logos.get(l["k"]) or {}).get("ws", "")
        musicbrainz(l["n"], r)
        discogs(l["n"], r)
        website(r)
        r["lc"] = [u for u in [r.pop("lc_mb", "")] + r.pop("lc_site", []) if u]
        r["so"] = {k: v for k, v in r["so"].items() if v}
        r = {k: v for k, v in r.items() if v}
        r["t"] = date.today().isoformat()
        info[l["k"]] = r
        n += 1
        if n % 50 == 0:
            OUT.write_text(json.dumps(info, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    OUT.write_text(json.dumps(info, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    have = [info.get(l["k"]) or {} for l in labs]
    print(f"label info: {n} labels checked this run, {len(todo) - n} left; {sum(1 for x in have if x.get('so'))} with socials, "
          f"{sum(1 for x in have if x.get('lc'))} with a logo found, {sum(1 for x in have if x.get('ws'))} with a website (of {len(labs)})")


if __name__ == "__main__":
    main()
