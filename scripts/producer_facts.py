"""Producer facts from Wikidata (CC0), matched exactly by Genius artist id (Wikidata P2373) (Philip, Dec 21).

Reads site/producers.json (Genius profile links), finds each producer's Wikidata item through its Genius slug,
then pulls the same facts the artist bios use: born / died, birthplace, English Wikipedia page, MusicBrainz and
Discogs ids, Instagram / X / TikTok / Facebook. -> data/producer_wd.json {producer key: facts}.
Re-checks once a week; no match means no facts (names alone are never matched, so no wrong people).
"""
import json
import sys
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from wiki import facts, q_of, sparql, v  # noqa: E402

OUT = ROOT / "data/producer_wd.json"


def main():
    pj = json.loads((ROOT / "site/producers.json").read_text(encoding="utf-8"))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if old.get("t") and (date.today() - date.fromisoformat(old["t"])).days < 7 and "--force" not in sys.argv:
        print("  producer facts: checked this week")
        return
    slug = {}
    for p in pj.get("producers", []):
        u = p.get("u") or ""
        if "/artists/" in u:
            slug[urllib.parse.unquote(u.rsplit("/artists/", 1)[-1].strip("/"))] = p["k"]
    qmap, ids = {}, list(slug)
    for i in range(0, len(ids), 200):
        vals = " ".join('"%s"' % s.replace('"', "") for s in ids[i:i + 200])
        rs = sparql(f"""SELECT ?item ?g WHERE {{ VALUES ?g {{ {vals} }} ?item wdt:P2373 ?g }}""")
        for b in rs or []:
            k = slug.get(v(b, "g"))
            if k:
                qmap.setdefault(k, q_of(v(b, "item")))
    f = facts(qmap) if qmap else {}
    OUT.write_text(json.dumps({"t": date.today().isoformat(), "f": f}, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    print(f"  producer facts: {len(slug)} producers with a Genius page, {len(qmap)} on Wikidata, {len(f)} with facts")


if __name__ == "__main__":
    main()
