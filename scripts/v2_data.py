"""V2: cut the big data files into small ones the page loads only when it needs them, and work out the numbers
behind the V2 pages (Radar, Insights, Why It Moved, Pew to Playlist, Scripture Map, Countdown, Six Degrees).

Runs after build.py, similar.py and the other builders; everything lands in site/d/ (never saved to the repo).
Nothing here changes a rank. Growth always compares the SAME videos on both days, so finding more of an
artist's videos never looks like growth.

  d/core.json            first paint: counts, pick lists, today's World top 100, No. 1 of each genre and country
  d/c/<p>-w-<genre>.json one World chart (p = week | day | month)
  d/c/<p>-r-<place>.json the all-genre chart of one country or language (<p>-x-<place>.json: its genre charts)
  d/people.json, av.json every artist (names) and photo ids, only for pages that list all artists
  d/fresh|shorts|talks.json
  d/q/<00-ff>.json       song and album search, by the first three letters of each word
  d/k.json               the search box (Cmd+K): artists, top songs, shows, labels, producers, churches
  d/scr/...              Bible: base, 128 song shards, one file per part of a book, one per topic
  d/hy.json              every version of each classic hymn
  d/radar|insights|miles|pew|smap|graph.json   V2 pages
  artists/<key>.json     gets why / near / wh added; artists with no songs move into d/a/<00-7f>.json
"""
import gzip, json, math, re, shutil, sys, unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import XMAS, song_ok  # noqa: E402  same rules as the charts
import v2_member_data  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OUT = SITE / "d"
slug = lambda s: re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", fold(s)))


def fold(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "") if not unicodedata.combining(c)).lower()


def fnv(s):
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def rd(name, default=None):
    p = SITE / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {} if default is None else default


def wr(name, obj):
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def split(name, full, free):
    """The free cut in d/, everything in d/m2/ (Pro)."""
    wr(name, free(full))
    wr("m2/" + name, full)


def daydiff(a, b):
    return max(1, (date.fromisoformat(b) - date.fromisoformat(a)).days)


