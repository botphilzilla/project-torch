"""Sung in Church: the worship songs churches sing, read from TORCH's church livestreams and service videos.

Churches that stream songs must list them for their CCLI streaming license, so many service videos carry the
setlist in the description, in lines like:
    "Build My Life. Written by Brett Younker, Karl Martin ... CCLI 7031391"     (North Point style)
    "Give Thanks | Henry Smith. (c) 1978 Integrity's Hosanna! Music"           (Saddleback style)
    "WASHED" + next line "Song Leader: Amos Ang"                                (City Harvest style)
    "12:30 Way Maker"  (a chapter mark, kept only when it names a song TORCH or the hymnal knows)
Each song is counted once per church per day, and the chart ranks songs by how many different churches sang them.

Reads data/sermons.json (church videos + descriptions, kept by scripture.py), site/search.json (TORCH songs),
site/hymns.json. Writes data/church_songs.json (every sighting, kept forever) and site/church_songs.json
(the charts + "sung in N churches" per TORCH video id). No lyrics or captions are read or stored.
Fix by hand: data/church_songs_fix.csv  (from,to)  renames a song title (to empty = drop it).
"""
import csv, json, re, sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import nrm  # noqa: E402

SERMONS = ROOT / "data/sermons.json"
LOG = ROOT / "data/church_songs.json"
FIX = ROOT / "data/church_songs_fix.csv"
OUT = ROOT / "site/church_songs.json"

CREDIT = re.compile(r"^\s*[\"“]?(?P<t>[^\n|]{2,70}?)[\"”]?\s*(?:\.|,|-|–|—|\|)?\s+(?:written by|words and music by|words & music by|music and lyrics by|by)\s+(?P<w>[^\n©]{3,200})", re.I)
PIPE = re.compile(r"^\s*(?P<t>[^\n|]{2,70}?)\s*\|\s*(?P<w>[^\n|]{3,200}?)\s*(?:[.,]\s*)?(?:©|\(c\)|public domain|ccli)", re.I)
LEADER = re.compile(r"^\s*(?:song|worship) leaders?\s*:", re.I)
CHAPTER = re.compile(r"^\s*(?:\d{1,2}:)?\d{1,2}:\d\d\s*[-–—:)]?\s*(?P<t>.{2,70}?)\s*$")
CCLI = re.compile(r"ccli\s*(?:song\s*)?(?:#|no\.?|number)?\s*(\d{4,8})", re.I)
# Words that are a part of a service, not a song title
NOT_SONG = re.compile(r"(?i)^(welcome|intro|introduction|announcements?|worship|praise|prayer|offering|giving|tithes?|message|sermon|"
                      r"teaching|word|scripture|reading|communion|baptisms?|benediction|closing|outro|response|altar call|"
                      r"pre ?service|countdown|start|begin|end|kids|news|connect|next steps|salvation|ministry time|"
                      r"song leader|vocals?|band|keys|drums|guitar|bass|band members|worship team|credits?|instrumental|medley|"
                      r"public domain|arrangement|copyright|all rights|used by permission|admin)\b|^[©(]|publishing|ccli")


def nt(t):
    """The song title as a key: no "(feat. X)", "(Live)", brackets or punctuation."""
    t = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", t or "")
    t = re.split(r"\s+(?:ft\.?|feat\.?|featuring)\s+", t, flags=re.I)[0]
    return nrm(t)


def pick(vs, writers, title):
    """The TORCH version to link: one by an artist who wrote it, else the most watched when the title is long
    enough to be one song (a short title like "Washed" or "Reasons" is shared by many different songs)."""
    w = nrm(writers)
    by = [x for x in vs if len(nrm(x[4])) >= 4 and nrm(x[4]) in w]
    if by:
        return max(by, key=lambda x: x[3])
    if len(nt(title)) >= 14 and len(title.split()) >= 3:
        return max(vs, key=lambda x: x[3])
    return None


def tidy(t):
    t = re.sub(r"\s+", " ", t.replace("&amp;", "&")).strip(" .,-–—:\"“”'*•")
    return t.title() if t.isupper() and len(t) > 3 else t


