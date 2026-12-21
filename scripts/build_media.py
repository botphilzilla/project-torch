"""Build the Torch Media charts from data/outlets.csv and the outlet snapshots.

Torch Media Score (0-100), from free public numbers:
  Reach 40%     followers across Instagram, Facebook, X, TikTok and YouTube subscribers
  Activity 30%  views on the outlet's YouTube uploads from the last 30 days
  Growth 15%    change in reach since the snapshot about a month earlier
  Traffic 15%   the website's place in the Tranco top-1M ranking
Reach and activity are scored on a log scale against the top outlet, so a page with
10x the followers scores higher, but not 10x higher. Until there is a month of history,
growth is left out and the other three are scaled up to fill 100.

Torch Creator Score (0-100), for the Creators tab (YouTube channels):
  Views 80%        lifetime views across all of the channel's videos
  Subscribers 20%  YouTube subscribers
Creators also get subscriber growth and view growth since the snapshot about a week
earlier (or the oldest one there is), for their own charts.
Writes site/media.json and keeps chart history in data/media_history.json.
"""
import csv, json, math
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_sp = ROOT / "data/socials.json"
SOC = json.loads(_sp.read_text(encoding="utf-8")) if _sp.exists() else {}  # Patreon etc. found on channel pages (socials.py)
W = {"reach": 40, "activity": 30, "growth": 15, "traffic": 15}
CW = {"views": 80, "subs": 20}
CATS = ["Music news & reviews", "Radio", "Social pages", "Worship resources", "Christian news & culture", "TV & streaming", "Industry"]
CCATS = ["Culture, podcasts & faith", "Spirit-filled teaching", "Evangelism & apologetics", "Bible teaching & explainers"]
GENRES = ["Hip-Hop", "CCM / Pop", "Gospel", "Southern Gospel", "Rock & Metal", "Worship", "All genres"]


def d(s):
    return date.fromisoformat(s[:10])


