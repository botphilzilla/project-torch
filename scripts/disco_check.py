"""Wrong-artist and merged-artist discography check (Philip, Dec 21: "make sure there are no mistakes like this").

Deezer sometimes files many different artists who share a name under ONE profile (Indira: a Cameroonian gospel
singer plus Hare Krishna, Spanish and German acts), or our match is simply a different artist with the same name
(Avalon the psytrance act instead of Avalon the CCM group). For every artist with a YouTube channel, each
discography is compared with the artist's own YouTube video titles:

  - "own" release  = its title or one of its track titles shows up in the artist's YouTube titles.
  - "own" label    = a label with at least one own release.
  - "known" label  = a label several tracked TORCH artists release on (Word, Integrity, Tooth & Nail ...).

Then:
  - Mixed profile (under 40% of the releases are on own/known labels, 3+ labels): releases that are neither own
    nor on an own/known label, and have no Christian words in their titles, are dropped. The kept labels are saved in data/disco_keep_auto.json, and
    discography.py applies them on every refresh (and looks deeper than the newest 120 releases).
  - No overlap at all (15+ YouTube titles, 5+ releases, few known labels): the other Deezer artists with exactly
    that name are tried; one whose top songs match the YouTube titles is pinned in data/disco_fix.csv. If none
    match, the discography is turned off ("none") instead of showing someone else's music.
  - No overlap but mostly known Christian labels: the discography is probably right and the YouTube CHANNEL is
    wrong. Listed for review, nothing changed.
Hand rules always win: data/disco_fix.csv (key,dz,note) and data/disco_keep.csv (key,labels regex,note).
Report: data/disco_check.json.
"""
import csv
import json
import os
import re
import subprocess
import time
import unicodedata
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DISCO = ROOT / "site/disco"
FIX = ROOT / "data/disco_fix.csv"
KEEP = ROOT / "data/disco_keep.csv"
AUTO = ROOT / "data/disco_keep_auto.json"
LOG = ROOT / "data/disco_check.json"
SEARCH_BUDGET = int(os.environ.get("DISCO_CHECK_SEARCH", "80"))
GENERIC = {"intro", "outro", "interlude", "skit", "amen", "hallelujah", "alleluia", "worship", "jesus", "praise",
           "live", "instrumental", "prelude", "reprise", "medley", "untitled", "home", "grace", "love", "remix"}
DISTRO = re.compile(r"records dk|^independent$|distrokid|cd ?baby|tunecore|onerpm|ditto|amuse|routenote|believe|"
                    r"self.?released|^$|unknown|^none$", re.I)


