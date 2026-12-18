"""Chart symbol record books and insights: builds site/records.json from data/history.json.

Each chart symbol (👑 🚀 🔥 🏆 🆕 🔁 🎄) gets an all-time record book on the #symbols page, from the world charts
(songs:All and artists:All, plus each genre). Song titles and artists come from data/records_meta.json, which keeps
every song TORCH has charted (refreshed from site/data.json each run, so songs that left the chart keep their names).
Runs after build.py. History is one chart per daily run, so counts are in chart days.
"""
import csv, json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "data/history.json"
META = ROOT / "data/records_meta.json"
OUT = ROOT / "site/records.json"
N = 25


def load_meta():
    meta = json.loads(META.read_text(encoding="utf-8")) if META.exists() else {"songs": {}}
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    lists = [l for l in D.get("songs", {}).values()]
    for reg in (D.get("rsongs") or {}).values():
        lists += list(reg.values())
    for l in lists:
        for x in l:
            sid = x.get("mid") or x.get("id")
            if sid:
                meta["songs"][sid] = {"t": x.get("t", ""), "k": x.get("k", ""), "a": x.get("a", ""), "id": x.get("id", ""), "g": x.get("g", "")}
    META.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    return meta


def series(h):
    """[(date, {id: rank})] oldest first."""
    return [(d, {i: n + 1 for n, i in enumerate(ids)}) for d, ids in sorted(h.items())]


def book(h):
    S = series(h)
    days1, first1, streak, cur = Counter(), {}, Counter(), Counter()
    gains, up10, climbs, debuts, reent, peaks_set = [], Counter(), [], [], [], Counter()
    seen, last_d, best, debut = set(), {}, {}, {}
    prev = None
    for idx, (d, R) in enumerate(S):
        top = next((i for i, r in R.items() if r == 1), None)
        for i in list(cur):
            if i != top:
                cur[i] = 0
        if top:
            days1[top] += 1
            first1.setdefault(top, d)
            cur[top] += 1
            streak[top] = max(streak[top], cur[top])
        for i, r in R.items():
            if prev is not None and i in prev:
                j = prev[i] - r
                if j > 0:
                    gains.append((j, i, d, prev[i], r))
                if j >= 10:
                    up10[i] += 1
            if idx > 0 and i not in seen:
                debuts.append((r, i, d))
            if idx > 0 and i in seen and prev is not None and i not in prev:
                reent.append((r, i, d, (date.fromisoformat(d) - date.fromisoformat(last_d[i])).days))
            if i in best and r < best[i] and idx > 0:
                peaks_set[i] += 1
            if i not in best or r < best[i]:
                best[i] = r
            if i not in seen:
                debut[i] = r
            seen.add(i)
            last_d[i] = d
        prev = R
    for i, pk in best.items():
        if debut[i] - pk > 0:
            climbs.append((debut[i] - pk, i, debut[i], pk))
    return {
        "no1": [{"i": i, "n": n, "s": streak[i], "d": first1[i]} for i, n in sorted(days1.items(), key=lambda x: (-x[1], first1[x[0]]))][:N * 2],
        "gain": [{"i": i, "j": j, "d": d, "f": a, "t": b} for j, i, d, a, b in sorted(gains, key=lambda x: (-x[0], x[4]))][:N],
        "up10": [{"i": i, "n": n} for i, n in up10.most_common(N)],
        "peak": [{"i": i, "j": j, "f": a, "t": b} for j, i, a, b in sorted(climbs, key=lambda x: (-x[0], x[3]))][:N],
        "new": [{"i": i, "r": r, "d": d} for r, i, d in sorted(debuts)][:N],
        "re": [{"i": i, "r": r, "d": d, "gap": g} for r, i, d, g in sorted(reent)][:N],
        "days": len(S), "first": S[0][0] if S else "", "last": S[-1][0] if S else "", "count": len(seen),
        "_badges": {"no1": days1, "up10": up10, "peak": peaks_set, "best": best},
    }


def main():
    if not HIST.exists():
        print("records: no history yet")
        return
    hist = json.loads(HIST.read_text(encoding="utf-8"))
    meta = load_meta()
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    genres = sorted({k.split(":", 1)[1] for k in hist if k.startswith("songs:") and "@" not in k})
    out = {"asof": "", "songs": {}, "artists": {}, "genres": {}, "insights": {}}
    used = set()
    for g in genres:
        sb = book(hist.get("songs:" + g, {}))
        ab = book(hist.get("artists:" + g, {}))
        for b in (sb, ab):
            b.pop("_badges") if g != "All" else None
        if g == "All":
            out["songs"], out["artists"] = sb, ab
            out["asof"] = sb["last"]
        elif g == "Christmas":
            out["xmas"] = {"songs": sb}
        # Genre leaderboard: No. 1 songs and artists on each genre chart.
        out["genres"][g] = {"songs": sb["no1"][:5], "artists": ab["no1"][:5], "n1": len(sb["no1"])}
        for b in (sb, ab):
            for sec in ("no1", "gain", "up10", "peak", "new", "re"):
                used |= {x["i"] for x in b[sec]}
    # Insights: badge leaderboard (artists earning the most symbols with their songs on the Hot 100), countries of No. 1 artists.
    sbad = out["songs"].pop("_badges")
    abad = out["artists"].pop("_badges")
    score = Counter()
    for i, n in sbad["no1"].items():
        score[meta["songs"].get(i, {}).get("k", "")] += 3 * n
    for i, n in sbad["up10"].items():
        score[meta["songs"].get(i, {}).get("k", "")] += n
    for i, n in sbad["peak"].items():
        score[meta["songs"].get(i, {}).get("k", "")] += n
    for i, r in sbad["best"].items():
        if r <= 10:
            score[meta["songs"].get(i, {}).get("k", "")] += 1
    score.pop("", None)
    out["insights"]["badges"] = [{"k": k, "n": n} for k, n in score.most_common(N)]
    cn = Counter()
    for i, n in abad["no1"].items():
        c = (arts.get(i) or {}).get("country", "")
        if c:
            cn[c] += 1
    out["insights"]["countries"] = [{"c": c, "n": n} for c, n in cn.most_common(10)]
    out["insights"]["top10"] = sum(1 for r in sbad["best"].values() if r <= 10)
    # Names for every id used.
    names = {}
    for i in used:
        if i in meta["songs"]:
            m = meta["songs"][i]
            names[i] = [m["t"], m["k"], m["a"], m["id"]]
        elif i in arts:
            names[i] = [arts[i]["artist"]]
    for x in out["insights"]["badges"]:
        if x["k"] in arts:
            names[x["k"]] = [arts[x["k"]]["artist"]]
    out["names"] = names
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"records: {out['songs'].get('days', 0)} chart days, {len(out['songs'].get('no1', []))} No. 1 songs -> site/records.json")


if __name__ == "__main__":
    main()
