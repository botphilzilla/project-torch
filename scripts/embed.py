"""Small data files for TORCH embeddable widgets (site/embed/).

charts.json: top 10 of the Torch Hot 100, each genre Hot 50, the artist charts
and each country's songs chart. a/<key>.json: one small file per artist on any
chart this week. Churches are never ranked, so nothing here ranks a church.
"""
import json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "embed"
D = json.loads((SITE / "data.json").read_text())

JUNK = re.compile(r"\s*[\(\[][^\)\]]*(official|oficial|officiel|clip|video|v\u00eddeo|audio|lyric|visualizer|live|ao vivo|en vivo)[^\)\]]*[\)\]]", re.I)


def title(x):
    t = x.get("t") or ""
    a = (x.get("a") or "").lower()
    for sep in (" - ", " \u2013 ", " \u2014 ", " | "):
        if a and t.lower().startswith(a + sep):
            t = t[len(a) + len(sep):]
            break
    t = JUNK.sub("", t).strip(" -|")
    return t or x.get("t") or ""


def av(k):
    return (D.get("av") or {}).get(k) or ""


def song(x, i):
    return {"r": i + 1, "k": x["k"], "a": x["a"], "t": title(x), "id": x["id"], "lw": x.get("lw"),
            "wk": x.get("wk"), "pk": x.get("pk"), "im": av(x["k"])}


def artist(x, i):
    return {"r": i + 1, "k": x["k"], "a": x["a"], "g": x.get("g", ""), "lw": x.get("lw"),
            "wk": x.get("wk"), "pk": x.get("pk"), "im": av(x["k"])}


charts = {}
for g, l in (D.get("songs") or {}).items():
    charts["s:" + g] = {"n": "Torch Hot 100" if g == "All" else g + " Hot 50", "kind": "songs",
                        "e": [song(x, i) for i, x in enumerate(l[:10])]}
for g, l in (D.get("artists") or {}).items():
    charts["a:" + g] = {"n": "Top Artists" if g == "All" else "Top " + g + " Artists", "kind": "artists",
                        "e": [artist(x, i) for i, x in enumerate(l[:10])]}
for c, by in (D.get("rsongs") or {}).items():
    l = by.get("All") or []
    if l:
        charts["r:" + c] = {"n": c + " Hot 100", "kind": "songs", "e": [song(x, i) for i, x in enumerate(l[:10])]}

OUT.mkdir(exist_ok=True)
(OUT / "charts.json").write_text(json.dumps({"asof": D.get("asof"), "charts": charts}, ensure_ascii=False, separators=(",", ":")))

adir = OUT / "a"
if adir.exists():
    shutil.rmtree(adir)
adir.mkdir()
n = 0
for f in (SITE / "artists").glob("*.json"):
    p = json.loads(f.read_text())
    if not p.get("charts"):
        continue
    songs = sorted(p.get("songs") or [], key=lambda s: -(s.get("v") or 0))[:3]
    out = {"k": p["k"], "a": p["a"], "g": p.get("g", ""), "c": p.get("c", ""), "im": p.get("im") or av(p["k"]),
           "asof": D.get("asof"),
           "charts": [{"n": n_, "now": c.get("now"), "pk": c.get("pk"), "wk": c.get("wk")} for n_, c in p["charts"].items()][:4],
           "top": [{"id": s["id"], "t": title({"t": s.get("t"), "a": p["a"]}), "v": s.get("v")} for s in songs]}
    (adir / f.name).write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n += 1
print(f"embed: {len(charts)} charts, {n} artist cards")