def i(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None



def _skipped():
    f = ROOT / "data/outlet_skip.txt"  # outlets Philip removed: never come back
    return {l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if f.exists() else set()

def main():
    rows = list(csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8")))
    rows = [r for r in rows if r["key"] not in _skipped() and r.get("youtube", "") not in _skipped()]
    snaps = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "data/outlet_snapshots").glob("*.json"))]
    cur = snaps[-1] if snaps else {"date": date.today().isoformat(), "outlets": {}}
    today = d(cur["date"])
    old = next((s for s in snaps[:-1] if (today - d(s["date"])).days >= 25), None)
    # Creator growth: from the newest snapshot a week or more old, else the oldest earlier one.
    prior = [s for s in snaps[:-1] if d(s["date"]) < today]
    wk = [s for s in prior if (today - d(s["date"])).days >= 7]
    base = wk[-1] if wk else (prior[0] if prior else None)

    def reach_of(o, rec):
        ig = (rec or {}).get("ig") or i(o["ig_n"])
        fb, x = i(o["fb_n"]), i(o["x_n"])
        yt = ((rec or {}).get("yt") or {}).get("subs")
        tt = (rec or {}).get("tt")
        return {"ig": ig, "fb": fb, "x": x, "yt": yt, "tt": tt}, sum(v for v in (ig, fb, x, yt, tt) if v)

    ci_path = ROOT / "data/church_info.csv"
    CHURCH = {r["key"]: r for r in csv.DictReader(open(ci_path, encoding="utf-8"))} if ci_path.exists() else {}
    out = []
    for o in rows:
        rec = cur["outlets"].get(o["key"], {})
        if o.get("youtube") == "-":
            rec = {k: v for k, v in rec.items() if k != "yt"}
        nets, reach = reach_of(o, rec)
        y = rec.get("yt") or {}
        recent = [v for v in y.get("vids", []) if v["p"] and (today - d(v["p"])).days <= 30]
        act = sum(v["v"] for v in recent)
        growth = None
        if old and o["key"] in old["outlets"]:
            _, r0 = reach_of(o, old["outlets"][o["key"]])
            if r0:
                growth = (reach - r0) / r0
        links = dict(rec.get("links") or {})
        for k in ("instagram", "facebook", "x", "youtube"):
            if o.get(k) == "-":
                links.pop(k, None)
            elif o.get(k):
                links[k] = o[k]
        if y.get("id"):
            links["youtube"] = "channel/" + y["id"]
        pt = (SOC.get(o.get("youtube") or "") or {}).get("pt")
        if pt and not links.get("patreon"):
            links["patreon"] = pt
        out.append({"k": o["key"], "n": o["name"], "cat": o["category"], "g": o["genre"], "c": o["country"], "web": o["website"],
                    "f": i(o["founded"]), "e": i(o["ended"]), "bio": o["bio"], "links": links, "nets": nets, "reach": reach,
                    "act": act, "up": len(recent), "gr": growth, "tr": rec.get("tranco"), "im": y.get("im", ""), "logo": rec.get("logo", ""),
                    "vids": sorted(y.get("vids", []), key=lambda v: v["p"], reverse=True)[:15], "sec": o.get("section") or "media"})
        x = out[-1]
        if x["sec"] == "churches":
            ci = {k: v for k, v in (CHURCH.get(o["key"]) or {}).items() if v and k != "key"}
            if not ci.get("address") and rec.get("addr"):
                ci["address"] = rec["addr"]
            if ci:
                x["ci"] = ci
        if x["sec"] in ("creators", "churches"):
            x["tv"] = y.get("views") or sum(v["v"] for v in y.get("vids", []))
            x["nv"] = y.get("nv")
            y0 = ((base or {}).get("outlets", {}).get(o["key"]) or {}).get("yt") or {}
            if base and y0:
                x["gd"] = (today - d(base["date"])).days
                if y.get("subs") and y0.get("subs"):
                    x["gs"] = y["subs"] - y0["subs"]
                if y.get("views") and y0.get("views"):
                    x["gv"] = y["views"] - y0["views"]

    has_growth = old is not None
    score([x for x in out if x["sec"] == "media"], has_growth, False)
    cscore([x for x in out if x["sec"] == "creators"])
    cscore([x for x in out if x["sec"] == "churches"])
    sermons = sermon_charts(rows, snaps, today)
    out.sort(key=lambda x: (-x["sc"], -x["reach"]))
    finish(out, cur, has_growth, bool(snaps), sermons)


def score(out, has_growth, creators):
    """Creators are YouTube channels, so their score leaves out website traffic."""
    top_r = max((x["reach"] for x in out), default=0) or 1
    top_a = max((x["act"] for x in out), default=0) or 1
    for x in out:
        p = {"reach": math.log10(1 + x["reach"]) / math.log10(1 + top_r),
             "activity": math.log10(1 + x["act"]) / math.log10(1 + top_a),
             "traffic": max(0.0, 1 - math.log10(x["tr"]) / 6) if x["tr"] else 0.0}
        if has_growth:
            p["growth"] = min(max(((x["gr"] or 0) + 0.2) / 0.4, 0), 1)
        if creators:
            p.pop("traffic")
        tot = sum(W[k] for k in p)
        x["parts"] = {k: round(100 * v) for k, v in p.items()}
        x["sc"] = round(sum(W[k] * v for k, v in p.items()) * 100 / tot, 1)


def cscore(out):
    top_v = max((x["tv"] for x in out), default=0) or 1
    top_s = max((x["nets"]["yt"] or 0 for x in out), default=0) or 1
    for x in out:
        p = {"views": math.log10(1 + x["tv"]) / math.log10(1 + top_v),
             "subs": math.log10(1 + (x["nets"]["yt"] or 0)) / math.log10(1 + top_s)}
        x["parts"] = {k: round(100 * v) for k, v in p.items()}
        x["sc"] = round(sum(CW[k] * v for k, v in p.items()), 1)


