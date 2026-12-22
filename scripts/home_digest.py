"""Home page digest: one small file with the live proof the TORCH home page shows for every section of the site.

The home page previews everything on TORCH (labels, producers, awards, podcasts, events, churches, hymns ...).
Loading each section's full data file just to show one number would cost megabytes, so this script reads the
files the nightly update already built and saves the handful of facts the home page needs:

  site/home.json {"asof", "n": {counts}, "media", "creators", "pod", "events", "sung", "church", "pulse",
                  "otd", "radar", "newrel", "press", "cov": {video id: album cover, for the Top 5}}

Every value is copied from a file in site/ (nothing is made up here). A section whose file is missing is left out,
and the home page hides that proof instead of showing a blank. Run at the end of the nightly update.
"""
import json
import re
import unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def load(name):
    p = SITE / name
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception as e:
        print("  home digest: could not read", name, str(e)[:80])
        return None


JUNK = re.compile(r"\s*[\(\[【][^\)\]】]*[\)\]】]")
FEAT = re.compile(r"\s+(feat\.?|ft\.?|featuring|with)\s+.*$", re.I)


def nk(s):
    """A title boiled down for matching: no brackets, no "feat. ...", letters and digits only."""
    s = FEAT.sub("", JUNK.sub("", str(s or "")))
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def covers(d):
    """Album art for the songs in the home page's Top 5: video id -> Deezer cover.

    The home Top 5 can show any country's Daily or main chart, so this looks at the top 7 of each. A song gets a
    cover only when one of the artist's own releases (site/disco/<artist>.json) has a track with the same title:
    the earliest such release, so it is the record the song first came out on. No match = the video thumbnail stays.
    """
    if not d:
        return {}
    lists = []
    for src in (d, (d.get("periods") or {}).get("day") or {}):
        lists.append(((src.get("songs") or {}).get("All") or [])[:7])
        for g in (src.get("rsongs") or {}).values():
            lists.append((g.get("All") or [])[:7])
    out, disco = {}, {}
    for x in (x for l in lists for x in l):
        if x["id"] in out or not x.get("k"):
            continue
        k = x["k"]
        if k not in disco:
            p = SITE / "disco" / f"{k}.json"
            try:
                disco[k] = json.loads(p.read_text(encoding="utf-8")).get("al") or [] if p.exists() else []
            except Exception:
                disco[k] = []
        # the song's name as the site shows it: the part of the video title that isn't the artist's name
        parts = [nk(p) for p in re.split(r"\s+[-–|/]+\s+|\s*//\s*", str(x.get("t") or ""))]
        names = {p for p in parts if len(p) >= 3 and p != nk(x.get("a"))}
        hits = [al for al in disco[k] if al.get("c") and any(nk(tr[0]) in names for tr in al.get("tr") or [])]
        if hits:
            out[x["id"]] = min(hits, key=lambda al: al.get("d") or "9999")["c"]
    return out


