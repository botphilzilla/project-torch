"""Fans also like: up to 8 similar artists on every artist profile (adds "sim" to site/artists/<key>.json).

No listening data is used. Similar = worked together (one names the other in a song title: feat./ft./with/x/&),
same record label, same sub-genre, same genre, same country, same language, and a similar size (views).
Run after build.py, which writes the artist files.
"""
import csv, json, math, re, unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AD = ROOT / "site/artists"


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def main():
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")) if not r.get("hub")}
    lab = json.loads((ROOT / "site/labels.json").read_text(encoding="utf-8")).get("by", {}) if (ROOT / "site/labels.json").exists() else {}
    files = {f.stem: f for f in AD.glob("*.json")}
    views, titles = {}, {}
    for k, f in files.items():
        if k not in arts:
            continue
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        v = j.get("views") or []
        views[k] = v[-1][1] if v else 0
        titles[k] = [s.get("t", "") for s in j.get("songs") or []]
    names = {norm(a["artist"]): k for k, a in arts.items() if len(norm(a["artist"])) >= 4}
    collab = defaultdict(int)
    for k, ts in titles.items():
        for t in ts:
            for part in re.findall(r"(?:\bfeat\.?|\bft\.?|\bfeaturing|\bwith|\s[x×&]\s)\s*([^()\[\]|]+)", t, re.I):
                for nm in re.split(r",|&|\band\b|\s[x×]\s", part):
                    o = names.get(norm(nm))
                    if o and o != k:
                        collab[(k, o)] += 1
                        collab[(o, k)] += 1
            for seg in re.split(r"\s[-–|]\s", t)[:1]:  # "Artist A & Artist B - Song"
                for nm in re.split(r",|&|\s[x×]\s", seg):
                    o = names.get(norm(nm))
                    if o and o != k:
                        collab[(k, o)] += 1
                        collab[(o, k)] += 1
    by_genre = defaultdict(list)
    for k, a in arts.items():
        by_genre[a["genre"]].append(k)
    partners = defaultdict(set)
    for (a, b) in collab:
        partners[a].add(b)
    lv = {k: math.log10(max(10, v)) for k, v in views.items()}
    done = 0
    for k, f in files.items():
        if k not in arts or k not in views:
            continue
        a = arts[k]
        best = []
        for o in set(by_genre[a["genre"]]) | partners[k]:
            if o == k or o not in views:
                continue
            b = arts[o]
            s = 6 * min(3, collab.get((k, o), 0))
            la, lb = lab.get(k), lab.get(o)
            if la and la == lb and la != "independent":
                s += 3
            if a["subgenre"] and a["subgenre"] == b["subgenre"]:
                s += 2
            if a["genre"] == b["genre"]:
                s += 1.5
            if a["country"] and a["country"] == b["country"]:
                s += 1
            if a.get("lang") and a.get("lang") == b.get("lang"):
                s += 0.5
            s += max(0, 1 - abs(lv[k] - lv[o]) / 2) * 1.5
            if views[o] < 1000:
                s -= 2
            best.append((s, views[o], o))
        best.sort(reverse=True)
        sim = [o for s, _, o in best[:8] if s >= 3]
        try:
            j = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        j["sim"] = sim
        f.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        done += 1
    print(f"similar artists: {done} profiles, {len(collab) // 2} collaborations found in titles")


if __name__ == "__main__":
    main()