def catalog():
    """Known songs: normalized title -> every TORCH video of it [id, title, artist key, views, artist], and hymn titles."""
    best = {}
    names = {}
    try:
        for x in json.loads((ROOT / "site/data.json").read_text(encoding="utf-8")).get("index", []):
            names[x["k"]] = x["a"]
    except Exception:  # noqa: BLE001
        pass
    from producers import clean_title  # noqa: E402
    for v, t, k, views, *_ in json.loads((ROOT / "site/search.json").read_text(encoding="utf-8")):
        key = nt(clean_title({"t": t, "a": names.get(k, k)}))
        if len(key) < 4:
            continue
        best.setdefault(key, []).append([v, t, k, views or 0, names.get(k, k)])
    hy = {}
    try:
        for h in json.loads((ROOT / "site/hymns.json").read_text(encoding="utf-8")):
            hy[nt(h["t"])] = h["t"]
    except Exception:  # noqa: BLE001
        pass
    return best, hy


TS = re.compile(r"(?:(\d{1,2}):)?(\d{1,2}):(\d\d)")


def song_times(desc):
    """normalized title -> start second, from chapter lines like "12:30 Build My Life" or "Way Maker - 1:02:10"."""
    out = {}
    for ln in (desc or "").split("\n"):
        m = TS.search(ln)
        if not m:
            continue
        sec = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        rest = nt(TS.sub(" ", ln))
        if len(rest) >= 3:
            out.setdefault(rest, sec)
    return out


def find_time(times, title):
    k = nt(title)
    if k in times:
        return times[k]
    for r, sec in times.items():  # "12:30 Worship: Build My Life (Elevation)" still names the song
        if len(k) >= 5 and k in r and len(r) <= len(k) + 30:
            return sec
    return None


def setlist(desc, known, hymns=()):
    """[(title, writers, ccli)] read from one video description."""
    out, lines = [], (desc or "").replace("\r", "").split("\n")
    for i, ln in enumerate(lines):
        t = w = None
        m = CREDIT.match(ln) or PIPE.match(ln)
        if m and not re.search(r"(?i)https?:|www\.|pastor|preach|speaker|sermon|message", m.group("t")):
            t, w = m.group("t"), m.group("w")
            if CREDIT.match(ln) and not re.search(r"©|\(c\)|ccli|public domain|publishing|music|songs", ln + " " + " ".join(lines[i + 1:i + 2]), re.I):
                t = None  # "by" alone is too loose without a copyright line
        elif i + 1 < len(lines) and LEADER.match(lines[i + 1]) and ln.strip() and not LEADER.match(ln):
            t = ln
            w = lines[i + 2] if i + 2 < len(lines) and not re.search(r"©|http", lines[i + 2]) else ""
        else:
            c = CHAPTER.match(ln)
            if c and not NOT_SONG.match(c.group("t")) and nt(c.group("t")) in known:
                t, w = c.group("t"), "\x00"  # a chapter mark: kept below only if it looks like a song

        if not t:
            continue
        t = tidy(t)
        if not t or NOT_SONG.match(t) or len(nt(t)) < 3 or len(t.split()) > 8:
            continue
        cc = CCLI.search(ln + " " + " ".join(lines[i + 1:i + 3]))
        out.append((t, tidy(re.split(r"\s*©|\.\s*$", w or "")[0])[:160], cc.group(1) if cc and "license" not in (ln + lines[min(i + 1, len(lines) - 1)]).lower() else ""))
    # Chapter marks are often sermon points ("Press On", "Don't Quit"): keep them only for a hymn, or a long song
    # title when the same video's chapters name at least two songs.
    chap = [x for x in out if x[1] == "\x00"]
    strong = [x for x in chap if nt(x[0]) in hymns or (len(x[0].split()) >= 3 and len(nt(x[0])) >= 12)]
    out = [x for x in out if x[1] != "\x00"] + ([(t, "", c) for t, _, c in strong] if len(strong) >= 2 else [])
    seen, res = set(), []
    for t, w, c in out:
        if nt(t) not in seen:
            seen.add(nt(t))
            res.append((t, w, c))
    return res


