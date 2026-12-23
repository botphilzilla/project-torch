"""Short artist bios from English Wikipedia (official API, no key).

  data/wiki_bio.json  {artist key: {"t": checked, "x": text, "u": article, "n": article title, "r": revision}} or {"t": checked, "none": 1}

The text is CC BY-SA 4.0, so every place that shows it names Wikipedia, links the article and links the licence. Only articles
scripts/wiki.py already tied to the artist's Wikidata item are read, and the answer must name that same item, so a renamed or
wrong article is dropped. An artist's own bio (verified profile) always replaces this one on the page.
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

from song_pool import load, save

OUT = "data/wiki_bio.json"
UA = "TORCH/2.0 (info@torchcharts.com)"
SECONDS = int(os.environ.get("BIO_SECONDS", "420"))
REFRESH = 30
LONG = 620


def summaries(titles):
    """{title asked for: page} for up to 20 articles in one call, or None when Wikipedia did not answer. (The REST address takes one
    article a call, and Wikipedia slowed 1,900 of those down to one every 6 seconds.)"""
    q = {"action": "query", "format": "json", "formatversion": 2, "redirects": 1, "prop": "extracts|pageprops|info", "inprop": "url", "exintro": 1,
         "explaintext": 1, "exlimit": "max", "ppprop": "wikibase_item|disambiguation", "titles": "|".join(titles), "maxlag": 5}
    for a in range(5):
        wait = 2 ** (a + 1)
        try:
            r = urllib.request.Request("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
            j = json.loads(urllib.request.urlopen(r, timeout=40).read())
            if "query" in j:
                step = {x["from"]: x["to"] for g in ("normalized", "redirects") for x in j["query"].get(g) or []}
                pages, out = {p["title"]: p for p in j["query"].get("pages") or []}, {}
                for t in titles:
                    n = t
                    for _ in range(3):
                        n = step.get(n, n)
                    out[t] = pages.get(n) or {}
                return out
        except urllib.error.HTTPError as e:
            wait = min(int(e.headers.get("Retry-After") or 0) or wait, 60)
        except (OSError, ValueError):
            pass
        time.sleep(wait)
    return None


def trim(t):
    """Whole sentences up to about LONG letters. Initials and "Jr." don't end a sentence."""
    t = re.sub(r"\s*\(\s*[,;]?\s*\)", "", t or "")  # brackets left empty where a sound clip was
    t = re.sub(r"\s*\(\d{4}-\d\d(-\d\d)?\)", "", t)  # the hidden machine date after a written one
    t = re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", t)).strip()
    if len(t) <= LONG:
        return t
    ends = [m.end(1) for m in re.finditer(r"(?<![A-Z])(?<!\b[A-Z][a-z])(?<!\bNo)([.!?][\"”)]?)\s+(?=[A-Z“\"])", t) if m.end(1) <= LONG]
    return t[:ends[-1]] if ends else t[:LONG].rsplit(" ", 1)[0] + "…"


def main():
    cache, today = load(OUT, {}), date.today()
    wd = load("data/wikidata.json", {}).get("f") or {}
    want = {k: f for k, f in wd.items() if f.get("wp")}
    cache = {k: v for k, v in cache.items() if k in want}
    age = lambda k: (today - date.fromisoformat(cache[k]["t"])).days if k in cache else 9999
    todo = sorted((k for k in want if age(k) >= REFRESH), key=lambda k: -age(k))
    t0, n = time.time(), 0
    for i in range(0, len(todo), 20):
        if time.time() - t0 > SECONDS:
            break
        part = todo[i:i + 20]
        got = summaries([want[k]["wp"].replace("_", " ") for k in part])
        if got is None:
            print("  Wikipedia not answering; stopping for now")
            break
        for k in part:
            j = got[want[k]["wp"].replace("_", " ")]
            pp, text = j.get("pageprops") or {}, trim((j.get("extract") or "").split("\n\n")[0].replace("\n", " "))
            if len(text) < 160:  # a one-line opening: take the next paragraphs along
                text = trim(j.get("extract"))
            ok = pp.get("wikibase_item") == want[k].get("q") and "disambiguation" not in pp and len(text) >= 60 and not text.startswith(('"', "\u201c"))  # an opening in quotes is a song or hymn
            cache[k] = {"t": today.isoformat(), **({"x": text, "u": j["fullurl"], "n": j["title"], "r": str(j.get("lastrevid") or "")} if ok else {"none": 1})}
            n += 1
        save(OUT, cache)
        time.sleep(1)
    save(OUT, cache)
    print(f"  Wikipedia bios: {n} read, {sum(1 for c in cache.values() if c.get('x'))} artists have one, {len(todo) - n} waiting")


if __name__ == "__main__":
    main()
