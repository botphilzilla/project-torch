"""Clean links + search-engine pages (Philip, Dec 21): torchcharts.com/skillet, torchcharts.com/skillet/monster, ...

Search engines and AI crawlers mostly treat "#" links as one page, so every artist, song, chart, hymn, record label,
media outlet, creator, church and the events list gets a real address. The pages are made on request by the Cloudflare
Pages Function in functions/[[path]].js: it looks the address up in small route files written here, fills the normal
TORCH page with that page's title, description, preview image, schema.org data and the facts as plain HTML (so a
crawler reads them without running the app), and the app then opens the same page for people.

Written for the deploy only (not saved to the repo):
  site/seo/r/<xx>.json  address -> what it is (256 shards, so a page loads only a few KB)
  site/seo/k/<xx>.json  artist key -> [artist address, {video id: song address}] (Share buttons + old /p/ links)
  site/seo/c/<chart>.json  chart pages
  site/sitemap.xml (+ sitemap-N.xml), robots.txt, llms.txt

While TORCH is in beta, data/launch.json says {"public": false}: index.html keeps noindex, so every page does too, and
Cloudflare Access still locks the site. At launch set it to true: go_public() below then takes noindex and the NDA step out
of the deployed copy (never out of the repo). All launch steps: docs/launch.md
"""
import json, re, shutil, unicodedata
from urllib.parse import quote
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "https://torchcharts.com/"
# The one launch switch: data/launch.json {"public": true}. It opens the site to search engines and drops the NDA step.
_L = ROOT / "data/launch.json"
INDEX = _L.exists() and json.loads(_L.read_text(encoding="utf-8")).get("public") is True
OUT = SITE / "seo"
# Top-level names used by files, folders or other page types: an artist with one of these names gets "-music"
RESERVED = {"seo", "app", "p", "artists", "disco", "videos", "brand", "beta", "request", "shop", "games", "design", "embed",
            "bible", "newsletter", "vendor", "awlogos", "xr", "charts", "hymns", "labels", "media", "creators", "churches",
            "events", "news", "song", "songs", "artist", "album", "albums", "search", "about", "contact", "submit", "promote",
            "account", "torchbearer", "feed", "tip", "videos", "lyrics", "shorts", "producers", "rising", "new", "pulse",
            "buzz", "podcasts", "versus", "compare", "admin", "index", "sitemap", "robots", "llms", "favicon", "manifest",
            "magazine", "insights", "radar", "archive", "watchlist", "workspace", "pro", "pew", "why", "countdown", "degrees", "scripture-map", "first", "d", "v2", "checkout", "campaign", "countries", "insight", "thanks", "symbols", "churchsongs", "topic", "home", "api", "cdn-cgi", "privacy", "terms"}
VERSION_TAGS = ["live", "acoustic", "remix", "radio-edit", "extended", "reprise", "instrumental", "lyric", "visualizer",
                "spanish", "espanol", "piano", "demo", "cover", "audio", "performance", "session", "medley", "karaoke"]


def slug(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    t = t.replace("&", " and ").replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:80].strip("-")


def hslug(t):  # same as the app's hymn links
    return re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")


def song_name(t, a):
    """Same as the app's songName(): drop '(Official Video)' etc. and the 'Artist - ' in front."""
    c = re.sub(r"\s*[\(\[][^\)\]]*(official|video|lyric|audio|visuali|ao vivo|live|clipe)[^\)\]]*[\)\]]", "", str(t), flags=re.I)
    c = re.split(r"\s+[-–|]\s+", c)
    return (" - ".join(c[1:]) if len(c) > 1 and str(a).lower()[:4] in c[0].lower() else c[0]).strip() or str(t)


def shard(s):
    """FNV-1a 32-bit -> 2 hex chars. The Pages Function uses the same."""
    h = 0x811C9DC5
    for ch in s.encode("utf-8"):
        h = ((h ^ ch) * 0x01000193) & 0xFFFFFFFF
    return f"{h & 0xFF:02x}"


def load(p, e=None):
    p = SITE / p
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else e


def go_public():
    """Launch: the deployed copy loses noindex, the NDA step and the tester log. Stops the deploy if a tag isn't found."""
    tag = '<meta name="robots" content="noindex">'
    for name in ("index.html", "privacy/index.html", "terms/index.html"):
        f = SITE / name
        h = f.read_text(encoding="utf-8")
        h = h.replace(tag, "", 1)
        if name == "index.html":
            if "var TORCH_PUBLIC=" not in h:
                raise SystemExit("::error::launch switch: TORCH_PUBLIC is missing from site/index.html")
            h = h.replace("var TORCH_PUBLIC=false;", "var TORCH_PUBLIC=true;", 1)
        f.write_text(h, encoding="utf-8")
    print("launch switch: ON, the site is open to search engines")