def main():
    sermons = json.loads(SERMONS.read_text(encoding="utf-8")) if SERMONS.exists() else {}
    rows = list(csv.DictReader((ROOT / "data/outlets.csv").open(encoding="utf-8")))
    ch = {r["key"]: r for r in rows if r.get("section") == "churches"}
    fix = {}
    if FIX.exists():
        for r in csv.DictReader(FIX.open(encoding="utf-8")):
            fix[nt(r["from"])] = (r.get("to") or "").strip()
    best, hy = catalog()
    known = set(best) | set(hy)
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    for vid, c in sermons.items():
        if c.get("k") not in ch or not c.get("d"):
            continue
        songs = setlist(c["d"], known, hy)
        times = song_times(c["d"])
        songs = [list(x) + [find_time(times, x[0])] for x in songs]
        if songs:
            log[vid] = {"k": c["k"], "p": c.get("p", ""), "t": c.get("t", ""), "s": songs}
        else:
            log.pop(vid, None)
    # Setlists from reports Philip shares (scripts/church_report.py checks every video first)
    # ... and songs Gemini heard in livestreams (scripts/gemini_setlists.py)
    for rep in (ROOT / "data/church_report_setlists.json", ROOT / "data/church_gemini_setlists.json"):
        if not rep.exists():
            continue
        for vid, e in json.loads(rep.read_text(encoding="utf-8")).items():
            if e["k"] not in ch:
                continue
            cur = log.get(vid)
            if cur:
                names = {nt(x[0]) for x in cur["s"]}
                cur["s"] += [x for x in e["s"] if nt(x[0]) not in names]
            else:
                log[vid] = e
    LOG.write_text(json.dumps(log, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")

    # One sighting per song per church per day
    seen = defaultdict(dict)  # song key -> {(church, day): video id}
    info = {}
    for vid, e in log.items():
        for t, w, cc, *ts in e["s"]:
            k = nt(t)
            if k in fix:
                if not fix[k]:
                    continue
                t, k = fix[k], nt(fix[k])
            seen[k].setdefault((e["k"], e["p"]), [vid, ts[0] if ts else None])
            i = info.setdefault(k, {"t": t, "w": w, "c": cc})
            i["w"] = i["w"] or w
            i["c"] = i["c"] or cc
    today = date.today()

    # Each church's latest services with their songs and start times (church profile pages)
    def link(t, w):
        k = nt(t)
        if k in hy:
            return {"hy": hy[k]}
        b = pick(best[k], w, t) if k in best else None
        # Link a TORCH upload only when that artist wrote it, or the title is long enough to be one song
        # (so a carol is never credited to whoever happened to upload a cover)
        if b and ((w and len(nrm(b[4])) >= 4 and nrm(b[4]) in nrm(w)) or (len(k) >= 14 and len(t.split()) >= 3 and "public domain" not in (w or "").lower())):
            return {"v": b[0], "k": b[2], "a": b[4]}
        return {}
    def chart(days):
        since = (today - timedelta(days=days)).isoformat() if days else ""
        out = []
        for k, s in seen.items():
            hits = [(c, p, v) for (c, p), v in s.items() if p >= since]
            if not hits:
                continue
            churches = sorted({c for c, _, _ in hits})
            i = info[k]
            x = {"t": i["t"], "w": i["w"], "n": len(churches), "x": len(hits), "ch": churches,
                 "last": max(p for _, p, _ in hits)}
            top = sorted(hits, key=lambda h: h[1], reverse=True)[0][2]
            x["sv"] = top[0]
            if top[1]:
                x["st"] = top[1]
            elif k and k in nt(log[top[0]]["t"]):  # the video is that one song (City Harvest style)
                x["st"] = 0
            if i["c"]:
                x["cc"] = i["c"]
            x.update(link(i["t"], i["w"]))
            out.append(x)
        out.sort(key=lambda x: (x["n"], x["x"], x["last"]), reverse=True)
        return out[:100]

    charts = {"week": chart(7), "month": chart(30), "year": chart(365), "all": chart(0)}
    # "Sung in N churches" on song pages: every TORCH upload of the song by an artist who wrote it, or every
    # upload when the title is long enough to be one song.
    month = {x["t"]: x["n"] for x in charts["month"]}
    by_vid = {}
    for x in charts["all"]:
        k = nt(x["t"])
        w = nrm(x["w"])
        long = len(k) >= 14 and len(x["t"].split()) >= 3
        for v in best.get(k, []):
            if long or (len(nrm(v[4])) >= 4 and nrm(v[4]) in w) or v[0] == x.get("v"):
                by_vid[v[0]] = [x["n"], month.get(x["t"], 0), x["t"]]
    readers = sorted({e["k"] for e in log.values()})

    sets = defaultdict(list)
    for vid, e in sorted(log.items(), key=lambda kv: kv[1].get("p", ""), reverse=True):
        if len(sets[e["k"]]) >= 12:
            continue
        songs = []
        for t, w, cc, *ts in e["s"]:
            k = nt(t)
            if k in fix:
                if not fix[k]:
                    continue
                t = fix[k]
            x = {"t": t, **link(t, w)}
            if ts and ts[0] is not None:
                x["st"] = ts[0]
            songs.append(x)
        if songs:
            sets[e["k"]].append({"v": vid, "p": e.get("p", ""), "t": e.get("t", ""), "s": songs})

    # Insights for the Sung in Church page (Philip, Dec 20)
    info_rows = {}
    ip = ROOT / "data/church_info.csv"
    if ip.exists():
        info_rows = {r["key"]: r for r in csv.DictReader(ip.open(encoding="utf-8"))}
    art = Counter()
    hymn_n = modern_n = 0
    per_service = []
    den = defaultdict(Counter)
    first = {}
    for vid, e in log.items():
        per_service.append(len(e["s"]))
        d = (info_rows.get(e["k"], {}).get("denomination") or "Other").strip() or "Other"
        d = {"non-denominational": "Non-denominational", "nondenominational": "Non-denominational"}.get(d.lower(), d)
        for t, w, cc, *ts in e["s"]:
            k = nt(t)
            if k in fix and not fix[k]:
                continue
            l = link(t, w)
            if l.get("hy"):
                hymn_n += 1
            else:
                modern_n += 1
            if l.get("a"):
                art[(l["k"], l["a"])] += 1
            den[d][info.get(k, {}).get("t", t)] += 1
            p = e.get("p", "")
            if p and (k not in first or p < first[k][0]):
                first[k] = (p, info.get(k, {}).get("t", t))
    week_ago = (today - timedelta(days=30)).isoformat()  # last 30 days (Philip, Dec 21)
    ins = {
        "songs": len(seen),
        "avg": round(sum(per_service) / len(per_service), 1) if per_service else 0,
        "hymn_share": round(100 * hymn_n / (hymn_n + modern_n)) if hymn_n + modern_n else 0,
        "artists": [{"k": k, "a": a, "n": n} for (k, a), n in art.most_common(10)],
        "denoms": [{"d": d, "n": sum(c.values()), "top": [t for t, _ in c.most_common(3)]}
                   for d, c in sorted(den.items(), key=lambda kv: -sum(kv[1].values()))[:8]],
        "new": [t for p, t in sorted({(p, t) for p, t in first.values() if p >= week_ago}, reverse=True)][:40],
    }
    res = {"asof": today.isoformat(), "charts": charts, "vid": by_vid,
           "churches": {k: ch[k]["name"] for k in readers}, "tracked": len(ch),
           "services": len(log), "sets": sets, "ins": ins}
    OUT.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"church songs: {len(log)} videos with setlists from {len(readers)} of {len(ch)} churches, "
          f"{len(seen)} songs; week {len(charts['week'])}, month {len(charts['month'])}")


if __name__ == "__main__":
    main()
