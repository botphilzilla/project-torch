"""Breaking news and "most shared" signals for the News page (Philip, Dec 18).

Runs after scripts/news.py and adds to site/news.json:
- c: how many different outlets ran the same story in the last 72 hours (titles grouped by shared key words),
- bs / bl: Bluesky posts sharing the link, and their total likes + reposts (free public API),
- rd: Reddit upvotes + comments on posts sharing the link (free public JSON),
- z: a buzz score from the signals above,
and lists `breaking` (big stories from the last 24 hours) and `shared` (most shared this week).
X, Instagram, TikTok and Facebook share counts are not free to read, so they are not counted.
Philip can pin a story to Breaking by adding its link to data/news_breaking.txt (one per line).
Every lookup fails quietly: a blocked site just means that signal is 0.
"""
import json, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS = ROOT / "site/news.json"
PIN = ROOT / "data/news_breaking.txt"
UA = {"User-Agent": "TorchNews/1.0 (Christian music charts; news buzz counter)"}
CHECK = 80  # newest stories to look up on Bluesky and Reddit each run
STOP = set("the a an and or of to in on for with at by from is are was be new his her their its this that it as into after about out up over first official video song album single ep tour live feat ft music christian gospel worship releases release announces announced shares share debuts debut drops premieres year 2025 2026 2027".split())


def getj(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=12) as r:
            return json.loads(r.read(2_000_000))
    except Exception:
        return None


def words(t):
    return {w for w in re.findall(r"[a-z0-9']+", t.lower().replace("’", "'")) if len(w) > 2 and w not in STOP}


def bluesky(u):
    j = getj("https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?" + urllib.parse.urlencode({"q": u, "limit": 100}))
    if not j:
        return 0, 0
    ps = j.get("posts") or []
    return len(ps), sum((p.get("likeCount") or 0) + (p.get("repostCount") or 0) for p in ps)


def reddit(u):
    j = getj("https://www.reddit.com/api/info.json?" + urllib.parse.urlencode({"url": u, "limit": 50}))
    if not j:
        return 0
    return sum((c["data"].get("score") or 0) + (c["data"].get("num_comments") or 0) for c in (j.get("data") or {}).get("children", []))


def main():
    d = json.loads(NEWS.read_text(encoding="utf-8"))
    items = d.get("items", [])
    now = datetime.now(timezone.utc)
    def age_h(x):
        try:
            return (now - datetime.fromisoformat(x["d"] + ":00+00:00")).total_seconds() / 3600
        except Exception:
            return 1e9
    recent = [x for x in items if age_h(x) <= 72]
    W = [words(x["t"]) for x in recent]
    # Same story = at least 3 shared key words (or 60% of the shorter title's key words), from another outlet.
    grp = list(range(len(recent)))
    def root(i):
        while grp[i] != i:
            i = grp[i]
        return i
    for i, x in enumerate(recent):
        outs = {x["o"]}
        for j, y in enumerate(recent):
            if i != j:
                s = len(W[i] & W[j])
                if s >= 3 or (s >= 2 and s >= 0.6 * min(len(W[i]), len(W[j]) or 1)):
                    grp[root(j)] = root(i)
                    if y["k"] != x["k"] and y["o"] not in outs:
                        outs.add(y["o"])
        x["c"] = len(outs)
        if len(outs) > 1:
            x["al"] = sorted(o for o in outs if o != x["o"])[:5]
    for i, x in enumerate(recent):
        x["_g"] = root(i)
    look = sorted(recent, key=age_h)[:CHECK]
    def one(x):
        bs, bl = bluesky(x["u"]); time.sleep(0.3)
        return x, bs, bl, reddit(x["u"])
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, look))
    for x, bs, bl, rd in res:
        if bs: x["bs"], x["bl"] = bs, bl
        if rd: x["rd"] = rd
    pins = {l.strip() for l in PIN.read_text(encoding="utf-8").splitlines() if l.strip().startswith("http")} if PIN.exists() else set()
    for x in recent:
        x["z"] = round(4 * (x.get("c", 1) - 1) + x.get("bs", 0) + 0.2 * x.get("bl", 0) + 0.1 * x.get("rd", 0), 1)
    day = [x for x in recent if age_h(x) <= 24]
    br = [x for x in items if x["u"] in pins]
    br += sorted([x for x in day if x["u"] not in pins and (x.get("c", 1) >= 2 or x["z"] >= 10)], key=lambda x: -x["z"])
    def one_per_story(l, n):
        out, seen = [], set()
        for x in l:
            if x.get("_g") not in seen or x["u"] in pins:
                seen.add(x.get("_g")); out.append(x["u"])
        return out[:n]
    d["breaking"] = one_per_story(br, 4)
    d["shared"] = one_per_story(sorted([x for x in recent if x["z"] > 0], key=lambda x: -x["z"]), 10)
    for x in recent:
        x.pop("_g", None)
    NEWS.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hits = sum(1 for _, bs, _, rd in res if bs or rd)
    print(f"News buzz: {len(recent)} stories in 72h, {sum(1 for x in recent if x['c'] > 1)} covered by 2+ outlets, {hits}/{len(look)} shared on Bluesky/Reddit, {len(d['breaking'])} breaking")


if __name__ == "__main__":
    main()
