"""Static pages for search engines and link previews, plus sitemap.xml and robots.txt.

The site itself is one page with #routes, which search engines don't index one by one. This
writes a small real page for each artist, hymn, record label, media outlet and the events list
under site/p/, with its own title, description, Open Graph tags and schema.org JSON-LD, and a
button into the full page on Torch.

While Torch is in beta (INDEX = False) the pages carry noindex like the main site. Flip INDEX
to True once the domain is live and set BASE to it.
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "https://botphilzilla.github.io/project-torch/"
INDEX = False
OUT = SITE / "p"


def e(s):
    return html.escape(str(s or ""), quote=True)


def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", str(t).lower()).strip("-")


def fmt(n):
    n = n or 0
    for d, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if n >= d:
            return f"{n / d:.1f}".rstrip("0").rstrip(".") + s
    return str(int(n))


CSS = """body{margin:0;background:#0F172A;color:#F8FAFC;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:#FFB800}.w{max-width:860px;margin:0 auto;padding:22px 20px 60px}header{display:flex;align-items:center;gap:10px;margin-bottom:26px}
header img{height:34px}header b{font-size:22px;letter-spacing:.06em}h1{font-size:40px;line-height:1.1;margin:0 0 8px}
.by{color:#A3AEC2}.go{display:inline-block;margin:18px 0 26px;padding:12px 22px;border-radius:99px;background:linear-gradient(120deg,#FF3366,#FF6600 50%,#FFB800);color:#1a0f05;font-weight:700;text-decoration:none}
ol,ul{padding-left:22px}li{margin:6px 0}.hst{white-space:pre-line;margin:0 0 16px}"""


def page(path, title, desc, body, hash_, ld=None, image=None):
    url = BASE + "p/" + path
    img = image or BASE + "brand/og-image.png"
    depth = "../" * (path.count("/") + 1)
    robots = "" if INDEX else '<meta name="robots" content="noindex">'
    lds = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ""
    doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} | TORCH</title><meta name="description" content="{e(desc)}">{robots}<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="TORCH"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:image" content="{e(img)}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{depth}brand/favicon.svg" type="image/svg+xml"><meta name="theme-color" content="#0F172A"><style>{CSS}</style>{lds}</head>
<body><div class="w"><header><a href="{depth}"><img src="{depth}brand/torch-logo-white.svg" alt="TORCH"></a></header>
{body}<p><a class="go" href="{depth}#{e(hash_)}">Open on TORCH</a></p></div></body></html>"""
    f = OUT / path
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(doc, encoding="utf-8")
    return url


def main():
    urls = [BASE]
    data = json.loads((SITE / "data.json").read_text(encoding="utf-8"))
    events = json.loads((SITE / "events.json").read_text(encoding="utf-8")).get("events", []) if (SITE / "events.json").exists() else []
    ev_by = {}
    for ev in events:
        for k in [ev.get("k")] + (ev.get("ks") or []):
            if k:
                ev_by.setdefault(k, []).append(ev)

    def mevent(ev):
        return {"@type": "MusicEvent", "name": (ev.get("tour") or ev["a"]), "startDate": ev["d"] + (("T" + ev["tm"]) if ev.get("tm") else ""),
                "location": {"@type": "Place", "name": ev.get("v") or ev.get("c"), "address": ", ".join(x for x in (ev.get("c"), ev.get("r"), ev.get("cn")) if x)},
                "performer": {"@type": "MusicGroup", "name": ev["a"]}, **({"url": ev["u"]} if ev.get("u") else {})}

    # Artists with a channel or songs.
    n = 0
    for x in data["index"]:
        if x.get("nc"):
            continue
        f = SITE / "artists" / f"{x['k']}.json"
        if not f.exists():
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        songs = sorted(p.get("songs", []), key=lambda s: -(s.get("v") or 0))[:15]
        charts = [f"#{c['now']} on {e(name)}" for name, c in (p.get("charts") or {}).items() if c.get("now")]
        where = " from " + p["c"] if p.get("c") else ""
        desc = f"{p['a']} is a {p.get('s') or p.get('g')} artist{where} on TORCH, the Christian music charts. Chart positions, top songs and views."
        evs = ev_by.get(x["k"], [])[:10]
        body = f"<h1>{e(p['a'])}</h1><p class='by'>{e(p.get('s') or p.get('g'))}{' · ' + e(p['c']) if p.get('c') else ''}</p>"
        if charts:
            body += "<p>This week: " + ", ".join(charts) + "</p>"
        if songs:
            body += "<h2>Top songs</h2><ol>" + "".join(f"<li><a href='https://www.youtube.com/watch?v={e(s['id'])}'>{e(s['t'])}</a> <span class='by'>{fmt(s.get('v'))} views</span></li>" for s in songs) + "</ol>"
        if evs:
            body += "<h2>Upcoming shows</h2><ul>" + "".join(f"<li>{e(ev['d'])}: {e(ev.get('v') or '')}, {e(ev.get('c') or '')} {e(ev.get('r') or '')}</li>" for ev in evs) + "</ul>"
        ld = {"@context": "https://schema.org", "@type": "MusicGroup", "name": p["a"], "genre": p.get("s") or p.get("g"),
              **({"foundingLocation": {"@type": "Place", "name": p["c"]}} if p.get("c") else {}),
              **({"sameAs": [p["ch"]]} if p.get("ch") else {}),
              "track": [{"@type": "MusicRecording", "name": s["t"], "url": f"https://www.youtube.com/watch?v={s['id']}"} for s in songs[:10]],
              **({"event": [mevent(ev) for ev in evs]} if evs else {})}
        urls.append(page(f"artist/{x['k']}.html", f"{p['a']}: songs, charts and stats", desc, body, "artist-" + x["k"], ld, ("https://yt3.googleusercontent.com/" + p["im"] + "=s400-c-k-c0x00ffffff-no-rj") if p.get("im") else None))
        n += 1

    # Hymns.
    hymns = json.loads((SITE / "hymns.json").read_text(encoding="utf-8"))
    for h in hymns:
        words = "".join(f"<p class='hst'>{'<em>' if t == 'r' else ''}{e(s)}{'</em>' if t == 'r' else ''}</p>" for t, s in (h.get("x") or []))
        body = f"<h1>{e(h['t'])}</h1><p class='by'>Words by {e(h['w'])}, {h['y']}. Public domain.</p>{words}"
        ld = {"@context": "https://schema.org", "@type": "MusicComposition", "name": h["t"], "lyricist": {"@type": "Person", "name": h["w"]}, "datePublished": str(h["y"]),
              "lyrics": {"@type": "CreativeWork", "text": "\n\n".join(s for _, s in (h.get("x") or []))}}
        urls.append(page(f"hymn/{slug(h['t'])}.html", f"{h['t']}: hymn words and every version", f"Full public-domain words of {h['t']} ({h['w']}, {h['y']}) and every version on TORCH, ranked by views.", body, "hymn-" + slug(h["t"]), ld))

    # Record labels.
    lp = SITE / "labels.json"
    if lp.exists():
        for l in json.loads(lp.read_text(encoding="utf-8")).get("labels", []):
            if l.get("ind") or not l.get("arts"):
                continue
            body = f"<h1>{e(l['n'])}</h1><p class='by'>Record label{' · part of ' + e(l['pa']) if l.get('pa') else ''}</p><h2>Artists</h2><ul>" + "".join(f"<li><a href='../artist/{e(a['k'])}.html'>{e(a['a'])}</a></li>" for a in l["arts"][:100]) + "</ul>"
            ld = {"@context": "https://schema.org", "@type": "Organization", "name": l["n"], **({"parentOrganization": {"@type": "Organization", "name": l["pa"]}} if l.get("pa") else {})}
            urls.append(page(f"label/{l['k']}.html", f"{l['n']}: artists and chart insights", f"{l['n']} on TORCH: its {len(l['arts'])} artists, songs on the Christian music charts and label insights.", body, "label-" + l["k"], ld))

    # Media outlets, creators and churches.
    mp = SITE / "media.json"
    if mp.exists():
        outs = json.loads(mp.read_text(encoding="utf-8")).get("outlets", {})
        for o in (outs.values() if isinstance(outs, dict) else outs):
            kind = {"creators": "Christian YouTube creator", "churches": "Church"}.get(o.get("sec"), "Christian media outlet")
            ci = o.get("ci") or {}
            body = f"<h1>{e(o['n'])}</h1><p class='by'>{e(kind)}{' · ' + e(o['c']) if o.get('c') else ''}</p><p>{e(o.get('bio'))}</p>"
            if ci.get("address"):
                body += f"<p>Address: {e(ci['address'])}</p>"
            if ci.get("pastor"):
                body += f"<p>Senior pastor: {e(ci['pastor'])}</p>"
            typ = "Church" if o.get("sec") == "churches" else "Organization"
            ld = {"@context": "https://schema.org", "@type": typ, "name": o["n"], "description": o.get("bio", ""),
                  **({"url": "https://" + o["web"]} if o.get("web") else {}), **({"address": ci["address"]} if ci.get("address") else {})}
            urls.append(page(f"outlet/{o['k']}.html", f"{o['n']}: {kind.lower()} stats", (o.get("bio") or kind)[:155], body, "outlet-" + o["k"], ld))

    # Events list.
    if events:
        body = "<h1>Christian concerts, tours and festivals</h1><ul>" + "".join(f"<li>{e(ev['d'])}: <strong>{e(ev['a'])}</strong>{' – ' + e(ev['tour']) if ev.get('tour') else ''}, {e(ev.get('v') or '')} {e(ev.get('c') or '')} {e(ev.get('r') or '')}</li>" for ev in events[:400]) + "</ul>"
        ld = {"@context": "https://schema.org", "@graph": [mevent(ev) for ev in events[:200]]}
        urls.append(page("events.html", "Christian concerts, tours and festivals", f"{len(events)} upcoming Christian concerts and tours: dates, venues and cities.", body, "events", ld))

    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(f"<url><loc>{e(u)}</loc></url>\n" for u in urls) + "</urlset>\n"
    (SITE / "sitemap.xml").write_text(sm, encoding="utf-8")
    (SITE / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
    print(f"SEO: {n} artist pages, {len(urls)} URLs in the sitemap (indexing {'on' if INDEX else 'off while in beta'})")


if __name__ == "__main__":
    main()
