"""'Appears on' for artist discographies: songs on other artists' releases that feature them.

Reads every site/disco/<key>.json, finds "feat. / ft. / with" names in track titles,
and maps each name to a TORCH profile. Former names (data/aliases.csv and profile
"formerly known as") map to the current profile, so a C-Lite feature shows on Andy Mineo.
Writes site/appears.json: {artist_key: [{id, o, ti, t, d, c, as}]}.
"""
import csv, json, re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def nk(s):
    s = unicodedata.normalize("NFKD", str(s or "")).lower()
    return re.sub(r"[^a-z0-9]", "", s)


D = json.loads((SITE / "data.json").read_text())
NAME = {}
for x in D.get("index") or []:
    for n in [x.get("a")] + list(x.get("fk") or []):
        q = nk(n)
        if q and q not in NAME:
            NAME[q] = x["k"]
FORMER = {}
p = ROOT / "data/aliases.csv"
if p.exists():
    for r in csv.DictReader(p.open(encoding="utf-8")):
        q = nk(r.get("former"))
        if q and r.get("key"):
            NAME[q] = r["key"]
            FORMER[q] = r.get("former")

FEAT = re.compile(r"[\(\[]\s*(?:feat\.?|ft\.?|featuring|with)\s+([^\)\]]+)[\)\]]|\s(?:feat\.?|ft\.?|featuring)\s+(.+)$", re.I)
SPLIT = re.compile(r"\s+&\s+|\s+and\s+|\s+x\s+", re.I)


def names(title):
    m = FEAT.search(title or "")
    if not m:
        return []
    whole = (m.group(1) or m.group(2) or "").strip()
    if nk(whole) in NAME:
        return [whole]
    out = []
    for part in re.split(r"\s*,\s*", whole):
        if nk(part) in NAME:
            out.append(part)
            continue
        out += [x for x in SPLIT.split(part) if x.strip()]
    return [x.strip() for x in out]


own = {}
discs = {}
for f in (SITE / "disco").glob("*.json"):
    try:
        j = json.loads(f.read_text())
    except Exception:
        continue
    discs[f.stem] = j
    own[f.stem] = {r["id"] for r in j.get("al") or []}

app = {}
for owner, j in discs.items():
    for r in j.get("al") or []:
        for t in r.get("tr") or []:
            for n in names(t[0]):
                k = NAME.get(nk(n))
                if not k or k == owner or r["id"] in own.get(k, ()):
                    continue
                L = app.setdefault(k, {})
                if r["id"] in L:
                    continue
                e = {"id": r["id"], "o": owner, "ti": r.get("ti", ""), "t": re.sub(FEAT, "", t[0]).strip(), "d": r.get("d", ""), "c": r.get("c", "")}
                if nk(n) in FORMER:
                    e["as"] = FORMER[nk(n)]
                L[r["id"]] = e

# Music videos: "feat." names in YouTube titles on every artist's page (opens the song page)
for f in (SITE / "artists").glob("*.json"):
    try:
        a = json.loads(f.read_text())
    except Exception:
        continue
    owner = a.get("k") or f.stem
    for s in a.get("songs") or []:
        for n in names(s.get("t")):
            k = NAME.get(nk(n))
            if not k or k == owner:
                continue
            L = app.setdefault(k, {})
            vid = "v:" + s["id"]
            if vid in L or any(e.get("t", "").lower() in (s.get("t") or "").lower() and e.get("t") for e in L.values() if e.get("o") == owner and "v" not in e and len(e.get("t", "")) > 3):
                continue
            t = re.sub(FEAT, "", s.get("t") or "").strip()
            t = re.sub(r"^\s*" + re.escape(a.get("a") or "") + r"\s*[-\u2013|:]\s*", "", t, flags=re.I)
            t = re.sub(r"\s*[\(\[][^\)\]]*(official|video|audio|lyric|visualizer)[^\)\]]*[\)\]]", "", t, flags=re.I).strip(" -|")
            t = re.sub(r"\s*[-|]\s*(official|lyric|music video|audio|visualizer).*$", "", t, flags=re.I).strip()
            e = {"v": s["id"], "o": owner, "t": t or s.get("t"), "d": s.get("p", "")}
            if nk(n) in FORMER:
                e["as"] = FORMER[nk(n)]
            L[vid] = e

# Hand list for features the titles don't show (data/features.csv: key,owner,album_id,track,credited_as)
p = ROOT / "data/features.csv"
if p.exists():
    for r in csv.DictReader(p.open(encoding="utf-8")):
        k, o = r.get("key"), r.get("owner")
        j = discs.get(o) or {}
        al = next((x for x in j.get("al") or [] if str(x["id"]) == str(r.get("album_id"))), None)
        if not k or not al:
            continue
        L = app.setdefault(k, {})
        e = L.get(al["id"]) or {"id": al["id"], "o": o, "ti": al.get("ti", ""), "t": "", "d": al.get("d", ""), "c": al.get("c", "")}
        e["t"] = r.get("track") or e["t"]
        if r.get("credited_as"):
            e["as"] = r["credited_as"]
        L[al["id"]] = e

out = {k: sorted(v.values(), key=lambda e: e["d"], reverse=True)[:200] for k, v in app.items()}
(SITE / "appears.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(f"appears on: {len(out)} artists, {sum(len(v) for v in out.values())} releases")
