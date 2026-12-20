"""Free mixtapes for artist discographies: site/mixtapes.json {artist key: [{ti, y, as, u, src}]}.

Christian hip-hop had a long free-mixtape era (DatPiff, LiveMixtapes, label sites) that streaming services and
Deezer never carried. Two sources:
- Wikipedia: the "Mixtapes" part of the artist's article or of "<Artist> discography" (tables or bullet lists).
  Hip-Hop artists are read, about 150 a night, each refreshed monthly. Cache: data/mixtapes_wiki.json.
- data/mixtapes.csv: hand-added mixtapes (key,title,year,as,url), for ones Wikipedia doesn't list.
A mixtape released under a former name (data/aliases.csv) shows "as <name>" when the source says so.
Philip (Dec 20): list a mixtape only when it is NOT on streaming. Each title is checked on Deezer's album search
(cache data/mixtapes_stream.json, rechecked monthly); a match by the same artist drops it. Magazine names that
Wikipedia tables put in italics (Billboard, XXL...) are not mixtapes and are dropped, and so are links to other pages.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/mixtapes_wiki.json"
HAND = ROOT / "data/mixtapes.csv"
OUT = ROOT / "site/mixtapes.json"
API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "TorchChartsBot/1.0 (https://torchcharts.com; discographies)"}
BUDGET = int(os.environ.get("MIXTAPE_BUDGET", "150"))
SECONDS = int(os.environ.get("MIXTAPE_SECONDS", "300"))
REFRESH_DAYS = 30
STREAM = ROOT / "data/mixtapes_stream.json"
JUNK = {norm_ for norm_ in ["billboard", "rollingstone", "hiphopdx", "xxl", "rapzilla", "pitchfork", "allmusic", "complex",
        "vibe", "thesource", "jesusfreakhideout", "crossrhythms", "christianitytoday", "newreleasetoday", "cmcentral",
        "rapreviews", "exclaim", "spin", "theguardian", "uproxx", "datpiff", "livemixtapes", "billboard200", "topgospelalbums"]}


def api(params):
    q = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    for a in range(3):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers=UA), timeout=30).read())
            time.sleep(0.4)
            return j
        except Exception:
            time.sleep(4 * (a + 1))
    return None


def wikitext(title):
    j = api({"action": "parse", "page": title, "prop": "wikitext", "redirects": "1"})
    if j is None:
        return None
    if "error" in j:
        return ""
    return ((j.get("parse") or {}).get("wikitext")) or ""


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def plain(t):
    t = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
    t = re.sub(r"\[https?://\S+\s+([^\]]*)\]", r"\1", t)
    for _ in range(3):
        t = re.sub(r"\{\{(?:nowrap|small|nobr)\|([^{}]*)\}\}", r"\1", t, flags=re.I)
        t = re.sub(r"\{\{[^{}]*\}\}", "", t)
    return re.sub(r"\s+", " ", t.replace("'''", "").replace("''", "")).strip(" *|!-–—:;,")


def sections(text, word="mixtape"):
    """Body text of every heading whose name contains word, up to the next heading of the same or higher level."""
    hs = [(m.start(), m.end(), len(m.group(1)), m.group(2)) for m in re.finditer(r"^(={2,6})\s*(.*?)\s*\1\s*$", text, re.M)]
    out = []
    for i, (s, e, lv, name) in enumerate(hs):
        if word in name.lower():
            end = next((h[0] for h in hs[i + 1:] if h[2] <= lv), len(text))
            out.append(text[e:end])
    return out


def year_of(t):
    m = re.search(r"Released:?\s*[^\n|]*?\b((?:19|20)\d\d)\b", t, re.I) or re.search(r"\b((?:19[89]|20[0-3])\d)\b", t)
    return int(m.group(1)) if m else None


def link_of(raw):
    m = re.search(r"''\s*\[\[([^|\]]+)", raw)
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(m.group(1).strip().replace(" ", "_")) if m else ""


def parse(sec, former):
    items, seen = [], set()
    if "{|" in sec:
        chunks = re.split(r"\n\|-", sec)
    else:
        chunks = [l for l in sec.split("\n") if l.lstrip().startswith(("*", "#"))]
    for c in chunks:
        if re.search(r"^\s*!\s*(scope=\"col\"|Title|Year|Album details)", c, re.I | re.M) and "row" not in c:
            continue
        m = re.search(r"''(?!')(.+?)(?<!')''(?!')", c) or re.search(r"'''''(.+?)'''''", c)
        if not m:
            continue
        ti = plain(m.group(1))
        if not (1 < len(ti) <= 90) or norm(ti) in seen or re.match(r"(?i)^(title|details|released|label|format)", ti):
            continue
        seen.add(norm(ti))
        it = {"ti": ti, "y": year_of(c), "src": "Wikipedia"}
        u = link_of(c)
        if u:
            it["u"] = u
        for f in former:
            if re.search(r"\b(?:as|credited (?:to|as))\s+" + re.escape(f) + r"\b", plain(c), re.I):
                it["as"] = f
        items.append(it)
    return items


def relevant(text):
    return bool(re.search(r"rapper|hip[ -]hop", text, re.I) and re.search(r"christian|gospel|reach records|116|holy hip", text, re.I))


def on_streaming(artist, title, cache, today):
    """True if Deezer has an album/EP/single with this title by this artist (so it isn't a free-only mixtape)."""
    key = norm(artist) + "|" + norm(title)
    c = cache.get(key)
    if c and (today - date.fromisoformat(c["t"])).days < REFRESH_DAYS:
        return c["s"]
    q = urllib.parse.urlencode({"q": f'artist:"{artist}" album:"{title}"', "limit": 10})
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.deezer.com/search/album?" + q, headers=UA), timeout=20).read())
        time.sleep(0.15)
    except Exception:
        return c["s"] if c else None
    t = norm(re.sub(r"\s*[\(\[].*?[\)\]]", "", title))
    hit = any(norm((a.get("artist") or {}).get("name")) == norm(artist)
              and (norm(re.sub(r"\s*[\(\[].*?[\)\]]", "", a.get("title") or "")) == t or norm(a.get("title")) == norm(title))
              for a in j.get("data") or [])
    cache[key] = {"t": today.isoformat(), "s": hit}
    return hit


def main():
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    ali = list(csv.DictReader(open(ROOT / "data/aliases.csv", encoding="utf-8"))) if (ROOT / "data/aliases.csv").exists() else []
    FK = {}
    for r in ali:
        FK.setdefault(r["key"], []).append(r["former"])
    wd = ROOT / "data/awards_wd.json"
    WIKI = json.loads(wd.read_text(encoding="utf-8")).get("wiki", {}) if wd.exists() else {}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    today = date.today()
    keys = [k for k, a in arts.items() if a["genre"] == "Hip-Hop" and not a.get("hub")]
    keys.sort(key=lambda k: (k not in WIKI, k in cache))
    t0, done = time.time(), 0
    for k in keys:
        if done >= BUDGET or time.time() - t0 > SECONDS:
            break
        c = cache.get(k)
        if c and (today - date.fromisoformat(c["t"])).days < REFRESH_DAYS:
            continue
        name = arts[k]["artist"]
        known = WIKI.get(k, "").rsplit("/wiki/", 1)[-1].replace("_", " ") if WIKI.get(k) else ""
        tries = [known] if known else [f"{name} (rapper)", f"{name} (musician)", name]
        page, text = "", None
        for t in tries:
            text = wikitext(urllib.parse.unquote(t))
            if text is None:
                break
            if text and not text.lstrip().lower().startswith("#redirect") and (known or relevant(text[:6000])) and "may refer to" not in text[:600]:
                page = t
                break
            text = ""
        if text is None:
            print("mixtapes: Wikipedia unreachable, stopping")
            break
        done += 1
        items = []
        if page:
            for sec in sections(text):
                items += parse(sec, FK.get(k, []))
            dt = wikitext(f"{urllib.parse.unquote(page).split(' (')[0]} discography")
            if dt:
                for sec in sections(dt):
                    items += [x for x in parse(sec, FK.get(k, [])) if norm(x["ti"]) not in {norm(i["ti"]) for i in items}]
        cache[k] = {"t": today.isoformat(), **({"p": page} if page else {}), "m": items}
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    out = {}
    for k, c in cache.items():
        if k in arts and c.get("m"):
            out[k] = list(c["m"])
    if HAND.exists():
        for r in csv.DictReader(open(HAND, encoding="utf-8")):
            k = r["key"].strip()
            if k not in arts or not r.get("title"):
                continue
            l = out.setdefault(k, [])
            l[:] = [x for x in l if norm(x["ti"]) != norm(r["title"])]
            it = {"ti": r["title"].strip(), "y": int(r["year"]) if (r.get("year") or "").strip().isdigit() else None, "src": "TORCH"}
            if (r.get("as") or "").strip():
                it["as"] = r["as"].strip()
            if (r.get("url") or "").strip():
                it["u"] = r["url"].strip()
            l.append(it)
    # Drop magazine names, wrong links, and anything that is on streaming services.
    sc = json.loads(STREAM.read_text(encoding="utf-8")) if STREAM.exists() else {}
    dropped = 0
    for k in list(out):
        keep = []
        for x in out[k]:
            if norm(x["ti"]) in JUNK:
                dropped += 1
                continue
            if x.get("u") and x["src"] == "Wikipedia":
                page = norm(urllib.parse.unquote(x["u"].rsplit("/wiki/", 1)[-1]).split("(")[0])
                if not (page and (page in norm(x["ti"]) or norm(x["ti"]) in page)):
                    x.pop("u")
            names = [arts[k]["artist"]] + FK.get(k, [])
            if any(on_streaming(n, x["ti"], sc, today) for n in names):
                dropped += 1
                continue
            keep.append(x)
        if keep:
            out[k] = keep
        else:
            del out[k]
    STREAM.write_text(json.dumps(sc, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"mixtapes: dropped {dropped} (on streaming or not a mixtape)")
    for l in out.values():
        l.sort(key=lambda x: -(x.get("y") or 0))
        for x in l:
            if not x.get("y"):
                x.pop("y", None)
    # the site reads y as a string date for sorting with the rest of the discography
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"mixtapes: {done} artists read from Wikipedia, {sum(len(v) for v in out.values())} mixtapes for {len(out)} artists")


if __name__ == "__main__":
    main()