def load_views():
    """{day: {video id: views}} for every day saved, plus the newest snapshot's videos per artist."""
    views, latest = {}, None
    for p in sorted((ROOT / "data/snapshots").glob("*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        views[s["date"]] = {v["id"]: v["v"] or 0 for l in s["artists"].values() for v in l}
        latest = s
    for p in sorted((ROOT / "data/daily").glob("*.json.gz")):
        views.setdefault(p.name[:10], json.loads(gzip.decompress(p.read_bytes())))
    return views, latest


def gains(views, keep=14):
    """Views a day for each video between consecutive saved days: [(day, {id: views a day})]. Same videos only."""
    ds = sorted(views)[-(keep + 1):]
    out = []
    for a, b in zip(ds, ds[1:]):
        gap, va, vb = daydiff(a, b), views[a], views[b]
        out.append((b, {i: max(0, vb[i] - va[i]) / gap for i in vb.keys() & va.keys()}))
    return out


def spark(vals):
    """Shape only (0-99): the page draws the trend without shipping view counts."""
    vals = [v for v in vals if v is not None]
    if len(vals) < 2:
        return None
    hi = max(vals)
    return [round(99 * v / hi) for v in vals] if hi else None


def main():
    D = rd("data.json")
    if not D:
        sys.exit("site/data.json is missing: run scripts/build.py first")
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    IDX = {x["k"]: x for x in D["index"]}
    AV = D["av"]
    name = lambda k: IDX.get(k, {}).get("a", k)
    views, latest = load_views()
    G = gains(views)
    last_day, last = G[-1] if G else ("", {})
    asof = max(D["asof"], last_day)

    # ---- like-for-like history: per artist and per video ----------------------------------------------------
    okv = {k: [v for v in l if song_ok(v)] for k, l in latest["artists"].items() if k in IDX}
    vid = {v["id"]: (k, v) for k, l in okv.items() for v in l}
    adays = {}
    for k, l in okv.items():
        # Only videos measured on every step count, so a day with more videos tracked is not "growth". Artists first read
        # after tracking began use the longest run of recent days that still covers most of today's views.
        tot = sum(last.get(v["id"], 0) for v in l)
        for n in range(len(G), 0, -1):
            ids = [v["id"] for v in l if all(v["id"] in g for _, g in G[-n:])]
            if ids and (n == 1 or sum(last[i] for i in ids) >= .6 * tot):
                adays[k] = [sum(g[i] for i in ids) for _, g in G[-n:]]
                break
    sp_song = lambda i: spark([g.get(i) for _, g in G])

    # ---- who made it and who put it out: carried with the rows, so no page needs the two big files ------------
    PJ, LJ = rd("producers.json"), rd("labels.json")
    pk = lambda n: re.sub(r"[^a-z0-9]", "", fold(n))
    pname = {pk(x["n"]): x["k"] for x in PJ.get("producers") or []}
    cred = {}
    for x in PJ.get("producers") or []:
        for y in x.get("songs") or []:
            c = cred.setdefault(y["id"], {"p": [], "w": [], "u": ""})
            c["p"].append([x["k"], x["n"]])
            c["w"] += [w for w in y.get("wr") or [] if w not in c["w"]]
            c["u"] = c["u"] or y.get("gu") or ""
    prod = {}
    for key, ns in (PJ.get("credits") or {}).items():
        i = key.split(":", 1)[1]
        prod[i] = [[pname.get(pk(n), ""), n] for n in ns[:3]]
        c = cred.setdefault(i, {"p": [], "w": [], "u": ""})
        c["x"] = [n for n in ns if pk(n) not in {pk(b) for _, b in c["p"]}]
    lab_by = {x["k"]: x for x in LJ.get("labels") or []}
    lab_of = {k: lab_by[v] for k, v in (LJ.get("by") or {}).items() if v in lab_by}

    # ---- charts ----------------------------------------------------------------------------------------------
    def slim(x, song):
        x = {k: v for k, v in x.items() if k not in ("ids", "ch") and v not in ("", None, [])}
        s = sp_song(x["id"]) if song else spark(adays.get(x["k"], []))
        if s:
            x["sp"] = s
        if song and x["id"] in prod:
            x["pr"] = prod[x["id"]]
        return x

    def chunk(so, ar):
        return {"s": [slim(x, 1) for x in so or []], "a": [slim(x, 0) for x in ar or []],
                "av": {x["k"]: AV[x["k"]] for x in ar or [] if x["k"] in AV}}

    pers = {"week": D, **D.get("periods", {})}
    rg = {}
    for p, P in pers.items():
        for g in D["genres"]:
            wr(f"c/{p}-w-{slug(g)}.json", chunk(P["songs"].get(g), P["artists"].get(g)))
        for r, gs in P["rsongs"].items():
            c = {"s": {}, "a": {}, "av": {}}
            for g in {*gs, *P["rartists"].get(r, {})}:
                z = chunk(gs.get(g), P["rartists"].get(r, {}).get(g))
                c["s"][g], c["a"][g] = z["s"], z["a"]
                c["av"].update(z["av"])
            # the all-genre chart opens first; the genre charts of the place come when one is picked
            wr(f"c/{p}-r-{slug(r)}.json", {"s": {"All": c["s"].pop("All", [])}, "a": {"All": c["a"].pop("All", [])}, "av": {x["k"]: AV[x["k"]] for x in P["rartists"].get(r, {}).get("All", []) if x["k"] in AV}})
            wr(f"c/{p}-x-{slug(r)}.json", c)
            rg.setdefault(p, {})[r] = [g for g in D["genres"] if gs.get(g) or P["rartists"].get(r, {}).get(g)]
    hp = "day" if "day" in pers and D["mode"] != "weekly" else "week"
    H = pers[hp]
    ranks = make_deep(D, slim, AV, hp, H)
    lite = lambda l, n: [slim(x, "id" in x) for x in (l or [])[:n]]
    core = {k: D[k] for k in ("asof", "mode", "prev", "subs", "genres", "counts", "regions", "langs", "shorts_n", "alk")}
    core["v2"] = 1
    core["rg"] = rg
    core["wg"] = {p: [g for g in D["genres"] if P["songs"].get(g) or P["artists"].get(g)] for p, P in pers.items()}
    core["pers"] = {p: {"asof": P["asof"], "prev": P["prev"]} for p, P in pers.items() if p != "week"}
    core["hreg"] = [r for r in D["rsongs"] if not r.startswith("lang:") and len(D["rsongs"][r].get("All", [])) >= 10]
    core["hp"] = hp
    core["s"] = lite(H["songs"].get("All"), 100)
    core["a"] = lite(H["artists"].get("All"), 100)
    core["ws"], core["wa"] = lite(D["songs"].get("All"), 5), lite(D["artists"].get("All"), 8)
    core["g1"] = {g: lite(l, 1)[0] for g, l in H["songs"].items() if g != "All" and l}
    core["r1"] = {r: lite(gs["All"], 1)[0] for r, gs in H["rsongs"].items() if gs.get("All") and not r.startswith("lang:")}
    us = "United States"
    core["us"] = {"s": lite(H["rsongs"].get(us, {}).get("All"), 5), "a": lite(H["rartists"].get(us, {}).get("All"), 5)}
    core["av"] = {k: AV[k] for k in {x["k"] for x in core["a"][:40] + core["wa"] + core["us"]["a"]} if k in AV}
    wr("people.json", [[x["k"], x["a"], x["g"], x["c"], x["l"], x.get("cw", 0), x.get("nc", 0), x.get("fk", 0)] for x in D["index"]])
    wr("av.json", AV)
    wr("fresh.json", [slim(x, 1) for x in D["fresh"]])
    wr("shorts.json", {"s": D["shorts"], "a": D["sartists"], "av": {x["k"]: AV[x["k"]] for x in D["sartists"] if x["k"] in AV}})
    wr("talks.json", D["talks"])

    # ---- where each song charts (song pages used to scan every country's chart) ------------------------------
    where = defaultdict(list)
    for g, l in D["songs"].items():
        for i, x in enumerate(l):
            where[x["id"]].append([i + 1, "", g])
    for r, gs in D["rsongs"].items():
        for g, l in gs.items():
            for i, x in enumerate(l):
                where[x["id"]].append([i + 1, r, g])

    # ---- search ----------------------------------------------------------------------------------------------
    STOP = {"official", "video", "lyric", "lyrics", "feat", "the", "and", "with", "music", "audio", "clipe", "oficial", "ao", "vivo", "live", "ft"}
    words = lambda t: {w for w in re.split(r"[^\w]+", fold(t)) if len(w) >= 2}
    songs = rd("search.json", [])
    disco = rd("disco_index.json", [])
    Q = [{} for _ in range(256)]

    def put(kind, text, row, cap):
        for w in {x[:3] for x in words(text) if x not in STOP}:
            l = Q[fnv(w) & 255].setdefault(w, {"s": [], "a": []})[kind]
            if len(l) < cap:
                l.append(row)

    for i, t, k, v, p in songs:  # already sorted by views
        put("s", t + " " + name(k), [i, t, k, v, p], 600)
    owners = defaultdict(list)
    for r in disco:
        owners[r[0]].append(r[2])
        put("a", r[1] + " " + name(r[2]), r, 100)
    for n, b in enumerate(Q):
        wr(f"q/{n:02x}.json", b)
    wr("co.json", {i: ks for i, ks in owners.items() if len(ks) > 1})
    day_rank = {x["id"]: n + 1 for n, x in enumerate(H["songs"]["All"])}
    akeys = [x["k"] for x in D["index"]]
    apos = {k: n for n, k in enumerate(akeys)}
    gpos = {g: n for n, g in enumerate(D["genres"])}
    reach = {k: sum(v["v"] or 0 for v in l) for k, l in okv.items()}
    arank = {x["k"]: n + 1 for n, x in enumerate(H["artists"]["All"])}
    media, labels, prods, pods, aw = rd("media.json"), rd("labels.json"), rd("producers.json"), rd("podcasts.json"), rd("awards.json")
    shows = {x["k"]: x for f in ("pod/audio.json", "pod/shows.json") for x in rd(f).get("shows", [])}  # curated podcasts, each with its own link
    top_s = sorted(songs, key=lambda r: (-(last.get(r[0], 0)), -r[3]))[:5000]
    wr("k.json", {
        "g": D["genres"],
        "a": [[k, IDX[k]["a"], gpos.get(IDX[k]["g"], -1), arank.get(k, 0), round(math.log10(reach.get(k, 0) + 1) * 10), " ".join(IDX[k].get("fk", []))] for k in akeys],
        "s": [[i, t, apos.get(k, -1), day_rank.get(i, 0)] for i, t, k, v, p in top_s if k in apos],
        "m": [[k, o["n"], o.get("sec") or "media", o.get("cat", "")] for k, o in (media.get("outlets") or {}).items()],
        "p": [[x["t"], x.get("h", ""), x["k"]] for x in shows.values()] + [[x["t"], x.get("au", "")] for x in (pods.get("l") or [])[:300]],
        "l": [[x["k"], x["n"]] for x in (labels.get("labels") or []) if not x.get("ind") and x.get("arts") and x.get("pg") != 0][:700],
        "r": [[x["k"], x["n"]] for x in (prods.get("producers") or [])[:900]],
        "w": aw.get("shows") or [],
    })

    # ---- Bible -----------------------------------------------------------------------------------------------
    S = rd("scripture.json", {"books": [], "topics": [], "songs": {}, "text": {}})
    bible_top = bible(S, vid, last, IDX) if S["books"] else {}

    # ---- hymns: every version ---------------------------------------------------------------------------------
    hn = lambda s: re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", re.sub(r"&", "and", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()))).strip()
    HY = rd("hymns.json", [])
    hm = {hn(t): n for n, h in enumerate(HY) for t in [h["t"], *h["a"]]}
    hv = defaultdict(list)
    for i, t, k, v, p in songs:
        a = name(k)
        c = [x for x in re.split(r"\s+[-–|•]\s+", re.sub(r"\s*[(\[][^)\]]*[)\]]", "", t))]
        if len(c) > 1 and a.lower()[:5] in c[0].lower():
            c = c[1:]
        for part in (q for x in c for q in re.split(r"\s*/\s*", x)):
            if hn(part) in hm:
                hv[hm[hn(part)]].append([i, t, k, v, p, a, IDX.get(k, {}).get("g", "")])
                break
    wr("hy.json", {str(n): l[:400] for n, l in hv.items()})

    # ---- V2 pages --------------------------------------------------------------------------------------------
    radar, info = make_radar(D, IDX, AV, adays, okv, last, G, aw, arank, reach)
    SOC, AIR = (json.loads(x.read_text(encoding="utf-8")) if x.exists() else {} for x in (SITE.parent / "data/social_stats.json", SITE.parent / "data/airplay.json"))
    why = make_why(D, IDX, okv, last, info, aw, asof, H)
    miles = make_miles(IDX, okv, G)
    # Members' data has its own folders, and functions/d/m1 and m2 check the membership before Cloudflare sends a file:
    # d/ = free, d/m1/ = Torchbearer and up, d/m2/ = Pro and up. Put nothing in d/ that only a member may have.
    for d, nm, nr in (("", 12, 10), ("m1/", 50, 50), ("m2/", None, None)):
        wr(d + "miles.json", {"asof": asof, "n": len(miles), "wk": sum(m["e"] <= 7 for m in miles), "l": miles[:nm]})
        l = radar[:nr]
        wr(d + "radar.json", {"asof": asof, "days": len(G), "n": len(radar), "l": l, "why": {r[0]: why[r[0]][0]["x"] for r in l if why.get(r[0])}})
    make_pew(IDX, vid, last, asof)
    every = {v["id"]: (k, v) for k, l in latest["artists"].items() if k in IDX for v in l}
    make_insights(D, IDX, G, every, last, asof, miles, radar, why, bible_top, AV)
    make_graph(IDX, AV, reach)
    make_birthdays(IDX, reach, asof)
    proof, vel = make_proof(IDX, adays, S), velocity(views, okv, IDX)
    member = v2_member_data.make(ROOT, wr, rd, IDX, views, G, last, okv, vid, adays, cred, S, ranks, info, XMAS, asof, spark)

    card = v2_member_data.card(ROOT, D, H, hp, IDX, AV, asof)

    # ---- artist pages ----------------------------------------------------------------------------------------
    near = defaultdict(list)
    for m in miles:
        near[m["k"]].append(m)
    mv = Counter()
    sh, pro = defaultdict(dict), defaultdict(dict)
    RD = {r[0]: r for r in radar}
    for f in (SITE / "artists").glob("*.json"):
        p = json.loads(f.read_text(encoding="utf-8"))
        k = p["k"]
        if not p["songs"] and not p.get("tk") and not p["charts"]:
            sh[fnv(k) & 127][k] = {**p, "simx": [[s, name(s), IDX.get(s, {}).get("g", ""), AV.get(s, "")] for s in p.get("sim", [])]}
            f.unlink()
            mv["moved"] += 1
            continue
        for s in p["songs"]:
            if s["id"] in where:
                s["wh"] = sorted(where[s["id"]])[:24]
            z = sp_song(s["id"]) if s.get("c") or s.get("vh") else None
            if z:
                s["sp"] = z
            if s["id"] in cred:
                s["cr"] = {a: b for a, b in cred[s["id"]].items() if b}
            if s["id"] in day_rank:
                s["dr"] = day_rank[s["id"]]
        w = why.get(k, [])
        p["why"], p["whyn"] = w[:1], len(w)  # the full timeline is a member file
        rk = {s["id"]: ranks[s["id"]] for s in p["songs"] if s["id"] in ranks}
        at = {r[0] for r in rk.values() if r[0]}
        if at and max(at) > 100:
            p["n1k"] = len(at)  # how many of their songs rank, free to see; where they rank is in the member file
        extra = {**proof.get(k, {}), **member.get(k, {}), **({"rk": rk} if rk else {}), **({"why": w} if len(w) > 1 else {}), **({"vel": vel[k]} if k in info and k in vel else {})}
        if k in info:
            extra.update(card(p, info[k], {i: r[0] for i, r in rk.items() if r[0]}))
        if extra:
            pro[fnv(k) & 127][k] = extra
        # Optional: data/social_stats.json and data/airplay.json ({artistKey: {...}}). No file or no row = the page shows nothing.
        for fld, src in (("socials", SOC), ("airplay", AIR)):
            p.pop(fld, None)
            if src.get(k):
                p[fld] = src[k]
        p["near"] = near.get(k, [])[:4]
        p["simx"] = [[s, name(s), IDX.get(s, {}).get("g", ""), AV.get(s, "")] for s in p.get("sim", [])]
        p["cw"] = IDX.get(k, {}).get("cw", 0)
        if k in lab_of:
            l = lab_of[k]
            p["lab"] = [l["k"], l["n"], l.get("ind", 0), l.get("pg", 1)]
        if k in info:
            p["v2"] = {**info[k], "dr": arank.get(k, 0), "sp": spark(adays.get(k, []))}
        f.write_text(json.dumps(p, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for n, o in sh.items():
        wr(f"a/{n:02x}.json", o)
    for n, o in pro.items():
        wr(f"m2/a/{n:02x}.json", o)  # one-sheet stats, song ranks to #1000 and the Why It Moved timeline

    # What the home page shows from V2 (small)
    core["mini"] = {"radar": [[r[0], r[1], r[2], r[6], r[8]] for r in radar[:5]], "why": why.get(H["artists"]["All"][0]["k"], [])[:1] if H["artists"]["All"] else [],
                    "miles": len([m for m in miles if m["e"] <= 7]), "next": miles[0] if miles else None}
    for r in radar[:5]:
        if r[0] in AV:
            core["av"][r[0]] = AV[r[0]]
    wr("asof.json", {"asof": asof})
    wr("core.json", core)
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"v2: core {(OUT / 'core.json').stat().st_size // 1024} KB, {sum(1 for _ in OUT.rglob('*.json'))} files, {size // 1048576} MB; "
          f"{len(radar)} artists on Radar, {len(miles)} milestones, {mv['moved']} song-less profiles packed")


# ------------------------------------------------------------------------------------------------------------------
def bible(S, vid, last, IDX):
    songs = S["songs"]
    row = lambda i: songs[songs[i]] if isinstance(songs.get(i), str) else songs.get(i)
    text = S["text"]
    ref = defaultdict(list)       # b.c.v -> ids
    per_ch, per_b, tp = Counter(), Counter(), defaultdict(list)
    full = [(i, r) for i, r in songs.items() if isinstance(r, dict)]
    for i, r in full:
        for t in r.get("tp", []):
            tp[t].append(i)
        for b in {v[0] for v in r.get("v", [])}:
            per_b[b] += 1
        for b, c, v, to, *_ in r.get("v", []):
            per_ch[(b, c)] += 1
            for n in range(v, to + 1):
                l = ref[(b, c, n)]
                if i not in l:
                    l.append(i)
    sc = lambda i: row(i).get("sc") or 0
    mini = lambda i: {k: row(i)[k] for k in ("k", "a", "t") if k in row(i)} | {"sc": sc(i), "v": [v[:4] for v in row(i).get("v", [])]}
    # songs: everything a song page needs, verse text included
    sh = [{"songs": {}, "text": {}} for _ in range(128)]
    for i, r in songs.items():
        o = sh[fnv(i) & 127]
        rr = row(i)
        if not rr:
            continue
        o["songs"][i] = {k: v for k, v in rr.items() if k != "sc"}
        for b, c, v, to, *_ in rr.get("v", []):
            for n in range(v, min(to, v + 12) + 1):
                key = f"{b}.{c}.{n}"
                if key in text:
                    o["text"][key] = text[key]
    for n, o in enumerate(sh):
        wr(f"scr/s/{n:02x}.json", o)
    # chapters: parts of a book, about 250 songs' worth of rows each
    parts = {}
    for b in range(66):
        chs = sorted(c for (x, c) in per_ch if x == b)
        cur, files, seen = {"v": {}, "songs": {}}, [], []
        for c in chs:
            for (b2, c2, n), ids in ((k, l) for k, l in ref.items() if k[0] == b and k[1] == c):
                top = sorted(ids, key=sc, reverse=True)
                cur["v"][f"{b2}.{c2}.{n}"] = [len(ids), top[:30]]
                for i in top[:30]:
                    cur["songs"][i] = mini(i)
            seen.append(c)
            if len(cur["songs"]) > 500:
                files.append((seen, cur))
                cur, seen = {"v": {}, "songs": {}}, []
        if seen:
            files.append((seen, cur))
        for n, (cs, o) in enumerate(files):
            wr(f"scr/b/{b}-{n}.json", o)
            for c in cs:
                parts[f"{b}.{c}"] = n
    for t, ids in tp.items():
        ids.sort(key=sc, reverse=True)
        vc = Counter(tuple(v[:4]) for i in ids for v in row(i).get("v", []))
        tv = [[*v, n] for v, n in vc.most_common(8)]
        wr(f"scr/t/{t}.json", {"n": len(ids), "ids": ids[:300], "songs": {i: mini(i) for i in ids[:300]}, "tv": tv,
                               "text": {f"{b}.{c}.{n}": text.get(f"{b}.{c}.{n}", "") for b, c, v, to, _ in tv for n in range(v, to + 1)}})
    top, seen = [], set()
    for k, ids in sorted(ref.items(), key=lambda x: -len(x[1])):
        sig = (k[0], k[1], tuple(sorted(ids)))
        if sig not in seen:
            seen.add(sig)
            top.append([*k, len(ids), text.get("%d.%d.%d" % k, "")])
        if len(top) >= 12:
            break
    # verse of the day: verses at least three songs draw on, a readable length
    vod = [[*k, len(l), text["%d.%d.%d" % k]] for k, l in sorted(ref.items()) if len(l) >= 6 and 45 <= len(text.get("%d.%d.%d" % k, "")) <= 190]
    step = max(1, len(vod) // 366)
    wr("scr/base.json", {"books": S["books"], "topics": S["topics"], "n": len(full), "bc": dict(per_b), "cc": {f"{b}.{c}": n for (b, c), n in per_ch.items()},
                         "tc": {t: len(l) for t, l in tp.items()}, "parts": parts, "top": top})
    wr("votd.json", {"books": S["books"], "l": vod[::step]})
    # Scripture Map: how much of today's Scripture-tied listening sits in each book
    bv, chv, bt, bsongs = Counter(), Counter(), defaultdict(Counter), Counter()
    tot = tagged = 0.0
    for i, g in last.items():
        if i not in vid:
            continue
        tot += g
        r = songs.get(i)
        vs = r.get("v") or [] if isinstance(r, dict) else []  # alternate uploads of a song are left out
        if not vs:
            continue
        tagged += g
        # A song counts once, under the main passage it draws on, so the books add up to the whole.
        b = vs[0][0]
        bv[b] += g
        bsongs[b] += 1
        bt[b][i] += g
        chv[(b, vs[0][1])] += g
    hi = max(bv.values(), default=1)
    n_ = lambda i: [i, vid[i][0], vid[i][1]["t"][:100], IDX.get(vid[i][0], {}).get("a", "")]
    split("smap.json", {"books": [b[:3] for b in S["books"]], "tied": round(100 * tagged / tot, 1) if tot else 0, "day": last and round(tagged),
                     "b": {b: {"i": round(100 * (g / hi) ** .5), "r": n + 1, "sh": round(100 * g / tagged, 1), "n": bsongs[b], "v": round(g),
                               "c": [[c, round(100 * x / g)] for (_, c), x in sorted(((k, x) for k, x in chv.items() if k[0] == b), key=lambda z: -z[1])[:6]],
                               "s": [n_(i) for i, _ in bt[b].most_common(8)]} for n, (b, g) in enumerate(bv.most_common()) if g}},
          lambda o: {**o, "b": {b: {**x, "c": x["c"][:1], "s": x["s"][:2]} for b, x in o["b"].items()}})
    return {"psalms": round(bv[18]), "book": [[S["books"][b][1], round(g)] for b, g in bv.most_common(8)], "tied": round(100 * tagged / tot, 1) if tot else 0}


# ------------------------------------------------------------------------------------------------------------------
def make_radar(D, IDX, AV, adays, okv, last, G, aw, arank, reach):
    """Momentum = views a day now against the days before, same videos only. Stage and score are TORCH's own."""
    year = date.fromisoformat(D["asof"]).year
    wins = Counter({k: sum(1 for x in l if x.get("r") == "win") for k, l in (aw.get("a") or {}).items()})
    sung = {a["k"]: a["n"] for a in ((rd("church_songs.json").get("ins") or {}).get("artists") or [])}
    debut, dead = {}, {}
    for k in adays:
        ys = []
        for f in (SITE / "disco" / f"{k}.json",):
            if f.exists():
                try:
                    ys += [int(x["d"][:4]) for x in json.loads(f.read_text(encoding="utf-8")).get("al", []) if (x.get("d") or "")[:4].isdigit()]
                except ValueError:
                    pass
        f = SITE / "artists" / f"{k}.json"
        if f.exists():
            p = json.loads(f.read_text(encoding="utf-8"))
            b = p.get("bio") or {}
            dead[k] = bool(b.get("died") or b.get("ended"))
            if (b.get("formed") or "")[:4].isdigit():
                ys.append(int(b["formed"][:4]))
        ys += [int(v["p"][:4]) for v in okv[k] if v.get("p")]
        ys = [y for y in ys if 1900 < y <= year]
        if ys:
            debut[k] = min(ys)
    now = {k: l[-1] for k, l in adays.items()}
    ranked = sorted(now, key=now.get)
    pct = {k: n / max(1, len(ranked) - 1) for n, k in enumerate(ranked)}
    info, rows = {}, []
    for k, l in adays.items():
        base = sum(l[:-1]) / len(l[:-1]) if len(l) > 1 else 0
        m = l[-1] / base if base else 0
        elig = base >= 500 and l[-1] >= 1000 and len(l) > 1
        yrs = year - debut.get(k, year)
        tot = reach.get(k, 0)
        if dead.get(k) or yrs >= 25:
            stage = "Legacy"
        elif tot >= 50e6 or l[-1] >= 100e3 or wins[k] >= 3:
            stage = "Established"
        elif yrs <= 4 or tot < 2e6:
            stage = "Emerging"
        else:
            stage = "Rising"
        mp = max(0, min(1, .5 + math.log2(m) / 3)) if m and elig else .4
        score = 100 * (.55 * pct[k] + .25 * mp + .1 * min(1, (wins[k] + 2 * sung.get(k, 0)) / 12) + .1 * min(1, len(okv[k]) / 60))
        info[k] = {"st": stage, "sc": round(score), "m": round(m, 2) if elig else None, "p": round(100 * pct[k], 1), "y": debut.get(k)}
        if elig and len(l) > 2:  # at least two earlier days to compare with
            # velocity: how far above normal today is, damped for tiny audiences
            vel = (m - 1) * math.log10(l[-1])
            rows.append([k, IDX[k]["a"], IDX[k]["g"], IDX[k]["c"], stage, round(score), round(m, 2), round(vel, 2), spark(l), arank.get(k, 0), AV.get(k, "")])
    rows.sort(key=lambda r: -r[7])
    return rows, info


def make_why(D, IDX, okv, last, info, aw, asof, H):
    """Possible reasons an artist is moving, strongest first. Never stated as fact: the page says "possible"."""
    t0 = date.fromisoformat(asof)

    def ago(s):
        try:
            return (t0 - date.fromisoformat((s or "")[:10])).days
        except ValueError:
            return 9999

    R = defaultdict(list)
    add = lambda k, s, t, dt, x, h="": k in IDX and R[k].append({"t": t, "d": dt, "x": x, "h": h, "s": round(s, 1)})
    fd = lambda s: f"{date.fromisoformat(s[:10]):%b} {int(s[8:10])}"
    nr = rd("newrel.json")
    for sec in ("al", "sg"):
        for r in nr.get(sec, []):
            n = ago(r["d"])
            if -1 <= n <= 21:
                add(r["k"], 9 - n / 4 + (1 if sec == "al" else 0), "release", r["d"], f"{'Album' if r['ty'] == 'album' else 'EP' if r['ty'] == 'ep' else 'Single'} “{r['ti'][:60]}” came out {fd(r['d'])}", f"#album-{r['id']}-{r['k']}")
    for k, l in okv.items():
        tot = sum(last.get(v["id"], 0) for v in l)
        if tot < 300:
            continue
        for v in sorted(l, key=lambda v: v["p"], reverse=True)[:3]:
            n = ago(v["p"]) if v.get("p") else 99
            if 0 <= n <= 14 and last.get(v["id"], 0) > .05 * tot:
                add(k, 8 - n / 4, "release", v["p"], f"New video “{v['t'][:70]}” went up {fd(v['p'])}", f"#song-{k}.{v['id']}")
                break
        b = max(l, key=lambda v: last.get(v["id"], 0))
        share = last.get(b["id"], 0) / tot
        if share >= .35 and len(l) > 3:
            add(k, 3 + 4 * share, "song", asof, f"One song is doing the lifting: “{b['t'][:70]}” drives {round(100 * share)}% of today's views", f"#song-{k}.{b['id']}")
        xm = sum(last.get(v["id"], 0) for v in l if XMAS.search(v["t"])) / tot
        if xm >= .25 and t0.month in (11, 12):
            add(k, 4 + 5 * xm, "season", asof, f"Christmas season: {round(100 * xm)}% of today's views are on Christmas songs", "#songs")
    for x in rd("events.json").get("events", []):
        n = -ago(x["d"])
        if 0 <= n <= 30:
            for k in {x["k"], *x.get("ks", [])}:
                if k and not any(r["t"] == "tour" for r in R[k]):
                    add(k, 6 - n / 8, "tour", x["d"], f"On the road: {(x.get('v') or x.get('tour') or 'a show')[:50]}{', ' + x['c'] if x.get('c') else ''} on {fd(x['d'])}", "#events")
    for x in rd("buzz.json").get("l", []):
        if x["v7"] >= 700 and x["p7"] and x["v7"] >= 1.35 * x["p7"]:
            add(x["k"], min(8, 3 + x["v7"] / x["p7"]), "wiki", asof, f"Wikipedia page reads are up {round(100 * (x['v7'] / x['p7'] - 1))}% in a week", "#buzz")
    names = {fold(x["a"]): k for k, x in IDX.items() if len(x["a"]) >= 6 and not x.get("cw") and (" " in x["a"] or len(x["a"]) >= 9)}
    rx = re.compile(r"[a-z0-9][a-z0-9'’&.-]*")
    for n in rd("news.json").get("items", []):
        if not 0 <= ago(n["d"]) <= 14:
            continue
        w = rx.findall(fold(n["t"]).replace("’", "'"))
        w = [re.sub(r"('s)?[.,'-]*$", "", x) for x in w]
        for size in (1, 2, 3, 4):
            for i in range(len(w) - size + 1):
                k = names.get(" ".join(w[i:i + size]))
                if k and not any(r["t"] == "news" for r in R[k]):
                    add(k, 6 - ago(n["d"]) / 4, "news", n["d"][:10], f"In the news: “{n['t'][:80]}” ({n['o']})", n["u"])
    CS = rd("church_songs.json")
    best = {}
    for x in (CS.get("charts") or {}).get("week", []):
        if x.get("k") and (x["k"] not in best or x["n"] > best[x["k"]]["n"]):
            best[x["k"]] = x
    for k, x in best.items():
        if x["n"] >= 2:
            add(k, min(8, 3 + x["n"] / 3), "church", x["last"], f"{x['n']} churches sang “{x['t'][:60]}” in the last week", "#churchsongs")
    for k, l in (aw.get("a") or {}).items():
        l = [x for x in l if x.get("y") == t0.year and x.get("s") and "TORCH" not in x["s"].upper()]
        if l:
            w = sorted(l, key=lambda x: x.get("r") != "win")[0]
            add(k, 3.5 if w.get("r") == "win" else 2.5, "award", str(t0.year), f"{t0.year} {w['s']} {'win' if w.get('r') == 'win' else 'nomination'}: {w['c'][:60]}", "#awards")
    for ds in (rd("onthisday.json").get("days") or {}).values():
        for b in ds.get("b", []):
            if b.get("kind") == "born" and 0 <= ago(ds["date"]) <= 2:
                add(b["k"], 2, "birthday", ds["date"], f"Birthday on {fd(ds['date'])}", "")
    for k in R:
        R[k].sort(key=lambda r: -r["s"])
        for r in R[k]:
            r.pop("s")
    return {k: l[:8] for k, l in R.items()}


STEPS = [1e5, 5e5, 1e6, 5e6, 10e6, 50e6, 100e6, 250e6, 500e6, 1e9, 2e9]


def make_miles(IDX, okv, G):
    """Songs about to pass a round number, at the newest day's pace (same video, day against day)."""
    out = []
    for k, l in okv.items():
        for v in l:
            n = v["v"] or 0
            m = next((s for s in STEPS if s > n), None)
            if not m or n < .95 * m:
                continue
            pace = [g[v["id"]] for _, g in G if v["id"] in g]
            if len(pace) < 2 or v["id"] not in G[-1][1] or not pace[-1]:  # read more than once, and in the newest reading
                continue
            p = pace[-1]
            eta = (m - n) / p
            if eta <= 60:
                out.append({"i": v["id"], "k": k, "a": IDX[k]["a"], "g": IDX[k]["g"], "c": IDX[k]["c"], "t": v["t"][:110], "m": int(m), "p": round(100 * n / m, 2), "e": round(eta, 2)})
    out.sort(key=lambda x: x["e"])
    return out


def make_deep(D, slim, AV, hp, H):
    """The TORCH 1000: positions 101-1000 of every chart, opened only from the bottom of a chart.
    d/m1/x/ has 101-250 (Torchbearer), d/m2/x/ has 251-1000 (Pro and Team, a file per place and genre because they are long).
    build.py leaves them in data/deep.json, keyed the way it keeps chart history: "day:songs:Gospel@Brazil".
    Answers {video id: [rank on the main chart or 0, rank in its genre or 0, that genre]} for the artist pages, from the period the site opens on."""
    ranks = defaultdict(lambda: [0, 0, ""])

    def note(g, rows, first):
        for n, x in enumerate(rows, first):
            for i in {x["id"], *x.get("ids", ())}:  # every upload of the song
                if g == "All":
                    ranks[i][0] = ranks[i][0] or n
                elif g == x["g"]:
                    ranks[i][1:] = [ranks[i][1] or n, g]

    for g, l in H["songs"].items():
        note(g, [x for x in l if x["sc"] > 0], 1)
    f = ROOT / "data/deep.json"
    if not f.exists():
        return dict(ranks)
    new = lambda: {"s": [], "a": [], "av": {}}
    world, place, long = defaultdict(new), defaultdict(dict), defaultdict(new)
    for key, rows in json.loads(f.read_text(encoding="utf-8")).items():
        chart, _, r = key.partition("@")
        b = chart.split(":")
        per = b.pop(0) if b[0] in ("day", "month") else "week"
        if b[0] not in ("songs", "artists") or len(b) != 2:
            continue
        kind, g = b[0][0], b[1]
        if kind == "s" and per == hp and not r:
            note(g, rows, 101)
        o = place[per, r].setdefault(g, new()) if r else world[per, g]
        cuts = [(o, rows[:150])]
        if rows[150:]:
            cuts.append((long[f"{per}-r-{slug(r)}--{slug(g)}" if r else f"{per}-w-{slug(g)}"], rows[150:]))
        for o, l in cuts:
            o[kind] = [slim(x, kind == "s") for x in l]
            if kind == "a":
                o["av"] = {x["k"]: AV[x["k"]] for x in l if x["k"] in AV}
    for (per, g), o in world.items():
        wr(f"m1/x/{per}-w-{slug(g)}.json", o)
    for (per, r), o in place.items():
        wr(f"m1/x/{per}-r-{slug(r)}.json", o)
    for n, o in long.items():
        wr(f"m2/x/{n}.json", o)
    return dict(ranks)


def make_birthdays(IDX, reach, asof, cap=5):
    """d/m1/b/MM-DD.json: what came out on that day of the year, from the discography pages (d/b/MM.json: a free taste, one a day). Per year: albums first, then the
    artists with the bigger audience. January 1 is skipped for older years, where it usually means "date unknown"."""
    days, seen = defaultdict(lambda: defaultdict(list)), set()
    for f in sorted((SITE / "disco").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        k = d.get("k")
        if k not in IDX:
            continue
        for r in d.get("al") or []:
            dt = r.get("d") or ""
            if r["id"] in seen or len(dt) != 10 or not "1950" < dt <= asof or (dt[5:] == "01-01" and dt < "2015") or r.get("ty") not in ("album", "ep", "single"):
                continue
            seen.add(r["id"])
            ty = {"album": 2, "ep": 1, "single": 0}[r["ty"]]
            days[dt[5:]][dt[:4]].append([-ty, -reach.get(k, 0), [int(dt[:4]), r["id"], r["ti"][:80], k, IDX[k]["a"], ty, r.get("c") or "", int(math.log2(reach.get(k, 0) + 1))]])
    taste = defaultdict(dict)
    for md, ys in days.items():
        wr(f"m1/b/{md}.json", [x[2] for y in sorted(ys, reverse=True) for x in sorted(ys[y], key=lambda x: x[:2])[:cap]])
        taste[md[:2]][md[3:]] = min((x for l in ys.values() for x in l), key=lambda x: x[:2])[2]
    for m, o in taste.items():
        wr(f"b/{m}.json", o)


def velocity(views, okv, IDX):
    """{artist: {"30": [days, multiple], "90": ...}}: views a day over the last 30 (90) days against the same stretch before it, on
    videos counted at all three points. Readings began Dec 17, 2026, so until there are 60 (180) days it uses half of what exists
    and says how many days that was. The 90-day figure only appears once it covers more than the 30-day one."""
    ds, out = sorted(views), defaultdict(dict)
    if len(ds) < 3:
        return out
    end, span = ds[-1], daydiff(ds[0], ds[-1])
    seen = 0
    for n in (30, 90):
        h = min(n, span // 2)
        back = lambda d: min(ds, key=lambda x: abs((date.fromisoformat(end) - date.fromisoformat(x)).days - d))
        t1, t0 = back(h), back(2 * h)
        if h < 2 or h <= seen or not t0 < t1 < end:
            continue
        seen, a, b, c = h, views[t0], views[t1], views[end]
        d1, d2 = daydiff(t0, t1), daydiff(t1, end)
        for k, l in okv.items():
            ids = [v["id"] for v in l if v["id"] in a and v["id"] in b and v["id"] in c]
            old, new = sum(max(0, b[i] - a[i]) for i in ids) / d1, sum(max(0, c[i] - b[i]) for i in ids) / d2
            if old >= 50:
                out[k][str(n)] = [d2, round(new / old, 2)]
    return out


def make_proof(IDX, adays, S):
    """What the one-sheet adds to an artist file: place inside the genre, churches that sang their songs, Bible books behind them.
    Church ids only let a tour package count each church once. No church is ever ranked."""
    out = defaultdict(dict)
    by = defaultdict(list)
    for k, l in adays.items():
        by[IDX[k]["g"]].append((l[-1], k))
    for g, l in by.items():
        l.sort(reverse=True)
        for n, (v, k) in enumerate(l):
            if v and len(l) >= 10:
                out[k]["gp"] = [max(1, math.ceil(100 * (n + 1) / len(l))), len(l)]
    CS = rd("church_songs.json")
    cid = {c: n for n, c in enumerate(sorted(CS.get("churches", {})))}
    sang = defaultdict(set)
    for c, sets in (CS.get("sets") or {}).items():
        for v in sets:
            for x in v.get("s", []):
                if x.get("k") and c in cid:
                    sang[x["k"]].add(cid[c])
    for k, cs in sang.items():
        out[k]["ch"] = sorted(cs)
    books, n = defaultdict(Counter), Counter()
    for x in S.get("songs", {}).values():
        if isinstance(x, dict) and x.get("v") and x.get("k") in IDX:  # a plain id = another upload of a song already counted
            n[x["k"]] += 1
            books[x["k"]].update({v[0] for v in x["v"]})
    for k, c in books.items():
        if n[k] >= 3:
            out[k]["bk"] = [[S["books"][b][1], m] for b, m in c.most_common(3)]
            out[k]["bn"] = n[k]
    return out


def make_pew(IDX, vid, last, asof):
    """Songs churches sing against how much they are watched. Songs only: no church is ever ranked."""
    CS = rd("church_songs.json")
    pts, seen = [], set()
    rank = {i: n + 1 for n, i in enumerate(sorted((i for i in last if i in vid), key=lambda i: -last[i]))}
    by = {}
    for i, x in CS.get("vid", {}).items():
        if i in rank:
            t = fold(x[2] if len(x) > 2 else i)
            if t not in by or rank[i] < rank[by[t][0]]:
                by[t] = (i, x)
    n = len(rank)
    for t, (i, x) in by.items():
        k, v = vid[i]
        pts.append([i, k, IDX[k]["a"], (x[2] if len(x) > 2 else v["t"])[:70], x[0], x[1] if len(x) > 1 else 0, rank[i], round(100 * (1 - math.log(rank[i]) / math.log(n)), 1), IDX[k]["g"]])
    pts.sort(key=lambda p: -p[4])
    ch = [p[4] for p in pts]
    hi = max(ch, default=1)
    for p in pts:
        p.append(round(100 * math.log(p[4] + 1) / math.log(hi + 1), 1))  # pew index
    (OUT).mkdir(exist_ok=True)
    wr("pew.json", {"asof": asof, "churches": len(CS.get("churches", {})), "services": CS.get("services", 0), "l": pts})


def make_insights(D, IDX, G, vid, last, asof, miles, radar, why, bt, AV):
    gen = lambda i: "Christmas" if XMAS.search(vid[i][1]["t"]) else IDX[vid[i][0]]["g"]
    steady = {i for i in last if i in vid and all(i in g for _, g in G)}
    trend, gd = [], defaultdict(list)
    vg = {i: IDX[vid[i][0]]["g"] for i in steady}
    for day, g in G:
        c = Counter()
        for i in steady:
            c[vg[i]] += g[i]
        t = sum(c.values()) or 1
        trend.append([day, round(t)])
        for x in D["genres"]:
            if x not in ("All", "Christmas"):
                gd[x].append(round(100 * c[x] / t, 2))
    share, country, era, na = Counter(), Counter(), Counter(), Counter()
    art = Counter()
    for i, g in last.items():
        if i not in vid:
            continue
        k, v = vid[i]
        share[IDX[k]["g"]] += g
        country[IDX[k]["c"] or "Not set"] += g
        art[k] += g
        y = int(v["p"][:4]) if v.get("p") else 0
        era["2026" if y >= 2026 else "2024–25" if y >= 2024 else "2020–23" if y >= 2020 else "2015–19" if y >= 2015 else "Before 2015"] += g
    tot = sum(share.values()) or 1
    for k in art:
        na[IDX[k]["g"]] += 1
    pc = lambda c, n=99: [[k, round(100 * x / tot, 1)] for k, x in c.most_common(n) if x / tot >= .001]
    top = [x for _, x in art.most_common(100)]
    xmas = sum(g for i, g in last.items() if i in vid and XMAS.search(vid[i][1]["t"]))
    out = {"asof": asof, "since": G[0][0] if G else None, "day": round(tot), "steady": len(steady), "trend": trend,
           "genre": [[g, s, na[g], gd.get(g)] for g, s in pc(share)], "country": pc(country, 16), "era": [[e, round(100 * era[e] / tot, 1)] for e in ("2026", "2024–25", "2020–23", "2015–19", "Before 2015")],
           "conc": [round(100 * sum(top[:10]) / tot, 1), round(100 * sum(top) / tot, 1)], "xmas": round(100 * xmas / tot, 1),
           "movers": [[r[0], r[1], r[2], r[6], r[8], (why.get(r[0]) or [{}])[0].get("x", ""), r[10]] for r in radar[:12]],
           "miles": [m for m in miles if m["e"] <= 7], "bible": bt, "sung": [[x["t"], x["n"]] for x in (rd("church_songs.json").get("charts") or {}).get("week", [])[:8]]}
    split("insights.json", out, lambda o: {**{k: v for k, v in o.items() if k not in ("country", "era", "conc", "bible", "steady")}, "genre": [g[:3] for g in o["genre"]]})


def make_graph(IDX, AV, reach):
    """Links between artists: songs together, shared producers, bands and labels."""
    E = []
    seen = set()

    def add(a, b, t, x):
        key = (min(a, b), max(a, b), t)
        if a != b and key not in seen and a in IDX and b in IDX:
            seen.add(key)
            E.append((a, b, t, x))

    for k, l in rd("appears.json").items():
        for x in l:
            add(k, x["o"], "c", x.get("t", "")[:60])
    for f in (SITE / "artists").glob("*.json"):
        p = json.loads(f.read_text(encoding="utf-8"))
        for g in p.get("grp", []):
            add(p["k"], g["k"], "b", g["n"])
    prod = {}
    for p in rd("producers.json").get("producers", []):
        ks = Counter(s["k"] for s in p.get("songs", []))
        if p.get("ak") in IDX:
            for k in ks:
                add(p["ak"], k, "p", p["n"])
        if len(ks) > 1:
            prod[p["n"]] = [p["k"], [k for k in ks if k in IDX]]
    lab = {}
    for l in rd("labels.json").get("labels", []):
        ks = [a["k"] for a in l.get("arts", []) if a["k"] in IDX]
        if not l.get("ind") and 2 <= len(ks) <= 400 and l.get("pg") != 0:
            lab[l["n"]] = [l["k"], ks]
    used = sorted({k for a, b, *_ in E for k in (a, b)} | {k for _, l in prod.values() for k in l} | {k for _, l in lab.values() for k in l}, key=lambda k: -reach.get(k, 0))
    pos = {k: n for n, k in enumerate(used)}
    wr("graph.json", {"n": [[k, IDX[k]["a"]] for k in used], "e": [[pos[a], pos[b], t, x] for a, b, t, x in E],
                      "p": [[n, k, [pos[x] for x in l]] for n, (k, l) in prod.items()], "l": [[n, k, [pos[x] for x in l]] for n, (k, l) in lab.items()]})


if __name__ == "__main__":
    main()
