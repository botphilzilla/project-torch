"""Producer profiles from Genius credits.

Looks up each charting song on Genius (only songs not looked up before; cached in
data/credits.json), then writes site/producers.json: every producer with the songs they
worked on and where each song charts this week. Needs the GENIUS_ACCESS_TOKEN secret; without
it, the cache alone is used.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import core, nrm  # noqa: E402

TOKEN = os.environ.get("GENIUS_ACCESS_TOKEN", "").strip()
MAX_NEW = int(os.environ.get("PRODUCERS_MAX_NEW", "400"))
# Stop looking up new songs after this long, so the site deploy is never held up (a run hung here Dec 21)
DEADLINE = time.time() + int(os.environ.get("PRODUCERS_SECONDS", "600"))
# Producers never shown on TORCH (Philip, Dec 18: not Christian). Keys as nrm() makes them.
BLOCK = {"jdilla"}


def api(path):
    req = urllib.request.Request("https://api.genius.com" + path, headers={"Authorization": "Bearer " + TOKEN, "User-Agent": "Torch charts"})
    for a in range(3):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=25).read())["response"]
        except Exception:
            time.sleep(2 + 3 * a)
    return None


def title_ok(st, t):
    """Same song: equal titles, or one starts with the other when both are long enough that
    a short title like "Vai" can't match a different song like "Vai Passar"."""
    if st == t:
        return True
    return min(len(st), len(t)) >= 6 and abs(len(st) - len(t)) <= 8 and (st.startswith(t) or t.startswith(st))


NOISE = re.compile(r"\b(official|music|lyric|lyrics|video|audio|visualizer|clipe|clip|oficial|officiel|ao vivo|en vivo|live|version|performance|session|sesiones|acusticas?)\b", re.I)


def clean_title(e):
    """A readable song title from a YouTube title, for the Genius search box: drops the artist
    part, (brackets), "feat." credits and words like Official Video."""
    t = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", e["t"])
    parts = [p.strip() for p in re.split(r"\s+[-–—|•]+\s+|\s*\|\|?\s*", t) if p.strip()]
    a = nrm(e["a"])
    parts = [p for p in parts if not (a and (nrm(p).startswith(a[:6]) and len(nrm(p)) <= len(a) + 40))] or parts
    t = parts[0] if parts else t
    t = re.split(r"\s+(?:ft\.?|feat\.?|featuring|x)\s+", t, flags=re.I)[0]
    t = re.sub(r"\s+", " ", NOISE.sub(" ", t)).strip(" -,/")
    return t.title() if t.isupper() else t


PROD = re.compile(r"\b(?:prod\.\s*(?:by\s+)?|prod(?:uced)?\s+by\s+|beat\s+by\s+)([^\)\]\|\-–—/#]+)", re.I)


def title_producers(t):
    """Producers named in the YouTube title itself, like "(Prod. by Wit)" or "[prod. Dave & K]"."""
    out = []
    for m in PROD.finditer(t):
        for n in re.split(r"\s*(?:,|&|\+|\band\b|\s[xX]\s)\s*", m.group(1)):
            n = re.sub(r"\s+", " ", n).strip(" .:-@")
            if 2 <= len(n) <= 40 and not re.search(r"official|video|audio|lyric", n, re.I):
                out.append(n)
    return out


