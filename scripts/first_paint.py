"""Put the first songs straight into index.html, so a phone shows a real chart before the page's code has loaded.

Runs last, on the copy being deployed (like seo.py), after v2_data.py. It fills two places:
  1. the Top 5 on the home page (#hxtop)
  2. the first Hot 100 rows, shown only when the page opens on #songs
The page's own code draws over both with the same markup a moment later. If the data isn't there, nothing changes.
Running it twice is safe: everything sits between fp markers.
"""
import json
import re
from html import escape as esc
from pathlib import Path
from urllib.parse import quote

from seo import song_name

ROOT = Path(__file__).resolve().parent.parent
COLORS = ["#ff4f17", "#2340d8", "#7b2cbf", "#0a7d4f", "#c2185b", "#00838f", "#6d4c41", "#455a64", "#ef6c00", "#5e35b1"]
ROWS = 10


def col(s):
    """Same as the app's col(): a steady colour per artist name (32-bit signed hash)."""
    h = 0
    for ch in s:
        h = (h * 31 + int.from_bytes(ch.encode("utf-16-le")[:2], "little")) & 0xFFFFFFFF
    h = h - (1 << 32) if h & 0x80000000 else h
    return COLORS[abs(h) % len(COLORS)]


def fmt(n):
    if n >= 1e6:
        return f"{n / 1e6:.{0 if n >= 1e7 else 1}f}M"
    if n >= 1e3:
        return f"{n / 1e3:.{0 if n >= 1e4 else 1}f}K"
    return str(n)


def link(x):
    return f'#song-{quote(x["k"], safe="")}.{quote(x["id"], safe="")}'


def ranked(rows, n):
    return [{**x, "r": i} for i, x in enumerate(rows[:n], 1)]


def top5(core, home):
    cov, out = home.get("cov") or {}, []
    for x in ranked(core["us"]["s"], 5):
        lw = x.get("lw")
        if lw is None:
            mv = f'<span class="hx-mv nw">{"RE" if (x.get("wk") or 0) > 1 else "NEW"}</span>'
        elif lw > x["r"]:
            mv = f'<span class="hx-mv u">▲ {lw - x["r"]}</span>'
        elif lw < x["r"]:
            mv = f'<span class="hx-mv d">▼ {x["r"] - lw}</span>'
        else:
            mv = '<span class="hx-mv">—</span>'
        c = cov.get(x["id"])
        src = (f"https://e-cdns-images.dzcdn.net/images/cover/{c}/250x250-000000-80-0-0.jpg" if c
               else f'https://i.ytimg.com/vi/{x["id"]}/mqdefault.jpg')
        out.append(
            f'<li><a href="{link(x)}" data-track="top5_song"><span class="hx-n"><b>{x["r"]}</b>{mv}</span>'
            f'<span class="hx-th" style="background:{col(x["a"])}"><img src="{esc(src)}" alt="" width="102" height="102" decoding="async" onerror="this.remove()"></span>'
            f'<span class="hx-tt"><b>{esc(song_name(x["t"], x["a"]))}</b><i>{esc(x["a"])}</i></span>'
            f'<span class="hx-m"><b>+{fmt(x["w"])}</b>today</span></a></li>')
    return (
        '<div class="hx-t5h"><div><span class="hx-kick">Last 24 hours · USA</span><h2>The Top 5 right now</h2></div>'
        '<div class="hx-seg" aria-hidden="true"><button type="button" tabindex="-1" aria-selected="true">Songs</button>'
        '<button type="button" tabindex="-1">Artists</button></div></div>'
        '<div class="hx-t5s"><span>Ranked by views gained since yesterday</span><span class="hx-sk" style="width:92px;height:30px;flex:none"></span></div>'
        f'<ol class="hx-t5">{"".join(out)}</ol><a class="hx-btn" href="#songs">View Full Chart →</a>')


def thumb(x):
    return (f'<div class="art thumb" style="background:{col(x["a"])}" aria-hidden="true">{esc(x["a"][:1])}'
            f'<img src="https://i.ytimg.com/vi/{x["id"]}/mqdefault.jpg" alt="" loading="lazy" onerror="this.remove()"></div>')


