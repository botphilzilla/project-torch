"""Score Torchbearer chart predictions and write site/leaderboard.json.

Predictions live in Supabase (table predictions, see supabase/torchbearers.sql). A week's picks
lock at its cutoff (Thursday 9 PM Central) and become publicly readable then, so this script
only needs the public (publishable) key. Each week is scored once, on the first build after its
cutoff, against that build's Torch Hot 100, and the result is frozen in data/predictions.json.

Points: next No. 1 right = 10. Up/down call right = 2. Exact rank: spot on 10, within 3 = 5,
within 10 = 2. Predictions never change chart ranks.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SB_URL = "https://mdulvyiuzsvqwkppacwy.supabase.co"
SB_KEY = "sb_publishable_ybhfrueGMkgDCLbSmkkvxg_-ZxkR2AX"  # public key, same one the site uses
CT = ZoneInfo("America/Chicago")
STORE = ROOT / "data/predictions.json"
OUT = ROOT / "site/leaderboard.json"


def last_cutoff(now):
    """Date (Chicago) of the most recent Thursday 9 PM cutoff at or before now."""
    t = now.astimezone(CT) - timedelta(hours=21)
    back = (t.isoweekday() - 4) % 7
    return (t.date() - timedelta(days=back))


def rest(path):
    rows, start = [], 0
    while True:
        req = urllib.request.Request(f"{SB_URL}/rest/v1/{path}", headers={
            "apikey": SB_KEY, "Authorization": f"Bearer {SB_KEY}", "Range": f"{start}-{start + 999}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            page = json.load(r)
        rows += page
        if len(page) < 1000:
            return rows
        start += 1000


def score(picks, chart, base):
    pos = {i: n + 1 for n, i in enumerate(chart)}
    pts, marks = 0, []
    for p in picks:
        k, sid, now, was = p["kind"], p["song_id"], pos.get(p["song_id"]), base.get(p["song_id"])
        got = 0
        if k == "no1":
            got = 10 if now == 1 else 0
        elif k == "up":
            got = 2 if now and (was is None or now < was) else 0
        elif k == "down":
            got = 2 if was and (now is None or now > was) else 0
        elif k == "rank" and now:
            d = abs(now - p["rank"])
            got = 10 if d == 0 else 5 if d <= 3 else 2 if d <= 10 else 0
        pts += got
        marks.append([k, sid, p.get("rank"), got])
    return pts, marks


def main():
    store = json.loads(STORE.read_text()) if STORE.exists() else {"weeks": {}}
    data = json.loads((ROOT / "site/data.json").read_text())
    chart = [x["id"] for x in (data.get("songs", {}).get("All") or [])][:100]
    now = datetime.now(timezone.utc)
    week = last_cutoff(now).isoformat()
    names = {}
    if week not in store["weeks"] and chart:
        prev = store["weeks"].get((last_cutoff(now) - timedelta(days=7)).isoformat())
        base = {i: n + 1 for n, i in enumerate(prev["chart"])} if prev else \
            {x["id"]: x["lw"] for x in data["songs"]["All"][:100] if x.get("lw")}
        try:
            picks = rest(f"predictions?week=eq.{week}&select=user_id,kind,song_id,rank")
        except Exception as e:  # table not created yet, or Supabase down: try again next run
            print("predictions: could not read picks:", e)
            picks = None
        if picks is not None:
            by = {}
            for p in picks:
                by.setdefault(p["user_id"], []).append(p)
            res = {}
            for u, ps in by.items():
                pts, marks = score(ps, chart, base)
                res[u] = {"pts": pts, "m": marks}
            store["weeks"][week] = {"chart": chart, "base": base, "scores": res, "at": now.isoformat(timespec="seconds")}
            STORE.write_text(json.dumps(store, separators=(",", ":")))
            print(f"predictions: scored week {week}: {len(res)} Torchbearers, {len(picks)} picks")
    try:
        names = {r["user_id"]: r["name"] for r in rest("torchbearers?select=user_id,name")}
    except Exception as e:
        print("predictions: could not read names:", e)
    total = {}
    for w, W in store["weeks"].items():
        for u, r in W["scores"].items():
            t = total.setdefault(u, [0, 0])
            t[0] += r["pts"]
            t[1] += 1
    weeks = sorted(store["weeks"])
    lastw = weeks[-1] if weeks else None
    nm = lambda u: names.get(u)
    out = {
        "asof": now.isoformat(timespec="seconds"),
        "last": lastw,
        "week": sorted(([nm(u), r["pts"]] for u, r in (store["weeks"][lastw]["scores"].items() if lastw else []) if nm(u)),
                       key=lambda x: (-x[1], x[0].lower()))[:100],
        "all": sorted(([nm(u), p, n] for u, (p, n) in total.items() if nm(u)), key=lambda x: (-x[1], x[0].lower()))[:100],
        # Results of the latest scored weeks, by name, so each Torchbearer can see how their picks did.
        "results": {w: {"chart": store["weeks"][w]["chart"][:100],
                         "picks": {nm(u): r["m"] for u, r in store["weeks"][w]["scores"].items() if nm(u)}}
                    for w in weeks[-4:]},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