def sermon_charts(rows, snaps, today):
    """Biggest sermons of the day, week and month (views gained since the snapshot that many days
    back), and New (uploaded in the last 7 days, by views). Before a period has history, it
    ranks by views per day since upload instead."""
    ch = {o["key"] for o in rows if o.get("section") == "churches"}
    if not snaps or not ch:
        return {}
    cur = snaps[-1]

    def vids(s):
        return {v["id"]: (k, v) for k, r in s["outlets"].items() if k in ch for v in ((r.get("yt") or {}).get("vids") or [])}
    now = vids(cur)
    res = {}
    for per, back in (("day", 1), ("week", 7), ("month", 30)):
        olds = [s for s in snaps[:-1] if (today - d(s["date"])).days >= back]
        old = vids(olds[-1]) if olds else None
        od = d(olds[-1]["date"]) if olds else None
        lst = []
        for vid, (k, v) in now.items():
            if not v.get("p"):
                continue
            age = max((today - d(v["p"])).days, 1)
            if old is not None:
                if vid in old:
                    g = max(v["v"] - old[vid][1]["v"], 0)
                elif d(v["p"]) > od:
                    g = v["v"]
                else:
                    continue
            else:
                if age > max(back, 3) * 2:
                    continue
                g = round(v["v"] / age * min(back, age))
            lst.append({"k": k, "id": vid, "t": v["t"], "p": v["p"], "v": v["v"], "g": g, "est": old is None})
        res[per] = sorted(lst, key=lambda x: -x["g"])[:100]
    new = [{"k": k, "id": vid, "t": v["t"], "p": v["p"], "v": v["v"], "g": v["v"]} for vid, (k, v) in now.items() if v.get("p") and (today - d(v["p"])).days <= 7]
    res["new"] = sorted(new, key=lambda x: -x["v"])[:100]
    return res


def finish(out, cur, has_growth, snaps, sermons=None):
    hp = ROOT / "data/media_history.json"
    hist = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
    day = cur["date"]
    charts = {}

    def chart(key, lst):
        h = hist.setdefault(key, {})
        # Snapshots are daily now, but the media charts move weekly: record Fridays (and a first entry).
        if d(day).weekday() == 4 or not h:
            h[day] = [x["k"] for x in lst]
        dates = sorted(t for t in h if t < day)
        last = h[dates[-1]] if dates else []
        res = []
        for n, x in enumerate(lst, 1):
            ranks = [h[t].index(x["k"]) + 1 for t in sorted(h) if t != day and x["k"] in h[t]] + [n]
            res.append([x["k"], n, last.index(x["k"]) + 1 if x["k"] in last else None, min(ranks), len(ranks)])
        charts[key] = res

    media = [x for x in out if x["sec"] == "media"]
    cr = [x for x in out if x["sec"] == "creators"]
    chart("All", media)
    for c in CATS:
        lst = [x for x in media if x["cat"] == c]
        if lst:
            chart("cat:" + c, lst)
    for g in GENRES:
        lst = [x for x in media if x["g"] == g]
        if lst:
            chart("genre:" + g, lst)
    chart("cr:All", cr)
    for c in CCATS:
        lst = [x for x in cr if x["cat"] == c]
        if lst:
            chart("cr:cat:" + c, lst)
    chs = [x for x in out if x["sec"] == "churches"]
    if chs:
        chart("ch:All", chs)
        for c in sorted({x["cat"] for x in chs if x["cat"]}):
            chart("ch:cat:" + c, [x for x in chs if x["cat"] == c])
    for x in out:
        hk = {"creators": "cr:All", "churches": "ch:All"}.get(x["sec"], "All")
        x["h"] = [[t, hist[hk][t].index(x["k"]) + 1 if x["k"] in hist[hk][t] else None] for t in sorted(hist[hk])]

    data = {"asof": day, "snap": bool(snaps), "weights": W, "cweights": CW, "growth": has_growth, "cats": [c for c in CATS if "cat:" + c in charts], "ccats": [c for c in CCATS if "cr:cat:" + c in charts],
            "genres": [g for g in GENRES if "genre:" + g in charts], "charts": charts, "sermons": sermons or {},
            "chcats": sorted({x["cat"] for x in out if x["sec"] == "churches" and x["cat"]}), "outlets": {x["k"]: x for x in out}}
    if snaps:
        hp.write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")
    (ROOT / "site/media.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"media {day}: {len(out)} outlets charted" + ("" if snaps else " (no snapshot yet, follower counts from the CSV only)"))


if __name__ == "__main__":
    main()
