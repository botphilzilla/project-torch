"""Build the weekly TORCH email (site/newsletter/index.html) from the latest charts, news and events.

Email-safe HTML (tables + inline styles). Sending waits on an email service (Philip to pick one);
until then this page is the preview of each week's issue. Only headlines, outlet names and links
from news (never full articles).
"""
import html
import re
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://torchcharts.com/"
E = html.escape


def load(p, d):
    try:
        return json.loads((ROOT / p).read_text())
    except Exception:
        return d


JUNK = re.compile(r"\s*[\(\[【][^\)\]】]*(official|video|lyric|audio|visuali|ao vivo|en vivo|live|clipe|clip|mv)[^\)\]】]*[\)\]】]", re.I)


def name(x):
    t = JUNK.sub("", x["t"])
    parts = [p.strip() for p in re.split(r"\s+[-–|]\s+", t)]
    if len(parts) > 1 and x["a"].lower()[:4] in parts[0].lower():
        parts = parts[1:]
    return (parts[0] if parts else "").strip() or x["t"]


def song_url(x):
    return f"{SITE}#song-{x['k']}.{x['id']}"


def row(rank, x, note=""):
    img = f"https://i.ytimg.com/vi/{x['id']}/mqdefault.jpg"
    return (f'<tr><td style="padding:8px 10px 8px 0;font:800 20px Arial,sans-serif;color:#FF6600;width:36px;vertical-align:middle">{rank}</td>'
            f'<td style="padding:8px 10px 8px 0;width:96px"><a href="{E(song_url(x))}"><img src="{img}" width="96" height="54" alt="" style="border-radius:6px;display:block"></a></td>'
            f'<td style="padding:8px 0;font:14px Arial,sans-serif;color:#f1f5f9"><a href="{E(song_url(x))}" style="color:#ffffff;font-weight:700;text-decoration:none">{E(name(x))}</a><br>'
            f'<span style="color:#94a3b8">{E(x["a"])}{(" · " + E(note)) if note else ""}</span></td></tr>')


def section(title, body):
    return (f'<tr><td style="padding:26px 0 6px;font:800 20px Arial,sans-serif;color:#FFB800">{E(title)}</td></tr>'
            f'<tr><td><table role="presentation" width="100%" cellspacing="0" cellpadding="0">{body}</table></td></tr>')


