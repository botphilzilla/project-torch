"""Grand totals, for TORCH Pulse (#pulse): is Christian music being watched more or less over time?

Music: total YouTube views on every video TORCH tracks, each day we have a snapshot (data/snapshots + data/daily),
and the views gained since the day before, counting only videos seen on both days so newly added artists
don't look like growth. Church livestreams: the totals the live checker saves (data/church_live_totals.json,
copied from the "live" branch each night).
Writes site/pulse.json.
"""
import csv, gzip, json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    views = {}
    for p in sorted((ROOT / "data/daily").glob("*.json.gz")):
        views[p.name[:10]] = json.loads(gzip.decompress(p.read_bytes()))
    for p in sorted((ROOT / "data/snapshots").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        views[s["date"]] = {v["id"]: v["v"] for vids in s["artists"].values() for v in vids}
    # Each video's genre, from its artist (newest snapshot) and artists.csv
    gen = {r["key"]: r.get("genre") or "Other" for r in csv.DictReader((ROOT / "data/artists.csv").open(encoding="utf-8"))}
    vg = {}
    for p in sorted((ROOT / "data/snapshots").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        for k, vids in s["artists"].items():
            for v in vids:
                vg[v["id"]] = gen.get(k, "Other")
    genres = {}
    music, prev, pd = [], None, None
    for day in sorted(views):
        cur = views[day]
        total = sum(v or 0 for v in cur.values())
        gain = per_day = None
        if prev is not None:
            gain = sum(max(0, (cur[v] or 0) - (prev[v] or 0)) for v in cur.keys() & prev.keys())
            gap = max(1, (date.fromisoformat(day) - date.fromisoformat(pd)).days)
            per_day = round(gain / gap)
            g = {}
            for v in cur.keys() & prev.keys():
                n = max(0, (cur[v] or 0) - (prev[v] or 0))
                if n:
                    k = vg.get(v, "Other")
                    g[k] = g.get(k, 0) + n
            for k, n in g.items():
                genres.setdefault(k, []).append([day, round(n / gap)])
        music.append([day, total, per_day, len(cur)])
        prev, pd = cur, day
    # Per genre, from the newest snapshot: how many artists and videos it has and their all-time views, so Pulse can
    # show views per artist (Philip, Dec 22: a genre with fewer artists can pull more per artist).
    gstat = {}
    snaps = sorted((ROOT / "data/snapshots").glob("*.json"))
    if snaps:
        s = json.loads(snaps[-1].read_text(encoding="utf-8"))
        for k, vids in s["artists"].items():
            if not vids:
                continue
            x = gstat.setdefault(gen.get(k, "Other"), [0, 0, 0])
            x[0] += 1
            x[1] += len(vids)
            x[2] += sum(v.get("v") or 0 for v in vids)
    ct = ROOT / "data/church_live_totals.json"
    church = json.loads(ct.read_text(encoding="utf-8")) if ct.exists() else {}
    out = {"asof": date.today().isoformat(), "music": music, "genres": genres, "gstat": gstat, "church_days": church.get("days", {})}
    (ROOT / "site/pulse.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    last = music[-1] if music else None
    print("totals:", len(music), "days of music views", last)


if __name__ == "__main__":
    main()