def main():
    today = date.today().isoformat()
    out = {"asof": today, "n": {}}
    n = out["n"]

    d = load("data.json")
    if d:
        n.update(artists=d["counts"]["artists"], channels=d["counts"]["channels"], videos=d["counts"]["videos"],
                 genres=len([g for g in d.get("genres", []) if g != "All"]), countries=len(d.get("regions", [])),
                 langs=len(d.get("langs", [])), shorts=d.get("shorts_n") or len(d.get("shorts", [])))

    m = load("media.json")
    if m:
        ch, O = m.get("charts", {}), m.get("outlets", {})
        n.update(outlets=len(ch.get("All", [])), creators=len(ch.get("cr:All", [])), churches=len(ch.get("ch:All", [])))
        card = lambda k: {"k": k, "n": O[k]["n"], "cat": O[k].get("cat", ""), "sc": round(O[k].get("sc") or 0), "im": O[k].get("im") or ""}
        out["media"] = [card(r[0]) for r in ch.get("All", [])[:3] if r[0] in O]
        out["creators"] = [card(r[0]) for r in ch.get("cr:All", [])[:3] if r[0] in O]

    j = load("labels.json")
    if j:
        n["labels"] = len(j.get("labels", []))
    j = load("producers.json")
    if j:
        n["producers"] = len(j.get("producers", []))
    j = load("awards.json")
    if j:
        A = j.get("a", {})
        n.update(award_shows=len(j.get("shows", [])), award_artists=len(A),
                 award_wins=sum(1 for v in A.values() for x in v if x.get("r") == "win"))
    j = load("hymns.json")
    if j:
        n["hymns"] = len(j)
    j = load("games/trivia.json")
    if j:
        n["trivia"] = len(j)
    j = load("lyrics.json")
    if j:
        n["lyrics"] = j.get("n") or len(j.get("l", []))

    j = load("podcasts.json")
    if j and j.get("l"):
        n["podcasts"] = len(j["l"])
        out["pod"] = [{"t": x.get("t", ""), "au": x.get("au", ""), "im": x.get("im", "")} for x in j["l"][:3]]

    j = load("events.json")
    if j:
        ev = sorted((x for x in j.get("events", []) if x.get("d", "") >= today), key=lambda x: (x["d"], x.get("tm", "")))
        n["events"] = len(ev)
        seen, nxt = set(), []          # the next date of each artist or tour, so one tour doesn't fill the list
        for x in ev:
            if x.get("a") in seen:
                continue
            seen.add(x.get("a"))
            nxt.append({"d": x["d"], "a": x.get("a", ""), "k": x.get("k", ""), "v": x.get("v", ""),
                        "c": ", ".join(y for y in (x.get("c"), x.get("r")) if y), "tour": x.get("tour", "")})
            if len(nxt) == 6:
                break
        out["events"] = nxt

    j = load("church_songs.json")
    if j:
        n.update(church_tracked=j.get("tracked") or 0, church_services=j.get("services") or 0)
        out["sung"] = [{"t": x["t"], "n": x.get("n", 0), "w": x.get("w", "")} for x in (j.get("charts", {}).get("week") or [])[:3]]

    j = load("pulse.json")
    if j:
        mu = j.get("music") or []
        if mu:
            last = mu[-1]
            out["pulse"] = {"d": last[0], "views": last[1], "gain": last[2], "vids": last[3]}
        cd = j.get("church_days") or {}
        if cd:
            k = max(cd)
            out["church"] = {"d": k, "all": cd[k].get("all", 0), "n": cd[k].get("all_n", 0)}

    j = load("onthisday.json")
    if j:
        days = {}
        for k, v in (j.get("days") or {}).items():
            b = sorted(v.get("b") or [], key=lambda x: -(x.get("pop") or 0))[:2]
            r = sorted(v.get("r") or [], key=lambda x: -(x.get("pop") or 0))[:2]
            days[k] = {"b": [{"k": x["k"], "a": x["a"], "kind": x.get("kind", ""), "age": x.get("age")} for x in b],
                       "r": [{"k": x["k"], "a": x["a"], "ti": x.get("ti", ""), "ty": x.get("ty", ""), "age": x.get("age"), "c": x.get("c", "")} for x in r]}
        out["otd"] = days

    j = load("radar.json")
    if j:
        out["radar"] = [{"a": x.get("a", ""), "k": x.get("k", ""), "t": x.get("t", ""), "y": x.get("y", ""), "o": x.get("o", ""),
                         "u": x.get("u", ""), "d": x.get("d", "")} for x in (j.get("items") or [])[:4]]

    j = load("newrel.json")
    if j:
        al = [x for x in (j.get("al") or []) if x.get("c")]
        n["newrel"] = len(j.get("al") or []) + len(j.get("sg") or [])
        out["newrel"] = [{"ti": x["ti"], "a": x["a"], "k": x["k"], "ty": x.get("ty", ""), "d": x.get("d", ""), "c": x["c"],
                          "g": x.get("g", ""), "id": x.get("id"), "n": x.get("n")} for x in al[:12]]

    j = load("news.json")
    if j:
        by = {x["u"]: x for x in j.get("items") or []}
        pick = [by[u] for u in (j.get("breaking") or []) + (j.get("shared") or []) if u in by]
        seen, press = set(), []
        for x in pick + (j.get("items") or []):
            if x["u"] in seen:
                continue
            seen.add(x["u"])
            press.append({"t": x.get("t", ""), "u": x["u"], "o": x.get("o", ""), "d": x.get("d", "")})
            if len(press) == 4:
                break
        out["press"] = press
        n["news"] = len(j.get("items") or [])

    cov = covers(d)
    if cov:
        out["cov"] = cov

    (SITE / "home.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("home digest:", ", ".join(f"{k} {v}" for k, v in sorted(n.items())))


if __name__ == "__main__":
    main()
