"""Numbers behind Songwriter Studio (site/v2/studio.js). Runs after v2_data.py and writes three files:

  d/m2/studio.json         Unwritten Scripture: passages churches are teaching that few songs use (Pro and Team)
  d/m2/studio_people.json  producers and writers by genre, from TORCH's credits (Pro and Team)
  d/studio.json            one sample passage, for everyone

What "churches teaching a passage" means here: the passage is named in the title or the description of a video on a church's
YouTube channel. TORCH has no sermon transcripts, so a passage a preacher only reads aloud is not counted. Each church counts
once per passage, so a ten-week series does not look like ten churches. Churches are never listed or ranked.
"Songs" are songs whose lyrics TORCH has matched to a verse in the passage, each song once however many uploads it has.
Nothing here reads a member's draft, and nothing here changes a chart.
"""
import csv, json, math, re, sys, unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DAYS = 120        # how far back a church video still counts
MAX_VERSES = 12   # a longer reading counts for its chapter, but is too long to be one song
MAX_SONGS = 25    # above this a passage is not white space
KEEP = 260
MIN_CHURCHES, MIN_CHAPTER = 2, 3  # named by 2 churches, or sitting in a chapter 3 churches named. One mention alone is not a trend.
TONES = ("lament", "triumph", "gratitude", "surrender", "hope")

# Used only for a passage nobody has read and labelled yet in data/studio_tones.csv.
WORDS = {
    "lament": "weep wept tears mourn mourning cry cried sorrow grief afflicted affliction forsaken trouble troubled desolate perish slain death anguish groan broken woe",
    "triumph": "victory overcome overcometh reign king kingdom throne power strength mighty glory conquer battle sword risen rose exalted enemies triumph crown",
    "gratitude": "thank thanks thanksgiving praise bless blessed joy rejoice gladness sing gift give gave mercy goodness bountiful",
    "surrender": "follow obey servant humble deny cross will yield forsake left repent submit kneel worship commandment lay sacrifice offering hearken",
    "hope": "hope promise wait faith believe light peace comfort save salvation come eternal life new heaven restore heal fear",
}
WORDS = {k: set(v.split()) for k, v in WORDS.items()}


def rd(p, d=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def wr(name, obj):
    p = SITE / "d" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def guess(text):
    ws = re.findall(r"[a-z]+", text.lower())
    c = {t: sum(w in s for w in ws) for t, s in WORDS.items()}
    return max(TONES, key=lambda t: (c[t], t == "hope"))


def level(n):
    return "unwritten" if n == 0 else "low" if n <= 5 else "moderate"


def gaps(S, bible, asof):
    B = S["books"]
    t0 = date.fromisoformat(asof)
    title = lambda r: re.sub(r"[^\w]", "", re.sub(r"[(\[].*?[)\]]", "", r["t"].split(" - ")[-1]).lower()) or r["t"]
    songs = defaultdict(set)
    n_songs = set()
    for r in S["songs"].values():
        if not isinstance(r, dict):  # another upload of a song already in the list
            continue
        key = (r.get("k"), title(r))
        n_songs.add(key)
        for b, c, a, z, *_ in r.get("v") or []:
            for v in range(a, z + 1):
                songs[b, c, v].add(key)
    exact, chap, churches, videos = defaultdict(set), defaultdict(set), set(), 0
    for x in S["sermons"].values():
        try:
            ago = (t0 - date.fromisoformat(x["p"])).days
        except (KeyError, ValueError):
            continue
        if not 0 <= ago <= DAYS:
            continue
        videos += 1
        churches.add(x["k"])
        for b, c, a, z, *_ in x["r"]:
            chap[b, c].add(x["k"])
            if a:
                exact[b, c, a, z].add(x["k"])
    tones = {}
    f = ROOT / "data/studio_tones.csv"
    if f.exists():
        for r in csv.DictReader(f.open(encoding="utf-8")):
            tones[r["ref"]] = (r["tone"], r["theme"])  # tone "skip" = a greeting, a list or a scene nobody would sing
    rows = []
    for (b, c, a, z), own in exact.items():
        if z - a + 1 > MAX_VERSES:
            continue
        n = len(set().union(*(songs[b, c, v] for v in range(a, z + 1))))
        if n > MAX_SONGS:
            continue
        # churches naming any part of these verses: "Luke 2:25-32" and "Luke 2:28-33" are the same story
        near = len(set().union(*(ch for (b2, c2, a2, z2), ch in exact.items() if (b2, c2) == (b, c) and a2 <= z and z2 >= a)))
        if near < MIN_CHURCHES and len(chap[b, c]) < MIN_CHAPTER:
            continue
        rows.append(((near + .15 * len(chap[b, c])) / (1 + math.log2(1 + n) / 2), len(own), near, n, b, c, a, z))
    rows.sort(key=lambda r: (-r[0], -r[1], r[7] - r[6], r[4:]))
    out, taken = [], defaultdict(list)
    for score, _, near, n, b, c, a, z in rows:
        if any(min(z, y) - max(a, x) + 1 > .5 * min(z - a + 1, y - x + 1) for x, y in taken[b, c]):
            continue  # a better cut of the same verses is already in
        taken[b, c].append((a, z))
        ref = f"{B[b][1]} {c}:{a}" + (f"-{z}" if z > a else "")
        text = " ".join(bible[b][c - 1][v - 1] for v in range(a, z + 1))
        tone, theme = tones.get(ref, ("", ""))
        if tone == "skip":
            continue
        out.append({"ref": ref, "b": B[b][0], "bn": B[b][1], "t": "OT" if b < 39 else "NT", "x": text if len(text) <= 420 else text[:400].rsplit(" ", 1)[0] + " …",
                    "ch": near, "cc": len(chap[b, c]), "n": n, "lv": level(n), "tone": tone or guess(text), "th": theme, "s": round(score, 2), **({} if tone else {"g": 1})})
    return {"asof": asof, "days": DAYS, "videos": videos, "churches": len(churches), "songs": len(n_songs), "l": out[:KEEP]}


def people(PJ, IDX):
    """Who is credited on songs in each genre: producers with a TORCH page, and writers who have an artist page."""
    norm = lambda n: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower())
    names = {}
    for k, x in IDX.items():
        names.setdefault(norm(x["a"]), k)
    P = defaultdict(lambda: defaultdict(lambda: [set(), set(), []]))  # genre -> page -> [produced, written, songs]
    who = {}
    for p in PJ.get("producers") or []:
        for s in p.get("songs") or []:
            if s["k"] not in IDX:
                continue
            g = IDX[s["k"]]["g"]
            pages = [("#producer-" + p["k"], p["n"], p.get("im") or "", 0)]
            for w in s.get("wr") or []:
                k = names.get(norm(w)) if len(norm(w)) > 3 else None
                if k:
                    pages.append(("#artist-" + k, IDX[k]["a"], "", 1))
            for h, n, im, role in pages:
                who.setdefault(h, (n, im))
                x = P[g][h]
                x[role].add(s["id"])
                x[2].append((s.get("v") or 0, s["t"][:80], s["a"]))
    out = {}
    for g, l in P.items():
        rows = []
        for h, (pr, wt, ss) in l.items():
            own = h[8:] if h.startswith("#artist-") else ""
            seen, top = set(), []
            for _, t, a in sorted(set(ss), reverse=True):
                if t not in seen and len(top) < 2:
                    seen.add(t)
                    top.append([t, a])
            others = {a for _, _, a in ss if norm(a) != norm(who[h][0])}
            if own and not others:
                continue  # writes only for themselves: not a co-writer lead
            rows.append([h, who[h][0], who[h][1], len(pr), len(wt), len(others), top])
        rows.sort(key=lambda r: (-r[5], -(r[3] + r[4]), r[1]))
        out[g] = rows[:24]
    return out