def gnorm(t):
    return nrm(re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", t))


def lookup(artist, title):
    """The Genius song whose main artist and title match, with its producers and writers."""
    r = api("/search?q=" + urllib.parse.quote(f"{artist} {title}"))
    if r is None:
        return None
    a, t = nrm(artist), nrm(title)
    for h in r.get("hits", []):
        s = h.get("result") or {}
        names = [s.get("primary_artist_names") or "", (s.get("primary_artist") or {}).get("name", "")] + [x.get("name", "") for x in s.get("featured_artists") or []]
        pas = [nrm(n) for n in names if n]
        st = nrm(s.get("title", ""))
        sg = gnorm(s.get("title", ""))
        if any(pa and (a in pa or pa in a) for pa in pas) and st and (title_ok(st, t) or title_ok(sg, t)):
            song = (api(f"/songs/{s['id']}?text_format=plain") or {}).get("song") or {}
            pick = lambda key: [{"n": p["name"], "u": p.get("url", ""), "id": p.get("id")} for p in song.get(key) or []]
            return {"g": s.get("url", ""), "p": pick("producer_artists"), "w": pick("writer_artists")}
    return {}


def main():
    data = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    cp = ROOT / "data/credits.json"
    cache = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    # Every song on any chart this week, with where it charts.
    songs = {}
    for g, lst in data["songs"].items():
        label = "Torch Hot 100" if g == "All" else f"{g} Hot 50"
        for i, x in enumerate(lst[:100 if g == "All" else 50], 1):
            sk = f"{x['k']}:{core(x) or x['id']}"
            e = songs.setdefault(sk, {"t": x["t"], "a": x["a"], "k": x["k"], "id": x["id"], "v": x["v"], "c": {}})
            e["c"][label] = i
    # Country charts' top 50 too, so more songs get their producer looked up.
    for c, gs in (data.get("rsongs") or {}).items():
        for i, x in enumerate((gs.get("All") or [])[:50], 1):
            sk = f"{x['k']}:{core(x) or x['id']}"
            songs.setdefault(sk, {"t": x["t"], "a": x["a"], "k": x["k"], "id": x["id"], "v": x["v"], "c": {}})
    new = 0
    if TOKEN:
        for sk, e in songs.items():
            c = cache.get(sk)
            if c and c.get("g"):  # re-check older matches made with the looser title rule
                slug = nrm(c["g"].rsplit("/", 1)[-1].replace("-lyrics", ""))
                if not slug.endswith(nrm(core(e) or e["t"])):
                    del cache[sk]
            c = cache.get(sk)
            if c is not None and not c.get("g") and not c.get("v2"):
                del cache[sk]  # a miss from the old search (it searched the squashed title): try again once
            if sk in cache or new >= MAX_NEW or time.time() > DEADLINE:
                continue
            res = lookup(e["a"], clean_title(e))
            if res is None:
                continue
            if not res:
                res = {"v2": 1}
            cache[sk] = res
            new += 1
        cp.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Photo and social links for each producer, from their Genius artist page (cached by Genius id).
    ip = ROOT / "data/producer_info.json"
    info = json.loads(ip.read_text(encoding="utf-8")) if ip.exists() else {}
    if TOKEN:
        want = {str(p["id"]) for sk in songs for p in (cache.get(sk) or {}).get("p", []) if p.get("id")}
        for pid in sorted(want - set(info))[:300]:
            if time.time() > DEADLINE + 180:
                break
            a = (api(f"/artists/{pid}") or {}).get("artist")
            if a is None:
                continue
            img = a.get("image_url") or ""
            info[pid] = {"im": "" if "default_avatar" in img else img, "ig": a.get("instagram_name") or "", "x": a.get("twitter_name") or "", "fb": a.get("facebook_name") or ""}
        ip.write_text(json.dumps(info, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Remember each song's title and views, so a producer's page keeps every song they made, not only this week's chart (Philip, Dec 21).
    for sk, e in songs.items():
        if sk in cache:
            cache[sk]["m"] = {k: e[k] for k in ("t", "a", "k", "id", "v")}
    if TOKEN:
        cp.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    allsongs = dict(songs)
    for sk, c in cache.items():
        if sk not in allsongs and c.get("m") and c.get("p"):
            allsongs[sk] = {**c["m"], "c": {}}
    # Producers credited in the video title count too, when Genius has none for that song.
    for sk, e in songs.items():
        tp = title_producers(e["t"])
        if tp:
            c = cache.setdefault(sk, {"v2": 1})
            have = {nrm(p["n"]) for p in c.get("p", [])}
            c.setdefault("p", [])
            c["p"] += [{"n": n, "u": "", "id": None, "src": "title"} for n in tp if nrm(n) not in have]
    prods = {}
    for sk, e in allsongs.items():
        for p in (cache.get(sk) or {}).get("p", []):
            pk = nrm(p["n"])
            if not pk or pk in BLOCK:
                continue
            d = prods.setdefault(pk, {"k": pk, "n": p["n"], "u": p["u"], **info.get(str(p.get("id")), {}), "songs": []})
            d["songs"].append({**e, "gu": cache[sk].get("g", ""), "wr": [w["n"] for w in cache[sk].get("w", [])]})
    pwd = (json.loads((ROOT / "data/producer_wd.json").read_text(encoding="utf-8")).get("f") or {}) if (ROOT / "data/producer_wd.json").exists() else {}
    akeys = {}
    try:
        for a in data.get("index", []):
            akeys.setdefault(nrm(a["a"]), a["k"])
    except Exception:
        pass
    for d in prods.values():
        d["songs"].sort(key=lambda s: (min(s["c"].values()) if s["c"] else 999, -(s.get("v") or 0)))
        ch = [min(s["c"].values()) for s in d["songs"] if s["c"]]
        d["best"] = min(ch) if ch else None
        d["nch"] = len(ch)
        d["tv"] = sum(s.get("v") or 0 for s in d["songs"])
        d["na"] = len({s["k"] for s in d["songs"]})
        if pwd.get(d["k"]):
            d["f"] = {k: x for k, x in pwd[d["k"]].items() if k in ("b", "x", "bp", "wp", "mb", "dc", "ig", "tw", "tt", "fb")}
        if akeys.get(d["k"]):
            d["ak"] = akeys[d["k"]]  # the producer is also an artist on TORCH
    # Producer credits on Christian award nominations (Dove, GRAMMY gospel, Stellar...; scripts/awards_wiki.py).
    ap = ROOT / "data/award_credits.json"
    award = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}
    for n, es in award.items():
        es = [{k: e[k] for k in ("s", "c", "y", "r", "w", "by", "u") if e.get(k)} for e in es if e.get("ro") == "producer"]
        pk = nrm(n)
        if not es or not pk or pk in BLOCK:
            continue
        d = prods.setdefault(pk, {"k": pk, "n": n, "u": "", "songs": [], "best": None})
        d["aw"] = es
        d["aww"] = sum(1 for e in es if e.get("r") == "win")
    ranked = sorted(prods.values(), key=lambda d: (-d.get("nch", 0), d["best"] or 999, -len(d["songs"]), -d.get("aww", 0), -len(d.get("aw", []))))
    credits = {f"{e['k']}:{e['id']}": [p["n"] for p in (cache.get(sk) or {}).get("p", [])] for sk, e in allsongs.items() if (cache.get(sk) or {}).get("p")}
    out = {"asof": data["asof"], "producers": ranked, "credits": credits}
    (ROOT / "site/producers.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"producers: {new} songs looked up on Genius, {len(cache)} cached, {sum(1 for d in ranked if d['songs'])} producers on this week's charts, {sum(1 for d in ranked if d.get('aw'))} with award credits" + ("" if TOKEN else " (no GENIUS_ACCESS_TOKEN)"))


if __name__ == "__main__":
    main()
