"""The songs worth matching to other music databases, most important first. Shared by deezer_tracks.py and song_credits.py.

Order: Hot 100, genre charts, country and language charts, then every artist's own most viewed songs.
Song titles come from YouTube, so matching is strict: same artist (by id, never by name alone), same title, and the same
kind of recording (a live take never borrows the studio version's tempo, code or credits).
"""
import json
import re
from pathlib import Path

from build import core, nrm

ROOT = Path(__file__).resolve().parent.parent
KINDS = (("live", r"\blive\b|ao vivo|en vivo|en directo|worship night"), ("acoustic", r"acoustic|ac[uú]stic|unplugged|\bpiano\b|stripped"),
         ("remix", r"\bremix\b|\bmix\b|\brmx\b"), ("instrumental", r"instrumental|karaoke|backing track|\bstems?\b"),
         ("speed", r"sped up|slowed|nightcore|reverb"), ("part", r"reprise|interlude|\bintro\b|medley|mashup|cover\b"))


def load(p, d):
    try:
        return json.loads((ROOT / p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return d


def save(p, j):
    (ROOT / p).write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")


def kinds(*texts):
    t = " ".join(x or "" for x in texts)
    return {k for k, rx in KINDS if re.search(rx, t, re.I)}


def bare(t):
    """A title from Deezer or MusicBrainz without (brackets) and guest credits, folded for comparing."""
    t = re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", t or "")
    t = re.split(r"\s+(?:ft\.?|feat\.?|featuring)\s+", t, flags=re.I)[0]
    return nrm(re.split(r"\s+-\s+(?:live|ao vivo|en vivo|acoustic|remix|single|radio)\b", t, flags=re.I)[0])


def same(song, title, extra=""):
    """True when a database title is this song: equal once cleaned (never "starts with"), and the same kind of recording."""
    c = core({**song, "t": re.sub(r"[\(\[][^\)\]]*[\)\]]", " ", song["t"])})  # "(Live)" is compared by kind below, not as part of the name
    return bool(c) and len(c) >= 2 and bare(title) == c and kinds(song["t"]) == kinds(title, extra)


def pool(per_artist=8):
    """[{id, k, a, t}] with no repeats."""
    d, seen, out = load("site/data.json", {}), set(), []

    def add(x, k=None, a=None):
        if x.get("id") and x["id"] not in seen:
            seen.add(x["id"])
            out.append({"id": x["id"], "k": x.get("k") or k, "a": x.get("a") or a, "t": x.get("t") or ""})

    songs = d.get("songs") or {}
    for g in ["All"] + [g for g in songs if g != "All"]:
        for x in songs.get(g) or []:
            add(x)
    for G in (d.get("rsongs") or {}).values():
        for l in G.values():
            for x in l:
                add(x)
    rest = []
    for f in (ROOT / "site/artists").glob("*.json"):
        p = json.loads(f.read_text(encoding="utf-8"))
        for i, x in enumerate(sorted(p.get("songs") or [], key=lambda x: -(x.get("v") or 0))[:per_artist]):
            rest.append((i, -(x.get("v") or 0), x, p["k"], p["a"]))
    for _, _, x, k, a in sorted(rest, key=lambda r: r[:2]):
        add(x, k, a)
    return out
