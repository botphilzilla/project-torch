"""Build the charts from the snapshots.

With two snapshots at least 5 days apart, songs and artists are ranked by views gained
since the previous snapshot. With only one, songs are ranked by views per day since upload.
Keeps chart history in data/history.json and writes site/data.json.
"""
import csv, json, re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = 100
NON = re.compile(r"#shorts|#short\b|podcast|interview|live ?stream|livestream|vlog|reaction|episode|epis[oó]dio|\bep\.? ?\d|sermon|q ?& ?a|unboxing|behind the scenes|teaser|trailer|snippet|preview|announcement|giveaway|tutorial|breakdown|first time hearing|react|addresses|allegation|drama|explained|review|news|debate|pov:|#fanvideo|throwback|racing|stream|24/7|live show|🔴|my few cents|no ads|no ai|\(but |w/ ", re.I)
MUS = re.compile(r"official|video|lyric|audio|visuali[sz]er|ft\.|feat|prod\.|remix|freestyle| - | – |\| ", re.I)
SUBS = {
    "Hip-Hop": ["Trap", "Drill", "Boom Bap", "Lyrical / Conscious", "Southern / Gospel Rap", "Melodic / Pop Rap", "Alternative / Experimental", "UK Rap & Grime", "Spoken Word", "Lo-Fi / Chill Rap", "Afro Rap", "Latin Urbano", "Korean Christian Rap"],
    "Rock & Metal": ["Rock", "Alternative", "Punk", "Metal / Hardcore"],
}
GENRES = ["All", "Hip-Hop", "Rock & Metal"]


def d(s):
    return date.fromisoformat(s[:10])


def song_ok(v):
    return not v["sh"] and not NON.search(v["t"]) and MUS.search(v["t"])


def main():
    artists = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    snaps = sorted((ROOT / "data/snapshots").glob("*.json"))
    cur = json.loads(snaps[-1].read_text(encoding="utf-8"))
    today = d(cur["date"])
    prev = None
    for p in reversed(snaps[:-1]):
        s = json.loads(p.read_text(encoding="utf-8"))
        if (today - d(s["date"])).days >= 5:
            prev = s
            break
    pv = {}
    if prev:
        for k, vids in prev["artists"].items():
            for v in vids:
                pv[v["id"]] = v["v"]
    mode = "weekly" if prev else "first"

    songs, arts = [], []
    for k, vids in cur["artists"].items():
        a = artists.get(k)
        if not a:
            continue
        base = {"a": a["artist"], "g": a["genre"], "s": a["subgenre"] or "Unsorted"}
        total, n, best = 0, 0, None
        for v in vids:
            if not song_ok(v):
                continue
            age = max((today - d(v["p"])).days, 2)
            if prev:
                if v["id"] in pv:
                    gain = max(v["v"] - pv[v["id"]], 0)
                elif d(v["p"]) > d(prev["date"]):
                    gain = v["v"]
                else:
                    continue
                score = gain
                if age <= 730:
                    songs.append({**base, "id": v["id"], "t": v["t"][:110], "v": v["v"], "w": gain, "d": age, "p": v["p"], "sc": score})
                total += gain
            else:
                if age <= 365:
                    total += v["v"]
                if age <= 45:
                    songs.append({**base, "id": v["id"], "t": v["t"][:110], "v": v["v"], "w": None, "d": age, "p": v["p"], "sc": round(v["v"] / age)})
            n += 1
            if not best or v["v"] > best["v"]:
                best = v
        if n and total > 0:
            arts.append({**base, "k": k, "c": a["country"], "ch": f"https://www.youtube.com/channel/{a['channel_id']}", "sc": total, "n": n, "top": best["t"][:90] if best else ""})
    songs.sort(key=lambda x: -x["sc"])
    arts.sort(key=lambda x: -x["sc"])

    hp = ROOT / "data/history.json"
    hist = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
    day = cur["date"]

    def chart(key, lst, idf):
        lst = [dict(x) for x in lst[:TOP * 2]]
        h = hist.setdefault(key, {})
        h[day] = [idf(x) for x in lst[:TOP]]
        dates = sorted(x for x in h if x < day)
        last = h[dates[-1]] if dates else []
        for i, x in enumerate(lst):
            i_d = idf(x)
            x["lw"] = last.index(i_d) + 1 if i_d in last else None
            ranks = [h[t].index(i_d) + 1 for t in sorted(h) if i_d in h[t]]
            x["pk"] = min(ranks) if ranks else None
            x["wk"] = len(ranks)
        return lst

    data = {"asof": day, "mode": mode, "prev": prev["date"] if prev else None, "subs": SUBS, "songs": {}, "artists": {}}
    for g in GENRES:
        data["songs"][g] = chart(f"songs:{g}", [x for x in songs if g == "All" or x["g"] == g], lambda x: x["id"])
        data["artists"][g] = chart(f"artists:{g}", [x for x in arts if g == "All" or x["g"] == g], lambda x: x["k"])
    data["fresh"] = sorted([x for x in songs if x["d"] <= 14], key=lambda x: x["p"], reverse=True)[:150]
    data["counts"] = {"artists": len(artists), "channels": len(cur["artists"]), "videos": sum(len(v) for v in cur["artists"].values())}
    hp.write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")
    (ROOT / "site/data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{day} ({mode}): {len(songs)} songs, {len(arts)} artists")


if __name__ == "__main__":
    main()
