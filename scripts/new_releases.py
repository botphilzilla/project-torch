"""New Releases page data (Philip, Dec 21): cover-art grids and new video sections.

  - "al": new albums and EPs, "sg": new singles, from each tracked artist's Deezer discography (site/disco),
    released in the last 30 days (never in the future), newest first.
  - "mv": new music videos, "ly": new lyric videos, "lv": new live and acoustic videos, from the last 14 days
    of official uploads (data.json "fresh") plus new uploads in site/lyrics.json.
-> site/newrel.json. Generated: rebuilt on every deploy, so it is never edited by hand.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LYRIC = re.compile(r"\blyric|\blyrics\b|typograph|\bletras?\b|\bparoles\b|songtext|liedtext|\btesto\b|\blirik\b|\bl[ií]rica\b|가사|歌詞|歌词|\bsing[ -]?along\b|\bwith words\b", re.I)
NOLYR = re.compile(r"karaoke|instrumental|\bminus one\b|backing track|\breact(?:s|ion|ing)?\b|que letra", re.I)
LIVE = re.compile(r"[\(\[|]\s*live\b|\blive (at|from|in|session)\b|ao vivo|en vivo|\bacoustic\b|ac[uú]stico|\bunplugged\b|\bstripped\b|\bone take\b", re.I)
MV = re.compile(r"official (music )?video|music video|v[ií]deo oficial|videoclip|clipe|official video clip|\bm/?v\b", re.I)
AUDIO = re.compile(r"official audio|\(audio\)|\[audio\]|visualizer|visualiser|audio oficial|\bvisual\b", re.I)


def main():
    data = json.loads((SITE / "data.json").read_text(encoding="utf-8"))
    idx = {x["k"]: x for x in data["index"]}
    import csv
    sub = {r["key"]: r.get("subgenre", "") for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    today = date.today().isoformat()
    cut = (date.today() - timedelta(days=30)).isoformat()
    rel, seen = [], set()
    for p in sorted((SITE / "disco").glob("*.json")):
        k = p.stem
        a = idx.get(k)
        if not a or a.get("nc"):
            continue
        try:
            al = json.loads(p.read_text(encoding="utf-8")).get("al") or []
        except ValueError:
            continue
        for r in al:
            d = r.get("d") or ""
            if not (cut <= d <= today) or r.get("id") in seen:
                continue
            seen.add(r.get("id"))
            rel.append({"id": r.get("id"), "ti": r.get("ti"), "ty": r.get("ty") or "single", "d": d, "c": r.get("c", ""),
                        "k": k, "a": a["a"], "g": a.get("g", ""), "s": sub.get(k, ""), "cn": a.get("c", ""), "ln": a.get("l", ""), "lb": r.get("lb", ""), "n": r.get("n") or len(r.get("tr") or []),
                        "f": [x for x in (r.get("ar") or [])[1:4] if x != a["a"]]})
    rel.sort(key=lambda r: (r["d"], r["ty"] != "single"), reverse=True)
    vids, vs = [], set()
    for x in data.get("fresh") or []:
        if x["id"] not in vs:
            vs.add(x["id"])
            vids.append(x)
    lp = SITE / "lyrics.json"
    if lp.exists():
        c14 = (date.today() - timedelta(days=14)).isoformat()
        for x in json.loads(lp.read_text(encoding="utf-8")).get("l") or []:
            if (x.get("p") or "") >= c14 and x["id"] not in vs:
                vs.add(x["id"])
                vids.append(x)
    vids.sort(key=lambda x: x.get("p") or "", reverse=True)
    keep = ("k", "a", "g", "g2", "s", "cn", "ln", "id", "t", "v", "p", "f")
    slim = lambda x: {k: x[k] for k in keep if x.get(k) not in (None, "")}  # noqa: E731
    ly = [slim(x) for x in vids if LYRIC.search(x["t"]) and not NOLYR.search(x["t"])]
    lv = [slim(x) for x in vids if LIVE.search(x["t"]) and not LYRIC.search(x["t"])]
    NOT = re.compile(r"chapter|sermon|devotion|podcast|interview|\breact|remix|teaser|trailer|behind the scenes|\bbts\b|vlog|q ?& ?a|bible study|preach|message|testimony|#shorts", re.I)
    mv = [slim(x) for x in vids if (MV.search(x["t"]) or not AUDIO.search(x["t"])) and not LYRIC.search(x["t"]) and not LIVE.search(x["t"]) and not NOT.search(x["t"])]
    mv.sort(key=lambda x: x.get("p") or "", reverse=True)
    out = {"asof": data.get("asof"), "al": [r for r in rel if r["ty"] in ("album", "ep")][:120], "sg": [r for r in rel if r["ty"] == "single"][:240],
           "mv": mv[:120], "ly": ly[:120], "lv": lv[:80]}
    (SITE / "newrel.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"new releases: {len(out['al'])} albums/EPs, {len(out['sg'])} singles, {len(mv)} music videos, {len(ly)} lyric videos, {len(lv)} live")


if __name__ == "__main__":
    main()
