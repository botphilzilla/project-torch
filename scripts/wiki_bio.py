"""Short artist bios from English Wikipedia (REST summary API, no key).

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


def summary(title):
    """The summary, {} when there is no such article, None when Wikipedia did not answer."""
    u = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"), safe="")
    for a in range(4):
        try:
            return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"}), timeout=25).read())
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                return {}
            time.sleep(min(int(e.headers.get("Retry-After") or 0) or 2 ** (a + 1), 60))
        except Exception:  # noqa: BLE001
            time.sleep(2 ** (a + 1))
    return None


def trim(t):
    """Whole sentences up to about LONG letters. Initials and "Jr." don't end a sentence."""
    t = re.sub(r"\s+", " ", t or "").strip()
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
    t0, n, fails = time.time(), 0, 0
    for k in todo:
        if time.time() - t0 > SECONDS:
            break
        j = summary(want[k]["wp"])
        if j is None:
            fails += 1
            if fails >= 5:
                print("  Wikipedia not answering; stopping for now")
                break
            continue
        fails, n = 0, n + 1
        ok = j.get("type") == "standard" and j.get("wikibase_item") == want[k].get("q") and len(j.get("extract") or "") >= 60
        cache[k] = {"t": today.isoformat(), **({"x": trim(j["extract"]), "u": j["content_urls"]["desktop"]["page"], "n": j.get("title"), "r": j.get("revision")} if ok else {"none": 1})}
        time.sleep(0.1)
    save(OUT, cache)
    print(f"  Wikipedia bios: {n} read, {sum(1 for c in cache.values() if c.get('x'))} artists have one, {len(todo) - n} waiting")


if __name__ == "__main__":
    main()
