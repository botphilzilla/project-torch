"""Numbers behind the Pro cards and the Team API. scripts/v2_data.py calls make(); everything here lands in site/d/m2/ (Pro
and Team, guarded by functions/_middleware.js). Shapes, ratios and ranks only: no view count is ever written.

  d/m2/a/<xx>.json  per artist: va (velocity), cv (daily shape, songs included), cu (church use), cg (credits), bp (verses)
  d/m2/breakout.json  songs below the Top 100 running ahead of the field
  d/m2/credits.json   producer and writer leaderboard for the quarter
  d/m2/pairs.json     which Bible books each genre draws on, and passages gaining audience

View readings began Dec 17, 2026. Nothing is filled in for days before that: a reading says how many days it covers.
Church numbers are counts and shares of churches, never a list or a ranking of them.
"""
import csv, json, math
from collections import Counter, defaultdict
from datetime import date, timedelta

from church_songs import nt

NOBODY = {"traditional", "public domain", "unknown", "anonymous", "unknown writer", "unknown author", "genius romanizations"}
D_ = date.fromisoformat


def window(ds, n):
    """The last n days against the n before them, or half of what exists: (start, middle, end, days in the newer half)."""
    if len(ds) < 3:
        return None
    end = ds[-1]
    h = min(n, (D_(end) - D_(ds[0])).days // 2)
    back = lambda d: min(ds, key=lambda x: abs((D_(end) - D_(x)).days - d))
    t1, t0 = back(h), back(2 * h)
    return (t0, t1, end, (D_(end) - D_(t1)).days) if h >= 2 and t0 < t1 < end else None


def speed(views, w, ids, floor):
    """Velocity as a multiple: 1.0 = holding steady. Only videos counted at all three points."""
    t0, t1, end, _ = w
    a, b, c = views[t0], views[t1], views[end]
    ids = [i for i in ids if i in a and i in b and i in c]
    old = sum(max(0, b[i] - a[i]) for i in ids) / max(1, (D_(t1) - D_(t0)).days)
    new = sum(max(0, c[i] - b[i]) for i in ids) / max(1, (D_(end) - D_(t1)).days)
    return round(new / old, 2) if old >= floor else None


def turns(l, floor):
    """Days where the line bends: up 30% or down 25% on the day before. The three sharpest."""
    out = []
    for n in range(1, len(l)):
        if l[n - 1] >= floor and l[n] >= 1:
            r = l[n] / l[n - 1]
            if r >= 1.3 or r <= .75:
                out.append((abs(math.log(r)), n))
    return sorted(n for _, n in sorted(out, reverse=True)[:3])


def shape(l):
    hi = max(l, default=0)
    return [round(100 * x / hi) for x in l] if hi else None


def church(root, CS, vid, asof):
    """Church use of a song title, from the service setlists TORCH reads. Weeks where few services were read say so."""
    p = root / "data/church_songs.json"
    if not p.exists():
        return None
    fix = {}
    f = root / "data/church_songs_fix.csv"
    if f.exists():
        fix = {nt(r["from"]): (r.get("to") or "").strip() for r in csv.DictReader(f.open(encoding="utf-8"))}
    t0 = D_(asof)
    sang, read = defaultdict(set), defaultdict(set)  # title -> {(church, days ago)}, church -> {days ago}
    for e in json.loads(p.read_text(encoding="utf-8")).values():
        try:
            ago = (t0 - D_(e["p"])).days
        except (KeyError, ValueError):
            continue
        if ago < 0:
            continue
        read[e["k"]].add(ago)
        for x in e["s"]:
            k = nt(x[0])
            if k in fix:
                k = nt(fix[k])
            if k:
                sang[k].add((e["k"], ago))
    title = {i: nt(x[2]) for i, x in CS.get("vid", {}).items() if len(x) > 2 and i in vid}
    within = lambda s, a, b: {c for c, d in s if a <= d < b}
    open_ = lambda a, b: {c for c, ds in read.items() if any(a <= d < b for d in ds)}
    R = {k: open_(*k) for k in ((0, 14), (14, 60), *((7 * w, 7 * w + 7) for w in range(5)))}

    def use(titles):
        s = set().union(*(sang.get(t, set()) for t in titles)) if titles else set()
        n = len(within(s, 0, 30))
        if not s:
            return None
        # new = churches heard singing it for the first time this week, among churches TORCH had already been reading
        first = {}
        for c, d in s:
            first[c] = max(first.get(c, -1), d)
        new = sum(1 for c, d in first.items() if d < 7 and any(x > d for x in read[c]))
        now, was = within(s, 0, 14), within(s, 14, 60)
        st = None
        if len(R[0, 14]) >= 15 and len(R[14, 60]) >= 15 and len(now | was) >= 3:
            a, b = len(now) / len(R[0, 14]), len(was) / len(R[14, 60])
            st = "rising" if a >= 1.25 * b else "cooling" if a <= .8 * b else "steady"
        weeks = [[(t0 - timedelta(days=7 * w)).isoformat(), len(within(s, 7 * w, 7 * w + 7)), len(R[7 * w, 7 * w + 7])] for w in range(4, -1, -1)]
        return {"n": n, "new": new, "st": st, "w": weeks}

    return {"title": title, "use": use, "read": len(open_(0, 30)), "rw": [[(t0 - timedelta(days=7 * w)).isoformat(), len(R[7 * w, 7 * w + 7])] for w in range(4, -1, -1)]}


def card(root, D, H, hp, IDX, AV, asof):
    """The short record the live one-sheets, the embeds and the Team API read, so each artist costs one small file:
    sm = [name, photo, genre, country, rank, rank last time, peak, weeks, rank in genre, rank in country]."""
    f = root / "data/deep.json"
    deep = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    pre = "day:" if hp == "day" else ""
    rank, lw = {}, {}
    for n, x in enumerate(H["artists"].get("All", []) + deep.get(pre + "artists:All", []), 1):
        rank[x["k"]], lw[x["k"]] = n, x.get("lw")
    seat = lambda l: {x["k"]: n for n, x in enumerate(l, 1)}
    gr = {g: seat(l + deep.get(f"{pre}artists:{g}", [])) for g, l in H["artists"].items() if g != "All"}
    cr = {r: seat(gs.get("All", []) + deep.get(f"{pre}artists:All@{r}", [])) for r, gs in H["rartists"].items() if not r.startswith("lang:")}
    ev = defaultdict(list)
    e = root / "site/events.json"
    if e.exists():
        for v in sorted(json.loads(e.read_text(encoding="utf-8")).get("events", []), key=lambda v: v["d"]):
            if v["d"] >= asof:
                for k in {v.get("k"), *(v.get("ks") or [])} - {None, ""}:
                    ev[k].append([v["d"], ", ".join(t for t in (v.get("v"), v.get("c")) if t)])

    def one(p, info, day_rank):
        k = p["k"]
        c = (p.get("charts") or {}).get("Top Artists, all genres") or {}
        o = {"sm": [p["a"], AV.get(k, "") or p.get("im") or "", p.get("g") or "", p.get("c") or "", rank.get(k, 0), lw.get(k) or 0, min((x for x in (c.get("pk"), rank.get(k)) if x), default=0), c.get("wk") or 0, gr.get(p.get("g"), {}).get(k, 0), cr.get(p.get("c"), {}).get(k, 0)],
             "si": [info.get("sc"), info.get("m"), info.get("st")]}
        top = sorted(((day_rank[s["id"]], s["id"], s["t"][:90]) for s in p["songs"] if s["id"] in day_rank))
        seen, ts = set(), []
        for r, i, t in top:
            if r not in seen:
                seen.add(r)
                ts.append([i, t, r])
        if ts:
            o["ts"] = ts[:5]
        now = sorted((x["now"], n) for n, x in (p.get("charts") or {}).items() if x.get("now") and n != "Top Artists, all genres")[:4]
        if now:
            o["cn"] = [[n, r] for r, n in now]
        if ev.get(k):
            o["ev"] = ev[k][:4]
        # albums with tracks on TORCH: {release id: [video ids]}, for alert rules on an album
        f = root / f"site/disco/{k}.json"
        if ts and f.exists():
            mine = {}
            for s in p["songs"]:
                t = s["t"].split(" - ", 1)[-1] if s["t"].lower().startswith(p["a"].lower()[:6]) else s["t"]
                mine.setdefault(nt(t), s["id"])
            al = {}
            for r in json.loads(f.read_text(encoding="utf-8")).get("al", []):
                ids = [mine[n] for n in {nt(t[0]) for t in r.get("tr", [])} if len(n) > 2 and n in mine]
                if ids and r.get("ty") in ("album", "ep"):
                    al[str(r["id"])] = ids[:25]
            if al:
                o["al"] = dict(list(al.items())[:15])
        return o

    return one


def make(root, wr, rd, IDX, views, G, last, okv, vid, adays, cred, S, ranks, info, XMAS, asof, spark):
    ds = sorted(views)
    w7, w30 = window(ds, 7), window(ds, 30)
    if w30 and w7 and w30[3] <= w7[3]:
        w30 = None  # not yet a longer look than the 7-day one
    days = [d for d, _ in G]
    out = defaultdict(dict)
    CS = rd("church_songs.json")
    CH = church(root, CS, vid, asof)

    # ---- velocity and retention ---------------------------------------------------------------------------------
    for k, l in okv.items():
        a = adays.get(k)
        if not a or len(a) < 2 or k not in info:
            continue
        ids = [v["id"] for v in l]
        tot = sum(last.get(i, 0) for i in ids)
        va = {}
        for n, w in (("7", w7), ("30", w30)):
            x = speed(views, w, ids, 50) if w else None
            if x is not None:
                va[n] = [w[3], x]
        songs = {}
        for i in sorted((i for i in ids if last.get(i, 0) >= 25), key=lambda i: -last[i])[:40]:
            g = [d[i] for _, d in G if i in d]
            if len(g) < 2:
                continue
            songs[i] = [round(100 * last[i] / tot, 1) if tot else 0, *((speed(views, w, [i], 10) if w else None) for w in (w7, w30)), shape(g), turns(g, 50)]
        if va or songs:
            out[k]["va"] = va
            out[k]["cv"] = {"d": days[-len(a):], "a": shape(a), "t": turns(a, 200), "s": songs, "h": [w7[3] if w7 else 0, w30[3] if w30 else 0], "d0": ds[0]}

    # the middle artist's multiple: a week when all of YouTube is busier lifts everyone, so 100 on the index = moving with the field
    for n, j in (("7", 0), ("30", 1)):
        l = sorted(o["va"][n][1] for o in out.values() if n in o.get("va", {}))
        for o in out.values():
            if "cv" in o:
                o["cv"].setdefault("f", [None, None])[j] = l[len(l) // 2] if len(l) >= 50 else None

    # ---- church use ---------------------------------------------------------------------------------------------
    if CH:
        by = defaultdict(set)
        # The song pages' own matching decides which upload is the song churches sang (scripts/church_songs.py), but a carol
        # belongs to nobody: an artist is credited only where the setlist link names them.
        own = defaultdict(set)
        for sets in (CS.get("sets") or {}).values():
            for v in sets:
                for x in v.get("s", []):
                    if x.get("k") in IDX and x.get("v"):
                        own[x["k"]].add(nt(x["t"]))
        for k, ts in own.items():
            u = CH["use"](ts)
            if u:
                out[k]["cu"] = {**u, "of": CH["read"]}
        for i, t in CH["title"].items():
            by[vid[i][0]].add((i, t))
        for k, l in by.items():
            r = {}
            for i, t in l:
                u = CH["use"]([t])
                if u and u["n"]:
                    r[i] = [u["n"], u["new"], u["st"], [x[1] for x in u["w"]]]
            if r:
                o = out[k].setdefault("cu", {"n": 0, "new": 0, "st": None, "w": [], "of": CH["read"]})
                o["s"], o["rw"] = r, CH["rw"]

    # ---- who made it: people an artist works with, and who else they work with ------------------------------------
    pn = {}  # person -> [display name, producer key]
    works = defaultdict(lambda: defaultdict(lambda: [set(), set()]))  # person -> artist -> [songs produced, songs written]
    akey = {"".join(ch for ch in x["a"].lower() if ch.isalnum()): k for k, x in IDX.items()}
    norm = lambda n: "".join(ch for ch in n.lower() if ch.isalnum())
    for i, c in cred.items():
        if i not in vid:
            continue
        k = vid[i][0]
        for role, ns in ((0, [(n, pk) for pk, n in c["p"]] + [(n, "") for n in c.get("x", [])]), (1, [(n, "") for n in c["w"]])):
            for n, pk in ns:
                q = norm(n)
                if len(q) < 3 or n.lower().strip() in NOBODY:
                    continue
                z = pn.setdefault(q, [n, ""])
                z[1] = z[1] or pk
                works[q][k][role].add(i)
    of = defaultdict(list)
    for q, arts in works.items():
        for k, (p, w) in arts.items():
            of[k].append((len(p | w), q, len(p), len(w)))
    for k, l in of.items():
        self_ = norm(IDX[k]["a"])
        l = sorted((x for x in l if x[1] != self_), key=lambda x: (-x[0], x[1]))[:12]
        if not l:
            continue
        rows = []
        for n, q, p, w in l:
            top = sorted(((len(a | b), k2) for k2, (a, b) in works[q].items() if k2 != k), key=lambda x: (-x[0], x[1]))
            rows.append([pn[q][0], pn[q][1], akey.get(q, ""), p, w, [[k2, IDX[k2]["a"], m] for m, k2 in top[:5]], len(top)])
        out[k]["cg"] = rows

    # ---- leaderboard for the quarter: Hot 100 days, 100 points for a day at No. 1 down to 1 at No. 100 -----------------
    y, q = D_(asof).year, (D_(asof).month - 1) // 3
    start = date(y, 3 * q + 1, 1).isoformat()
    hist = {}
    for k in {vid[i][0] for i in cred if i in vid}:
        f = root / f"site/artists/{k}.json"
        if f.exists():
            for s in json.loads(f.read_text(encoding="utf-8"))["songs"]:
                h = [(d, r) for d, r in ((s.get("c") or {}).get("Torch Hot 100") or {}).get("h", []) if r and d >= start]
                if h:
                    hist[s["id"]] = h
    board, first_day = {}, min((d for h in hist.values() for d, _ in h), default=asof)
    for role, name in ((0, "p"), (1, "w")):
        rows = []
        for p, arts in works.items():
            ids = {i for a in arts.values() for i in a[role]}
            pts = {(d, r) for i in ids for d, r in hist.get(i, [])}  # two uploads of one song share a rank: counted once
            if not pts:
                continue
            best = {}
            for i in ids:
                if i in hist:
                    r = min(r for _, r in hist[i])
                    if r not in best:
                        best[r] = i
            deep = len({ranks[i][0] for i in ids if i in ranks and ranks[i][0]})
            rows.append([pn[p][0], pn[p][1], akey.get(p, ""), sum(101 - r for _, r in pts), min(r for _, r in pts), deep, [[i, vid[i][0], vid[i][1]["t"][:90], IDX[vid[i][0]]["a"], r] for r, i in sorted(best.items())[:3]]])
        rows.sort(key=lambda r: (-r[3], r[4], r[0]))
        board[name] = rows[:100]
    wr("m2/credits.json", {"asof": asof, "q": f"Q{q + 1} {y}", "since": first_day, **board})

    # ---- early warning: below the Top 100, running ahead of the whole field ------------------------------------------
    field = []
    if len(G) > 2:
        steady = [i for i in last if i in vid and all(i in g for _, g in G)]
        prev = lambda i: sum(g[i] for _, g in G[:-1]) / (len(G) - 1)
        base = {i: prev(i) for i in steady}
        ms = sorted(last[i] / base[i] for i in steady if base[i] >= 100)
        mid = max(1, ms[len(ms) // 2]) if ms else 1
        seen = set()
        for i in steady:
            r = ranks.get(i, [0, 0, ""])
            if base[i] < 50 or last[i] < 300 or 0 < r[0] <= 100:
                continue
            m, (k, v) = last[i] / base[i], vid[i]
            if m / mid < 1.5 or i in hist or k not in IDX:
                continue
            key = (k, nt(v["t"]))
            if key in seen:
                continue
            seen.add(key)
            field.append([i, k, v["t"][:100], IDX[k]["a"], "Christmas" if XMAS.search(v["t"]) else IDX[k]["g"], IDX[k]["c"], round(m, 2), r[0], spark([g[i] for _, g in G]), v.get("p") or "", round((m / mid - 1) * math.log10(last[i]), 2)])
        field.sort(key=lambda r: -r[10])
    keep, xm = [r for r in field if r[4] != "Christmas"][:200], [r for r in field if r[4] == "Christmas"][:40]
    wr("m2/breakout.json", {"asof": asof, "days": len(G), "l": keep + xm})

    # ---- Scripture: what each genre draws on, passages gaining audience, and songs per artist ---------------------------
    songs, B = S.get("songs", {}), S.get("books") or []
    heat, gt, ch_now, ch_old, ch_s = defaultdict(Counter), Counter(), Counter(), Counter(), defaultdict(list)
    per = defaultdict(list)
    for i, g in last.items():
        r = songs.get(i)
        if i not in vid or not isinstance(r, dict) or not r.get("v"):
            continue
        k, v = vid[i]
        b, c, a, z = r["v"][0][:4]
        gn = "Christmas" if XMAS.search(v["t"]) else IDX[k]["g"]
        heat[b][gn] += g
        gt[gn] += g
        if all(i in d for _, d in G):
            ch_now[b, c] += g
            ch_old[b, c] += sum(d[i] for _, d in G[:-1]) / max(1, len(G) - 1)
        ch_s[b, c].append((g, i))
        per[k].append((g, i, b, c, a, z))
    if B:
        gens = [g for g, _ in gt.most_common(9)]
        top = sorted(heat, key=lambda b: -sum(heat[b].values()))[:12]
        fld = sum(ch_now.values()) / (sum(ch_old.values()) or 1)
        l = []
        for (b, c), n in ch_now.items():
            if ch_old[b, c] >= 1000 and len(ch_s[b, c]) >= 3:
                m = n / ch_old[b, c]
                l.append([f"{B[b][1]} {c}", B[b][0], c, round(m, 2), round(m / fld, 2), len(ch_s[b, c]), [[i, vid[i][0], vid[i][1]["t"][:90], IDX[vid[i][0]]["a"]] for _, i in sorted(ch_s[b, c], reverse=True)[:3]]])
        l.sort(key=lambda r: -(r[4] - 1) * math.log10(r[5] + 1))
        wr("m2/pairs.json", {"asof": asof, "g": gens, "b": [B[b][1] for b in top], "m": [[round(100 * heat[b][g] / gt[g], 1) for g in gens] for b in top], "l": l[:24]})
        for k, x in per.items():
            out[k]["bp"] = [[i, f"{B[b][1]} {c}:{a}" + (f"–{z}" if z > a else "")] for _, i, b, c, a, z in sorted(x, reverse=True)[:30]]
    print(f"members: velocity for {sum('va' in x for x in out.values())} artists, church use for {sum('cu' in x for x in out.values())}, credits for {sum('cg' in x for x in out.values())}, {len(keep)} breakout songs, {len(board['p'])} producers and {len(board['w'])} writers this quarter")
    return out
