"""Record label logos for the Labels pages.

For each label with a roster on TORCH (biggest first), looks the label up on Wikidata: an item that is a
record label (or a subclass of one) with the same name. Its logo (P154, a free file on Wikimedia Commons)
and official website (P856) are kept in data/label_logos.json and merged into site/labels.json as "lo"
(logo image URL) and "ws" (website). Labels with no Commons logo fall back on the site to their website icon.
data/label_logos.csv (label,logo,website) sets or fixes one by hand and always wins.
Rate limited: about 120 new labels a night; a miss is retried after 30 days.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/label_logos.json"
HAND = ROOT / "data/label_logos.csv"
SITE = ROOT / "site/labels.json"
UA = {"User-Agent": "TorchChartsBot/1.0 (https://torchcharts.com; label logos)"}
MAX_NEW = int(os.environ.get("LOGOS_MAX", "120"))
LABEL_CLASSES = {"Q18127", "Q2442401", "Q1123526", "Q4830453", "Q783794", "Q891723"}  # record label, independent label, music publisher, business, company, public company


def get(url, params):
    for a in range(3):
        try:
            req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers=UA)
            j = json.loads(urllib.request.urlopen(req, timeout=30).read())
            time.sleep(0.5)
            return j
        except Exception as e:
            print("  retry", a + 1, str(e)[:80])
            time.sleep(4 * (a + 1))
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(records|recordings|music|group|entertainment|label|inc|llc|ltd)\b", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def lookup(name):
    j = get("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": name, "language": "en", "type": "item", "limit": "7", "format": "json"})
    if j is None:
        return None
    ids = [r["id"] for r in j.get("search", []) if norm(r.get("label", "")) == norm(name) or norm(name) in {norm(a) for a in r.get("aliases", [])}]
    if not ids:
        return {}
    e = get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims", "format": "json"})
    if e is None:
        return None
    for qid in ids:
        cl = (e.get("entities", {}).get(qid) or {}).get("claims", {})
        kinds = {c["mainsnak"].get("datavalue", {}).get("value", {}).get("id") for c in cl.get("P31", [])}
        if not kinds & LABEL_CLASSES and "P264" not in cl and "Q18127" not in kinds:
            continue
        logo = next((c["mainsnak"]["datavalue"]["value"] for c in cl.get("P154", []) if c["mainsnak"].get("datavalue")), "")
        site = next((c["mainsnak"]["datavalue"]["value"] for c in cl.get("P856", []) if c["mainsnak"].get("datavalue")), "")
        lo = ("https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(logo.replace(" ", "_")) + "?width=240") if logo else ""
        return {"q": qid, "lo": lo, "ws": site}
    return {}


def main():
    if not SITE.exists():
        return
    lab = json.loads(SITE.read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    retry = (date.today() - timedelta(days=30)).isoformat()
    new = 0
    for l in lab["labels"]:
        if l.get("ind") or not l["arts"] or not l.get("pg", 1) or new >= MAX_NEW:
            continue
        c = cache.get(l["k"])
        if c and (c.get("q") or c.get("t", "") >= retry):
            continue
        r = lookup(l["n"])
        if r is None:
            continue
        cache[l["k"]] = {**r, "t": date.today().isoformat()}
        new += 1
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    hand = {}
    if HAND.exists():
        for r in csv.DictReader(open(HAND, encoding="utf-8")):
            if r.get("label"):
                hand[r["label"].strip().lower()] = r
    info = json.loads((ROOT / "data/label_info.json").read_text(encoding="utf-8")) if (ROOT / "data/label_info.json").exists() else {}
    n = 0
    for l in lab["labels"]:
        c = cache.get(l["k"]) or {}
        x = info.get(l["k"]) or {}  # label_info.py: socials + more logo candidates (MusicBrainz, the label's own site)
        if x.get("so"):
            l["so"] = x["so"]
        if x.get("lc"):
            l["lc"] = x["lc"][:4]
        if not c.get("ws") and x.get("ws"):
            c = {**c, "ws": x["ws"]}
        h = hand.get(l["n"].lower()) or {}
        lo, ws = (h.get("logo") or "").strip() or c.get("lo", ""), (h.get("website") or "").strip() or c.get("ws", "")
        if lo:
            l["lo"] = lo
            n += 1
        if ws:
            l["ws"] = ws
    SITE.write_text(json.dumps(lab, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"label logos: {new} looked up, {n} labels with a logo, {sum(1 for l in lab['labels'] if l.get('ws'))} with a website")


if __name__ == "__main__":
    main()