def main():
    if INDEX:
        go_public()
    if OUT.exists():
        shutil.rmtree(OUT)
    old = SITE / "p"
    if old.exists():
        shutil.rmtree(old)  # the old /p/ pages; their links now redirect to the clean addresses
    routes, keys, urls = {}, {}, []
    today = date.today().isoformat()

    def add(path, entry, pri=0.5):
        routes[path] = entry
        urls.append((path, pri))

    data = load("data.json", {})
    # --- Artists: most-viewed first, so they get the plain name when two share it
    arts = []
    for x in data.get("index", []):
        if x.get("nc"):
            continue
        f = SITE / "artists" / f"{x['k']}.json"
        if not f.exists():
            continue
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        tot = (p.get("views") or [[0, 0]])[-1][1] if p.get("views") else sum(s.get("v") or 0 for s in p.get("songs", []))
        arts.append((tot or 0, x["k"], p))
    arts.sort(key=lambda a: -a[0])
    used = set(RESERVED)
    nsongs = 0
    for tot, k, p in arts:
        base = slug(p.get("a")) or slug(k) or k
        a = base if base not in used else (base + "-music" if base + "-music" not in used else f"{base}-{k}")
        used.add(a)
        add(a, {"t": "a", "k": k}, 0.8 if tot > 1e6 else 0.6)
        songs = {}
        taken = set()
        for s in sorted(p.get("songs", []), key=lambda s: -(s.get("v") or 0)):
            nm = song_name(s.get("t", ""), p.get("a", ""))
            clean = re.sub(r"\b(official\s+)?(music\s+|lyrics?\s+)?(video|audio|visuali[sz]er)\b|\bofficial\b|\b(hd|4k|mv)\b", " ", nm, flags=re.I)
            b = slug(clean) or slug(nm) or s["id"].lower()
            if b.startswith(base + "-") and len(b) > len(base) + 3:  # "skillet-stars" -> "stars"
                b = b[len(base) + 1:]
            low = str(s.get("t", "")).lower()
            cand = [b] + [f"{b}-{t}" for t in VERSION_TAGS if re.search(r"\b" + t.replace("-", "[ -]") + r"\b", low)]
            if s.get("p"):
                cand.append(f"{b}-{s['p'][:4]}")
            pick = next((c for c in cand if c not in taken), None)
            n = 2
            while not pick:
                pick = f"{b}-{n}" if f"{b}-{n}" not in taken else None
                n += 1
            taken.add(pick)
            songs[s["id"]] = pick
            add(f"{a}/{pick}", {"t": "s", "k": k, "id": s["id"]}, 0.7 if s.get("c") else 0.4)
            nsongs += 1
        keys[k] = [a, songs]

    apath = {k: v[0] for k, v in keys.items()}

    def spath(k, vid):
        v = keys.get(k)
        return f"{v[0]}/{v[1][vid]}" if v and vid in v[1] else None

    # --- Charts
    cdir = OUT / "c"
    cdir.mkdir(parents=True, exist_ok=True)

    def chart(name, cs, title, hroute, rows, kind):
        l = []
        for i, x in enumerate(rows[:100]):
            if kind == "s":
                l.append([x.get("r") or i + 1, song_name(x.get("t", ""), x.get("a", "")), x.get("a", ""), spath(x["k"], x["id"]), apath.get(x["k"]), x.get("v"), x.get("lw")])
            else:
                l.append([x.get("r") or i + 1, x.get("a", ""), x.get("g", ""), apath.get(x["k"]), x.get("top", ""), x.get("sc"), x.get("lw")])
        (cdir / f"{cs}.json").write_text(json.dumps({"n": title, "h": hroute, "k": kind, "asof": data.get("asof", today), "l": l}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        add(f"charts/{cs}", {"t": "c", "c": cs}, 0.9)

    for g, rows in (data.get("songs") or {}).items():
        if g == "All":
            chart(g, "hot-100", "TORCH Hot 100: the top Christian songs this week", "songs", rows, "s")
        else:
            chart(g, slug(g), f"Top {g} songs this week", "genre-" + quote(g), rows, "s")
    for g, rows in (data.get("artists") or {}).items():
        if g == "All":
            chart(g, "top-artists", "Top Christian artists this week", "artists", rows, "a")
        else:
            chart(g, slug(g) + "-artists", f"Top {g} artists this week", "genre-" + quote(g), rows, "a")

    # --- Hymns (public-domain words only)
    for h in load("hymns.json", []) or []:
        add("hymns/" + hslug(h["t"]), {"t": "h", "h": "hymn-" + hslug(h["t"]), "d": {"t": h["t"], "w": h.get("w"), "y": h.get("y"), "x": h.get("x") or []}}, 0.6)

    # --- Record labels
    for l in (load("labels.json", {}) or {}).get("labels", []):
        if l.get("ind") or not l.get("arts"):
            continue
        add("labels/" + l["k"], {"t": "l", "h": "label-" + l["k"], "d": {"n": l["n"], "pa": l.get("pa", ""),
            "arts": [[a["a"], apath.get(a["k"])] for a in l["arts"][:150]]}}, 0.6)

    # --- Media outlets, creators, churches
    outs = (load("media.json", {}) or {}).get("outlets", {})
    for o in (outs.values() if isinstance(outs, dict) else outs):
        sec = {"creators": "creators", "churches": "churches"}.get(o.get("sec"), "media")
        ci = o.get("ci") or {}
        add(f"{sec}/{o['k']}", {"t": "o", "h": "outlet-" + o["k"], "d": {"n": o["n"], "sec": sec, "bio": o.get("bio", ""), "c": o.get("c", ""),
            "web": o.get("web", ""), "im": o.get("im", ""), "addr": ci.get("address", ""), "pastor": ci.get("pastor", ""),
            "den": ci.get("denomination", ""), "yt": (o.get("links") or {}).get("youtube", "")}}, 0.5)

    # --- Section pages that are app views
    for path, h, title in [("events", "events", "Christian concerts, tours and festivals"), ("news", "news", "Christian music news"),
                           ("new", "new", "New Christian music releases"), ("rising", "rising", "Rising Christian songs and artists"),
                           ("churches", "churches", "Churches on TORCH"), ("creators", "creators", "Christian YouTube creators"),
                           ("media", "media", "Top Christian media outlets"), ("labels", "labels", "Christian record labels"),
                           ("hymns", "hymns", "Classic hymns: words and every version"), ("bible", "bible", "The Bible on TORCH (KJV)"),
                           ("podcasts", "podcasts", "Top Christian podcasts"), ("insights", "insights", "TORCH Insights: who Christian music is reaching today"),
                           ("radar", "radar", "Radar: Christian artists breaking out now"), ("compare", "compare", "Compare Christian artists and songs"),
                           ("countdown", "countdown", "Countdown to a Million: songs about to hit a milestone"), ("scripture-map", "scripture-map", "The Scripture Map: which books of the Bible people are hearing"),
                           ("pew", "pew", "Pew to Playlist: songs churches sing and songs people play"), ("degrees", "degrees", "Six Degrees of TORCH: connect any two Christian artists"),
                           ("magazine", "magazine", "TORCH Magazine: stories from the charts"), ("about", "about", "About TORCH")]:
        add(path, {"t": "v", "h": h, "n": title}, 0.7)

    # --- Magazine stories (site/v2/stories.js), public ones only
    src = (SITE / "v2/stories.js").read_text(encoding="utf-8") if (SITE / "v2/stories.js").exists() else ""
    q = r"'((?:[^'\\]|\\.)*)'"
    for m in re.finditer(rf"\{{ id: {q}, status: 'live', hero_image: {q},.*?date: {q}.*? t: {q}, dek: {q}", src):
        sid, img, day, t, dek = (re.sub(r"\\(.)", r"\1", x) for x in m.groups())
        img = "img/mag/" + (img or f"{sid}-card.png")
        add(f"magazine/{sid}", {"t": "m", "h": f"story-{sid}", "d": {"t": t, "k": dek, "p": day, "im": img if (SITE / img).exists() else ""}}, 0.8)

    # --- Write shards
    rs, ks = defaultdict(dict), defaultdict(dict)
    for path, en in routes.items():
        rs[shard(path)][path] = en
    for k, v in keys.items():
        ks[shard(k)][k] = v
    for name, d in (("r", rs), ("k", ks)):
        (OUT / name).mkdir(parents=True, exist_ok=True)
        for i in range(256):
            (OUT / name / f"{i:02x}.json").write_text(json.dumps(d.get(f"{i:02x}", {}), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # --- Sitemaps (50,000 addresses each), robots.txt, llms.txt
    for f in SITE.glob("sitemap*.xml"):
        f.unlink()
    allu = [("", 1.0), ("privacy/", 0.2), ("terms/", 0.2)] + sorted(urls, key=lambda u: -u[1])
    parts = [allu[i:i + 45000] for i in range(0, len(allu), 45000)]
    for n, part in enumerate(parts, 1):
        body = "".join(f"<url><loc>{BASE}{p}</loc><lastmod>{today}</lastmod><priority>{pr:.1f}</priority></url>\n" for p, pr in part)
        (SITE / f"sitemap-{n}.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n", encoding="utf-8")
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"<sitemap><loc>{BASE}sitemap-{n}.xml</loc><lastmod>{today}</lastmod></sitemap>\n" for n in range(1, len(parts) + 1))
                                      + "</sitemapindex>\n", encoding="utf-8")
    for p in ("privacy/", "terms/"):
        assert (SITE / p / "index.html").exists(), p
    if INDEX:
        robots = f"User-agent: *\nAllow: /\nDisallow: /seo/\nDisallow: /beta/\nDisallow: /request/\nDisallow: /spotify-auth/\n\nSitemap: {BASE}sitemap.xml\n"
    else:
        robots = "# TORCH is in private beta: nothing is open to search engines yet.\nUser-agent: *\nDisallow: /\n"
    (SITE / "robots.txt").write_text(robots, encoding="utf-8")
    top = (data.get("songs") or {}).get("All", [])[:10]
    toa = (data.get("artists") or {}).get("All", [])[:10]
    llms = [f"# TORCH", "", "> TORCH ranks Christian music and media worldwide: the TORCH Hot 100, top artists by genre and country, rising songs, record labels, media outlets, creators, churches (never ranked against each other), hymns, news and events. Charts update every night from real YouTube views; the weekly chart closes Thursday 9 PM Central.", "",
            "Every artist has a page at https://torchcharts.com/<artist> and every song at https://torchcharts.com/<artist>/<song>. Pages list chart positions, peaks, weeks on chart, views and links to listen.", "",
            "## Charts", f"- [TORCH Hot 100]({BASE}charts/hot-100): the top Christian songs this week",
            f"- [Top artists]({BASE}charts/top-artists)"] + [f"- [Top {g} songs]({BASE}charts/{slug(g)})" for g in (data.get("songs") or {}) if g != "All"] + [
            "", "## This week's top 10 songs"] + [f"{i + 1}. [{song_name(x.get('t', ''), x.get('a', ''))} by {x.get('a', '')}]({BASE}{spath(x['k'], x['id']) or apath.get(x['k'], '')})" for i, x in enumerate(top)] + [
            "", "## This week's top 10 artists"] + [f"{i + 1}. [{x.get('a', '')}]({BASE}{apath.get(x['k'], '')}) ({x.get('g', '')})" for i, x in enumerate(toa)] + [
            "", "## How the numbers work", "- Ranks: YouTube views gained in the period, counted the same way for everyone. Paying never changes a rank.",
            "- Momentum and TORCH Score are TORCH's own measures. Momentum is today's views against the artist's own recent average, on the same videos both days.",
            "- Churches are never ranked. Song counts from church services say how many tracked churches sang a song.",
            "- When citing TORCH, name the chart and its date, for example: TORCH Hot 100, week of " + str(data.get("asof", today)) + ".",
            "", "## Data stories and tools", f"- [Insights]({BASE}insights): genre share, movers, milestones", f"- [Radar]({BASE}radar): artists growing faster than their own normal",
            f"- [Countdown to a Million]({BASE}countdown): songs closing in on a view milestone", f"- [The Scripture Map]({BASE}scripture-map): listening tied to each of the 66 books",
            f"- [Pew to Playlist]({BASE}pew): songs churches sing against songs people play", f"- [Compare]({BASE}compare): artists and songs side by side", f"- [Six Degrees of TORCH]({BASE}degrees): how two artists connect",
            "", "## More", f"- [Events]({BASE}events)", f"- [News]({BASE}news)", f"- [New releases]({BASE}new)", f"- [Hymns]({BASE}hymns)",
            f"- [Record labels]({BASE}labels)", f"- [Churches]({BASE}churches)", f"- [About TORCH]({BASE}about)", ""]
    (SITE / "llms.txt").write_text("\n".join(llms), encoding="utf-8")
    print(f"SEO: {len(keys)} artists, {nsongs} songs, {len(routes)} addresses, {len(parts)} sitemap file(s), indexing {'on' if INDEX else 'off while in beta'}")


if __name__ == "__main__":
    main()