# torchcharts.com/studio
PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>TORCH Songwriter Studio</title>
<script>location.replace('/#studio')</script><meta http-equiv="refresh" content="0;url=/#studio"><link rel="canonical" href="https://torchcharts.com/"></head><body style="background:#0F172A;color:#F8FAFC;font:17px system-ui,sans-serif;padding:40px"><a style="color:#FFB800" href="/#studio">Open the Songwriter Studio</a></body></html>
"""


def main():
    # One switch: V2.STUDIO in site/v2/shell.js. Off = no data, no /studio address, and the endpoints answer 404.
    made = [SITE / "d/studio.json", SITE / "d/m2/studio.json", SITE / "d/m2/studio_people.json", SITE / "studio/index.html"]
    if not re.search(r"^\s*STUDIO: true,", (SITE / "v2/shell.js").read_text(encoding="utf-8"), re.M):
        for f in made:
            f.unlink(missing_ok=True)
        return print("studio: off (V2.STUDIO in site/v2/shell.js), nothing written")
    made[3].parent.mkdir(exist_ok=True)
    made[3].write_text(PAGE, encoding="utf-8")
    S = rd(SITE / "scripture.json")
    D = rd(SITE / "data.json")
    if not S or not D or not (SITE / "d").exists():
        sys.exit("studio: run scripts/build.py, scripts/scripture.py and scripts/v2_data.py first")
    bible = rd(ROOT / "data/bible/kjv.json")
    IDX = {x["k"]: x for x in D["index"]}
    g = gaps(S, bible, S["asof"])
    wr("m2/studio.json", g)
    ppl = people(rd(SITE / "producers.json", {}), IDX)
    wr("m2/studio_people.json", {"asof": S["asof"], "g": ppl})
    sample = next((x for x in g["l"] if x["lv"] == "unwritten" and x["th"]), g["l"][0] if g["l"] else None)
    wr("studio.json", {k: g[k] for k in ("asof", "days", "videos", "churches", "songs")} | {"n": len(g["l"]), "lv": dict(Counter(x["lv"] for x in g["l"])), "sample": sample})
    print(f"studio: {len(g['l'])} passages {dict(Counter(x['lv'] for x in g['l']))}, {sum('g' in x for x in g['l'])} tones guessed, from {g['videos']} videos by {g['churches']} churches; people in {len(ppl)} genres {dict((k, len(v)) for k, v in ppl.items())}")


if __name__ == "__main__":
    main()