def nt(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def lnorm(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def yt_titles():
    """Every video title we know per artist: full lists (videos branch) plus the latest snapshot."""
    out = defaultdict(list)
    snaps = sorted((ROOT / "data/snapshots").glob("*.json"))
    if snaps:
        for k, vs in (json.loads(snaps[-1].read_text(encoding="utf-8")).get("artists") or {}).items():
            out[k] += [v.get("t", "") for v in vs]
    try:
        subprocess.run(["git", "fetch", "-q", "--depth=1", "origin", "videos"], cwd=ROOT, timeout=120, check=False)
        names = subprocess.run(["git", "ls-tree", "--name-only", "FETCH_HEAD"], cwd=ROOT, capture_output=True,
                               text=True, timeout=60).stdout.split()
        for n in names:
            if n.startswith("a-") and n.endswith(".json"):
                try:
                    vs = json.loads(subprocess.run(["git", "show", "FETCH_HEAD:" + n], cwd=ROOT, capture_output=True,
                                                   text=True, timeout=30).stdout)
                    out[n[2:-5]] += [v.get("t", "") for v in vs]
                except Exception:
                    pass
    except Exception as e:
        print("disco_check: no full video lists:", e)
    return {k: [" " + nt(t) + " " for t in v if t] for k, v in out.items()}


def hits(titles, yt):
    for t in titles:
        n = nt(t)
        if len(n.replace(" ", "")) >= 4 and n not in GENERIC and any(f" {n} " in y for y in yt):
            return True
    return False


FAITH = re.compile(r"\b(god|jesus|jesu|christ|cristo|christo|lord|senor|senhor|seigneur|dieu|deus|dios|gott|bog|mungu|"
                   r"yeshua|yahweh|jehovah|messiah|savior|saviour|salvador|holy|santo|saint|sainte|spirit|espiritu|"
                   r"worship|praise|alabanza|louange|adoracao|adoracion|gospel|hymn|hymns|himno|psalm|psalms|salmo|"
                   r"hallelujah|aleluya|aleluia|alleluia|amen|hosanna|glory|gloria|gloire|grace|gracia|graca|mercy|"
                   r"cross|cruz|croix|heaven|cielo|ceu|ciel|faith|fe|foi|church|iglesia|igreja|eglise|bible|"
                   r"calvary|calvario|resurrection|redeemer|redemption|testimony|blessed|bendito|abba|emmanuel|"
                   r"immanuel|zion|sion|kingdom|reino|royaume|prayer|oracion|pray|priere|soul|alma|believe)\b")


def own(r, yt, ref=()):
    names = [r.get("ti", "")] + [x[0] for x in r.get("tr") or []]
    return nt(r.get("ti")) in ref or hits(names, yt)


def faith(r):
    """Christian words in the release or its songs: never dropped as "someone else's" music."""
    names = [r.get("ti", "")] + [x[0] for x in r.get("tr") or []]
    return sum(bool(FAITH.search(nt(n))) for n in names) >= max(1, len(names) // 4)


def dz(path):
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.deezer.com" + path, headers={"User-Agent": "TorchCharts/1.0"}), timeout=25).read())
    except Exception:
        return None
    time.sleep(0.2)
    return j


def main():
    arts = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    fixrows = list(csv.DictReader(FIX.open(encoding="utf-8"))) if FIX.exists() else []
    fixed = {r["key"] for r in fixrows}
    hand = {r["key"] for r in csv.DictReader(KEEP.open(encoding="utf-8"))} if KEEP.exists() else set()
    auto = json.loads(AUTO.read_text(encoding="utf-8")) if AUTO.exists() else {}
    files = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in DISCO.glob("*.json")}
    # Labels used by several different TORCH artists are real Christian-music labels.
    users = defaultdict(set)
    for k, j in files.items():
        for r in j.get("al") or []:
            if not DISTRO.search(r.get("lb") or ""):
                users[lnorm(r.get("lb"))].add(k)
    known = {l for l, ks in users.items() if len(ks) >= 3}
    YT = yt_titles()
    # MusicBrainz release groups, when Wikidata confirms it's the same artist, count as the artist's own releases.
    mb = json.loads((ROOT / "data/mb.json").read_text(encoding="utf-8")) if (ROOT / "data/mb.json").exists() else {}
    wd = json.loads((ROOT / "data/wikidata.json").read_text(encoding="utf-8")) if (ROOT / "data/wikidata.json").exists() else {}
    REF = {k: {nt(g[1]) for g in m.get("rg") or [] if len(g) > 1 and nt(g[1])} for k, m in mb.items()
           if m.get("id") and m.get("id") == (wd.get(k) or {}).get("mb")}
    rep = {"t": date.today().isoformat(), "mixed": {}, "off": {}, "repinned": {}, "channel_review": {}, "checked": 0}
    searched = 0
    for k, j in sorted(files.items()):
        al = j.get("al") or []
        yt = YT.get(k) or []
        if k not in arts or len(yt) < 10 or len(al) < 5 or k in fixed and k not in auto:
            continue
        rep["checked"] += 1
        mine = [own(r, yt, REF.get(k, ())) for r in al]
        ownl = {lnorm(r.get("lb")) for r, m in zip(al, mine) if m}
        good = [m or faith(r) or lnorm(r.get("lb")) in ownl or lnorm(r.get("lb")) in known for r, m in zip(al, mine)]
        share = sum(good) / len(al)
        nlab = len({lnorm(r.get("lb")) for r in al})
        if not any(mine):
            kshare = sum(lnorm(r.get("lb")) in known for r in al) / len(al)
            if kshare >= 0.3:
                rep["channel_review"][k] = {"releases": len(al), "known_label_share": round(kshare, 2), "videos": len(yt)}
                continue
            if len(yt) < 15 or k in fixed:
                continue
            # A different artist with the same name: try the other exact-name Deezer artists.
            best = None
            if searched < SEARCH_BUDGET:
                searched += 1
                r = dz("/search/artist?" + urllib.parse.urlencode({"q": arts[k]["artist"], "limit": 15}))
                if r is None:
                    print("disco_check: Deezer unreachable, stopping searches")
                    searched = SEARCH_BUDGET
                    continue
                for a in (r.get("data") or [])[:8]:
                    if lnorm(a.get("name")) != lnorm(arts[k]["artist"]) or a.get("id") == j.get("dz"):
                        continue
                    top = dz(f"/artist/{a['id']}/top?limit=50") or {}
                    n = sum(hits([t.get("title", "")], yt) for t in top.get("data") or [])
                    if n >= 2 and (not best or n > best[1]):
                        best = (a["id"], n)
            else:
                continue
            note = f"auto {date.today()}: Deezer {j.get('dz')} is a different artist (no song matches the YouTube channel)"
            if best:
                fixrows.append({"key": k, "dz": str(best[0]), "note": note + f"; {best[1]} songs match Deezer {best[0]}"})
                rep["repinned"][k] = {"old": j.get("dz"), "new": best[0], "matches": best[1]}
            else:
                fixrows.append({"key": k, "dz": "none", "note": note})
                rep["off"][k] = {"old": j.get("dz"), "releases": len(al), "videos": len(yt)}
            fixed.add(k)
            (DISCO / f"{k}.json").unlink()
            continue
        if k in hand or share >= 0.4 or nlab < 3:
            continue
        keep = sorted({r.get("lb") or "" for r, g in zip(al, good) if g})
        drop = [r["ti"] for r, g in zip(al, good) if not g]
        auto[k] = {"labels": keep, "t": date.today().isoformat()}
        j["al"] = [r for r, g in zip(al, good) if g]
        (DISCO / f"{k}.json").write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        rep["mixed"][k] = {"kept": len(j["al"]), "dropped": len(drop), "dropped_titles": drop[:12]}
    with FIX.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["key", "dz", "note"])
        w.writeheader()
        w.writerows(fixrows)
    AUTO.write_text(json.dumps(auto, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    LOG.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"disco_check: {rep['checked']} checked, {len(rep['mixed'])} merged profiles trimmed, "
          f"{len(rep['repinned'])} re-pinned, {len(rep['off'])} turned off, {len(rep['channel_review'])} channels to review")


if __name__ == "__main__":
    main()