def main():
    d = load("site/data.json", {})
    hot = (d.get("songs") or {}).get("All") or []
    week = d.get("asof", "")
    top = "".join(row(i + 1, x, ("▲ " + str(x["lw"] - i - 1)) if x.get("lw") and x["lw"] > i + 1 else ("New" if not x.get("lw") else "")) for i, x in enumerate(hot[:10]))
    climb = sorted([(x["lw"] - i - 1, i + 1, x) for i, x in enumerate(hot[:100]) if x.get("lw") and x["lw"] > i + 1], key=lambda t: -t[0])[:5]
    climbers = "".join(row(r, x, f"up {u} from #{r + u}") for u, r, x in climb)
    fresh = "".join(row("🆕", x, x.get("p", "")) for x in (d.get("fresh") or [])[:8])
    nw = load("site/news.json", {})
    items = {x["u"]: x for x in nw.get("items", [])}
    picks = [items[u] for u in nw.get("breaking", []) if u in items] + nw.get("items", [])
    seen, news = set(), ""
    for x in picks:
        if x["u"] in seen:
            continue
        seen.add(x["u"])
        news += (f'<tr><td style="padding:7px 0;font:14px Arial,sans-serif"><a href="{E(x["u"])}" style="color:#ffffff;font-weight:700;text-decoration:none">{E(x["t"])}</a>'
                 f'<br><span style="color:#94a3b8">{E(x.get("o", ""))}</span></td></tr>')
        if len(seen) >= 5:
            break
    ev, tours = [], set()
    for e in load("site/events.json", {}).get("events", []):
        if e["a"] in tours:
            continue
        tours.add(e["a"])
        ev.append(e)
        if len(ev) >= 5:
            break
    shows = "".join(f'<tr><td style="padding:7px 0;font:14px Arial,sans-serif;color:#f1f5f9"><a href="{E(e["u"])}" style="color:#ffffff;font-weight:700;text-decoration:none">{E(e["a"])}</a>'
                    f'<br><span style="color:#94a3b8">{E(e["d"])} · {E(", ".join(x for x in (e.get("v"), e.get("c"), e.get("r")) if x))}</span></td></tr>' for e in ev)
    # The Archive Drop (Philip, Dec 21): three in-stock vintage pieces from jesusvintage.com (site/archive.json, scripts/archive_drop.py)
    utm = "?utm_source=torchcharts&utm_medium=email&utm_campaign=archive_drop"
    drop = "".join(
        f'<tr><td style="padding:8px 10px 8px 0;width:96px"><a href="https://jesusvintage.com/products/{E(p["h"])}{utm}"><img src="{E(p["img"])}{"&" if "?" in p["img"] else "?"}width=192" width="96" height="96" alt="" style="border-radius:6px;display:block;background:#ffffff"></a></td>'
        f'<td style="padding:8px 0;font:14px Arial,sans-serif;color:#f1f5f9"><a href="https://jesusvintage.com/products/{E(p["h"])}{utm}" style="color:#ffffff;font-weight:700;text-decoration:none">{E(p["t"])}</a><br>'
        f'<span style="color:#94a3b8">${E(str(p["p"]))}{(" · Size " + E(p["sz"])) if p.get("sz") else ""}{" · 1 of 1" if "1 of 1" in (p.get("bd") or []) else ""}</span></td></tr>'
        for p in (load("site/archive.json", {}).get("items") or [])[:3])
    no1 = hot[0] if hot else None
    hero = (f'<tr><td style="padding:10px 0"><a href="{E(song_url(no1))}"><img src="https://i.ytimg.com/vi/{no1["id"]}/hqdefault.jpg" width="560" alt="" style="width:100%;max-width:560px;border-radius:12px;display:block"></a>'
            f'<p style="margin:12px 0 0;font:700 13px Arial,sans-serif;color:#FF6600;letter-spacing:1px">NO. 1 THIS WEEK</p>'
            f'<p style="margin:4px 0 0;font:800 26px Arial,sans-serif;color:#ffffff">{E(name(no1))}</p><p style="margin:2px 0 0;font:16px Arial,sans-serif;color:#cbd5e1">{E(no1["a"])}</p></td></tr>') if no1 else ""
    body = (hero + section("Torch Hot 100: the top 10", top) + (section("Biggest climbers", climbers) if climbers else "")
            + (section("New releases", fresh) if fresh else "") + (section("In the news", news) if news else "")
            + (section("Upcoming shows", shows) if shows else "")
            + (section("The Archive Drop · jesusvintage.com", drop) if drop else ""))
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>The weekly TORCH email · {E(week)}</title></head>
<body style="margin:0;background:#0F172A"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#0F172A"><tr><td align="center" style="padding:24px 14px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px">
<tr><td style="padding:0 0 6px"><a href="{SITE}" style="font:900 34px Arial,sans-serif;color:#FF6600;text-decoration:none;letter-spacing:2px">TORCH</a></td></tr>
<tr><td style="font:14px Arial,sans-serif;color:#94a3b8">The weekly chart email · Chart week {E(week)}</td></tr>
{body}
<tr><td style="padding:30px 0 0"><a href="{SITE}#songs" style="display:inline-block;background:#FF3366;color:#fff;font:700 16px Arial,sans-serif;padding:14px 24px;border-radius:99px;text-decoration:none">See the full Hot 100</a></td></tr>
<tr><td style="padding:26px 0 0;font:12px Arial,sans-serif;color:#64748b">You get this because you have a TORCH account or signed up at torchcharts.com. Charts come only from YouTube views. Votes, reviews and promoted slots never change a chart position.<br>
<a href="{SITE}#torchbearer" style="color:#94a3b8">Email settings</a> · <a href="{{{{unsubscribe}}}}" style="color:#94a3b8">Unsubscribe</a><br>TORCH is sponsored by Feu de Dieu.</td></tr>
</table></td></tr></table></body></html>"""
    out = ROOT / "site/newsletter"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8")
    print("newsletter: built issue for chart week", week)


if __name__ == "__main__":
    main()