def hot100(core):
    rows = ranked(core["s"], 100)
    name = lambda x: esc(song_name(x["t"], x["a"]))

    def spot(x, label):
        return (f'<a href="{link(x)}">{thumb(x)}<span style="min-width:0"><span class="v2k0">{label}</span>'
                f'<b>{name(x)}</b><small>{esc(x["a"])}</small></span></a>') if x else ""

    up = [x for x in rows if x.get("lw") and x["lw"] > x["r"]]
    gain = max(up, key=lambda x: x["lw"] - x["r"], default=None)
    debut = next((x for x in rows if x.get("lw") is None and not (x.get("wk") or 0) > 1), None)
    spots = spot(rows[0], "No. 1")
    if gain:
        spots += spot(gain, f'Biggest gainer <span class="dl g">▲ +{gain["lw"] - gain["r"]}</span>')
    if debut:
        spots += spot(debut, f'Highest debut <span class="dl n">#{debut["r"]}</span>')
    li = []
    for x in rows[:ROWS]:
        lw, d = x.get("lw"), ""
        if lw is None:
            d = f'<span class="dl n">{"RE" if (x.get("wk") or 0) > 1 else "NEW"}</span>'
        elif lw > x["r"]:
            d = f'<span class="dl g">▲ +{lw - x["r"]}</span>'
        elif lw < x["r"]:
            d = f'<span class="dl b">▼ {lw - x["r"]}</span>'
        else:
            d = '<span class="dl">＝</span>'
        li.append(
            f'<li class="cr{" t3" if x["r"] <= 3 else ""}"><div class="no"><b>{x["r"]}</b>{d}</div>{thumb(x)}'
            f'<div class="t"><a href="{link(x)}">{name(x)}</a><p><a href="#artist-{quote(x["k"], safe="")}">{esc(x["a"])}</a>'
            f' · {esc(x.get("s") or x["g"])}</p></div><div class="sp"></div>'
            f'<div class="v"><b>+{fmt(x["w"])}</b><small>today</small></div><div class="ac"><span class="ib"></span><span class="ib pk0"></span></div></li>')
    pills = "".join(f'<span class="cp2">{esc(t)}</span>' for t in ["Songs ⇄", "Daily"] + [g for g in core["genres"] if g != "All"][:7])
    return ('<div class="v2 cpage v2sk"><div class="chead"><div><h1 class="v2h">Daily Hot 100</h1>'
            '<p class="v2s" style="margin:9px 0 0">Ranked by YouTube views gained since yesterday.</p></div></div>'
            f'<div class="cbar" aria-hidden="true"><span class="cp2">Filters</span><div class="scr">{pills}</div></div>'
            f'<div class="cspot">{spots}</div><ol class="clist">{"".join(li)}</ol></div>')


def put(page, key, start, end, html):
    """Swap what sits between start and end (exclusive) for html, kept between markers so it can run again."""
    i = page.index(start) + len(start)
    j = page.index(end, i)
    return page[:i] + f"<!--fp:{key}-->{html}<!--/fp:{key}-->" + page[j:]


def main():
    core = json.loads((ROOT / "site/d/core.json").read_text(encoding="utf-8"))
    home = json.loads((ROOT / "site/home.json").read_text(encoding="utf-8"))
    if core.get("hp") != "day" or not core["us"]["s"] or len(core["s"]) < ROWS:
        print("first paint: no daily chart yet, page left as it is")
        return
    f = ROOT / "site/index.html"
    page = f.read_text(encoding="utf-8")
    page = put(page, "top5", '<section class="hx-top5" id="hxtop" aria-label="The Top 5 right now">', "</section>", top5(core, home))
    page = re.sub(r"<!--fp:hot-->.*?<!--/fp:hot-->", "", page, flags=re.S)
    mark = '<section id="view" aria-live="polite">'
    i = page.index("</section>", page.index(mark)) + len("</section>")
    # A <template> costs nothing until it's used, so every other page keeps its normal loading shape.
    hot = (f'<!--fp:hot--><template id="fphot">{hot100(core)}</template><script>if(/^#songs$/.test(location.hash))'
           "document.getElementById('view').innerHTML=document.getElementById('fphot').innerHTML</script><!--/fp:hot-->")
    page = page[:i] + hot + page[i:]
    f.write_text(page, encoding="utf-8")
    print("first paint: Top 5 and", ROWS, "Hot 100 rows are in the page")


if __name__ == "__main__":
    main()
