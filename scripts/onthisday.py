"""On this day, for the News page (Philip, Dec 21): artist birthdays and release anniversaries.

Birthdays come from Wikidata (data/wikidata.json, CC0): who turns how old, with their official social links
(from their YouTube channel / website, data/socials.json, and Wikidata) so fans can wish them happy birthday.
Bands get "formed on this day" when Wikidata has the full date. Release anniversaries come from the Deezer
discographies (site/disco) and MusicBrainz release groups (data/mb.json): "<album> turns 10 today".
The nightly run is at 9 PM Central, so it writes today, tomorrow and the day after (Central dates);
the site shows the one for the visitor's day.  -> site/onthisday.json {"days": {"MM-DD": {"b": [...], "r": [...]}}}
"""
import csv
import glob
import json
import re
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent


def load(p, d):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return d


def main():
    with open(ROOT / "data/artists.csv", newline="", encoding="utf-8") as f:
        arts = {r["key"]: r for r in csv.DictReader(f) if r.get("key") and not r.get("hub")}
    wd = (load(ROOT / "data/wikidata.json", {}).get("f")) or {}
    mb = load(ROOT / "data/mb.json", {})
    so = load(ROOT / "data/socials.json", {})
    snaps = sorted(glob.glob(str(ROOT / "data/snapshots/*.json")))
    pop = {}
    if snaps:
        for k, vids in (load(snaps[-1], {}).get("artists") or {}).items():
            pop[k] = sum(v.get("v", 0) for v in vids)
    for x in (load(ROOT / "site/buzz.json", {}).get("l") or []):
        pop[x["k"]] = pop.get(x["k"], 0) + x["v7"] * 50

    def socials(k):
        a = arts[k]
        s = {kk: vv for kk, vv in (so.get(a.get("channel_id") or "", {}) or {}).items() if kk in ("ig", "x", "tt", "fb", "web") and vv}
        f = wd.get(k) or {}
        if f.get("ig") and "ig" not in s:
            s["ig"] = "https://www.instagram.com/" + f["ig"]
        if f.get("tw") and "x" not in s:
            s["x"] = "https://x.com/" + f["tw"]
        if f.get("tt") and "tt" not in s:
            s["tt"] = "https://www.tiktok.com/@" + f["tt"].lstrip("@")
        if f.get("fb") and "fb" not in s:
            s["fb"] = "https://www.facebook.com/" + f["fb"]
        if a.get("channel_id"):
            s["yt"] = "https://www.youtube.com/channel/" + a["channel_id"]
        return s

    rel = {}  # "MM-DD" -> releases
    for p in glob.glob(str(ROOT / "site/disco/*.json")):
        j = load(p, {})
        k = j.get("k")
        if k not in arts:
            continue
        for a in j.get("al", []):
            d = a.get("d") or ""
            if len(d) == 10 and a.get("ty") in ("album", "ep") and not re.search(r"playback|instrumental|karaoke|backing track", a.get("ti", ""), re.I):
                rel.setdefault(d[5:], []).append({"k": k, "a": arts[k]["artist"], "ti": a["ti"], "d": d, "ty": a["ty"], "id": a["id"], "c": a.get("c", "")})
    for k, m in mb.items():
        if k not in arts or not isinstance(m, dict):
            continue
        have = {(r["ti"].lower(), r["d"][:4]) for v in rel.values() for r in v if r["k"] == k}
        for g in m.get("rg", []):
            if len(g[2]) == 10 and g[3] == "album" and (g[1].lower(), g[2][:4]) not in have:
                rel.setdefault(g[2][5:], []).append({"k": k, "a": arts[k]["artist"], "ti": g[1], "d": g[2], "ty": "album", "mb": g[0]})

    now = datetime.now(ZoneInfo("America/Chicago")).date()
    days = {}
    for i in range(3):
        day = now + timedelta(days=i)
        md = day.strftime("%m-%d")
        b = []
        for k, f in wd.items():
            if k not in arts:
                continue
            for field, kind in (("b", "born"), ("fd", "formed")):
                d = f.get(field) or ""
                if len(d) == 10 and d[5:] == md and (field == "b") == bool(f.get("h")):
                    yrs = day.year - int(d[:4])
                    if yrs <= 0:
                        continue
                    b.append({"k": k, "a": arts[k]["artist"], "kind": kind, "d": d, "age": yrs, "g": arts[k]["genre"],
                              **({"died": f["x"]} if f.get("x") else {}), **({"bp": f.get("bp") or f.get("fl")} if (f.get("bp") or f.get("fl")) else {}),
                              "so": socials(k) if not f.get("x") else {}, "pop": pop.get(k, 0)})
        b.sort(key=lambda x: (bool(x.get("died")), -x["pop"]))
        r = []
        for x in rel.get(md, []):
            yrs = day.year - int(x["d"][:4])
            if yrs >= 1:
                r.append({**x, "age": yrs, "ms": 1 if yrs in (1, 5, 10, 15, 20, 25, 30, 40, 50) else 0, "pop": pop.get(x["k"], 0)})
        r.sort(key=lambda x: (-x["ms"], -x["pop"]))
        days[md] = {"date": day.isoformat(), "b": b[:40], "r": r[:40]}
    (ROOT / "site/onthisday.json").write_text(json.dumps({"made": now.isoformat(), "days": days}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("  on this day:", {k: (len(v["b"]), len(v["r"])) for k, v in days.items()})


if __name__ == "__main__":
    main()
