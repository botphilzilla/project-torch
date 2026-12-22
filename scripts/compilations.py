"""Compilations that feature TORCH artists (Philip, Dec 22: "like King Kulture albums").

Deezer has no "appears on" list, so this reads "Various Artists" compilations two ways: every compilation that
Deezer lists for the labels in data/compilation_labels.txt, plus album ids put in data/compilations.csv by hand.
Each album's tracklist is fetched once and cached (data/compilations_cache.json; compilations don't change).
A track counts for an artist when Deezer credits the track to them or the title says "feat. <name>".
Writes site/compilations.json: {artist_key: [{id, al, t, d, c, lb}]} (album id, album title, track, date, cover, label).
"""
import csv, json, re, sys, unicodedata
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discography import dz  # rate-limited Deezer GET

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/compilations_cache.json"
VA = {"variousartists", "various", "variosartistas", "varios", "artistesdivers", "verschiedeneinterpreten"}


def nk(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", str(s or "")).lower())


FEAT = re.compile(r"[\(\[]\s*(?:feat\.?|ft\.?|featuring|with)\s+([^\)\]]+)[\)\]]|\s(?:feat\.?|ft\.?|featuring)\s+(.+)$", re.I)


def feat_names(title):
    m = FEAT.search(title or "")
    if not m:
        return []
    return [x.strip() for x in re.split(r"\s*,\s*|\s+&\s+|\s+and\s+|\s+x\s+", m.group(1) or m.group(2) or "") if x.strip()]


def main():
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    NAME = {}
    for x in D.get("index") or []:
        for n in [x.get("a")] + list(x.get("fk") or []):
            if nk(n) and nk(n) not in NAME:
                NAME[nk(n)] = x["k"]
    skip = {nk(l) for l in (ROOT / "data/discover_skip.txt").read_text(encoding="utf-8").splitlines() if l and not l.startswith("#")}
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    ids = {}
    labels = [l.strip() for l in (ROOT / "data/compilation_labels.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for lb in labels:
        for start in range(0, 500, 100):
            try:
                q = quote('label:"' + lb + '"')
                j = dz(f"/search/album?q={q}&limit=100&index={start}")
            except Exception as e:
                print("compilations: search failed", lb, e)
                break
            data = j.get("data") or []
            for a in data:
                if nk((a.get("artist") or {}).get("name")) in VA:
                    ids[str(a["id"])] = lb
            if len(data) < 100:
                break
    for r in csv.DictReader((ROOT / "data/compilations.csv").open(encoding="utf-8")):
        if r.get("id", "").strip():
            ids.setdefault(r["id"].strip(), "")
    new = 0
    for i, lb in ids.items():
        if i in cache:
            continue
        try:
            a = dz(f"/album/{i}")
        except Exception as e:
            print("compilations: album failed", i, e)
            continue
        if a.get("error"):
            continue
        tr = [[t.get("title", ""), (t.get("artist") or {}).get("name", "")] for t in (a.get("tracks") or {}).get("data") or []]
        cache[i] = {"al": a.get("title", ""), "d": a.get("release_date", ""), "c": a.get("md5_image", ""), "lb": a.get("label") or lb, "tr": tr}
        new += 1
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    out = {}
    for i, a in cache.items():
        for title, artist in a["tr"]:
            ks = set()
            for n in [artist] + re.split(r"\s*,\s*|\s+&\s+|\s+feat\.?\s+", artist or "") + feat_names(title):
                k = NAME.get(nk(n))
                if k and nk(n) not in skip:
                    ks.add(k)
            for k in ks:
                L = out.setdefault(k, [])
                if not any(x["id"] == int(i) for x in L):
                    L.append({"id": int(i), "al": a["al"], "t": title, "d": a["d"], "c": a["c"], "lb": a["lb"]})
    for L in out.values():
        L.sort(key=lambda x: x["d"], reverse=True)
    (ROOT / "site/compilations.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"compilations: {len(ids)} compilations from {len(labels)} labels ({new} new), {len(out)} artists featured")


if __name__ == "__main__":
    main()
