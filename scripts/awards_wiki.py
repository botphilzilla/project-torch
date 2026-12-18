"""Christian music award winners AND nominees from Wikipedia's award tables, matched to TORCH artists.

Wikidata (awards.py) misses many Dove, GRAMMY gospel and Stellar entries, so this reads the award pages themselves:
- every GMA Dove Awards ceremony page and every "Dove Award for ..." category page
- every GRAMMY category page for gospel, Christian, inspirational and roots gospel music
- Stellar Awards and K-LOVE Fan Awards ceremony pages
A linked name in a winner/nominee row is matched to an artist by its Wikipedia title (from Wikidata, see
data/awards_wd.json "wiki") or by exact name. Winner rows are the bold / highlighted / ‡ ones; the rest are nominees.
Output: data/awards_wiki.json, merged into site/awards.json by awards.py. Refreshed weekly (AWARDS_WIKI=1 forces).
"""
import csv, html, json, os, re, time, unicodedata, urllib.parse, urllib.request
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/awards_wiki.json"
API = "https://en.wikipedia.org/w/api.php"
UA = {"User-Agent": "TorchChartsBot/1.0 (https://torchcharts.com; award lists)"}
REFRESH_DAYS = 6
SEARCHES = [
    ("Dove Award", 'intitle:"GMA Dove Awards"', "li"),
    ("Dove Award", 'intitle:"Dove Award for"', "tr"),
    ("GRAMMY", 'intitle:"Grammy Award for" gospel', "tr"),
    ("GRAMMY", 'intitle:"Grammy Award for" christian', "tr"),
    ("GRAMMY", 'intitle:"Grammy Award for" inspirational', "tr"),
    ("Stellar Award", 'intitle:"Stellar Awards"', "li"),
    ("Stellar Award", 'intitle:"Stellar Award for"', "tr"),
    ("K-LOVE Fan Award", 'intitle:"K-Love Fan Awards"', "li"),
    ("GMA Canada Covenant Award", 'intitle:"Covenant Awards"', "li"),
]
TITLE_OK = {
    "Dove Award": re.compile(r"dove award", re.I),
    "GRAMMY": re.compile(r"^grammy award for .*(gospel|christian|inspirational|religious|sacred)", re.I),
    "Stellar Award": re.compile(r"stellar award", re.I),
    "K-LOVE Fan Award": re.compile(r"k-?love fan award", re.I),
    "GMA Canada Covenant Award": re.compile(r"covenant award", re.I),
}


def api(params, tries=4):
    q = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    for a in range(tries):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(API + "?" + q, headers=UA), timeout=40).read())
            time.sleep(0.6)
            return j
        except Exception as e:
            print("  wiki retry", a + 1, str(e)[:100])
            time.sleep(5 * (a + 1))
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", html.unescape(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\s*\((?:band|musician|singer|rapper|group|duo|artist|american band|christian band|gospel singer|singer-songwriter|[^)]*musician[^)]*|[^)]*band[^)]*|[^)]*singer[^)]*)\)\s*$", "", s)
    return re.sub(r"[^a-z0-9]", "", s)


def text(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def pages():
    seen, out = set(), []
    for show, q, mode in SEARCHES:
        off = 0
        while True:
            j = api({"action": "query", "list": "search", "srsearch": q, "srlimit": "100", "sroffset": off, "srnamespace": "0"})
            if not j:
                break
            for r in j.get("query", {}).get("search", []):
                t = r["title"]
                if t in seen or not TITLE_OK[show].search(t) or t.lower().startswith("list of"):
                    continue
                seen.add(t)
                out.append((show, t, "li" if re.match(r"^\d+(st|nd|rd|th)\b|^\d{4}\b", t) else mode))
            off = (j.get("continue") or {}).get("sroffset")
            if not off:
                break
    return out


LINK = re.compile(r'<a href="/wiki/([^"#?]+)"[^>]*>(.*?)</a>', re.S)
YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")


def links(h):
    return [(urllib.parse.unquote(t).replace("_", " "), text(x)) for t, x in LINK.findall(h)]


def work_of(h):
    """The song or album named in a row: the first quoted title, else the first italic title (text only)."""
    t = text(h)
    m = re.search(r'[“"]([^”"]{2,120})[”"]', t)
    if m:
        return m.group(1).strip()
    m = re.search(r"<i>(.*?)</i>", h, re.S)
    return text(m.group(1)) if m else ""


def won(h):
    return bool(re.search(r"<b>|background:\s*#?(?:FAEB86|faeb86|B0C4DE|b0c4de|gold|#ffd700)|‡|double-dagger|Winner", h))


def parse_page(show, title, mode):
    j = api({"action": "parse", "page": title, "prop": "text", "redirects": "1"})
    if not j or "parse" not in j:
        return []
    h = j["parse"]["text"]
    h = re.split(r'<h2[^>]*>\s*(?:<span[^>]*>)?\s*(?:References|See also|External links|Notes)', h)[0]
    out = []
    page_year = None
    m = YEAR.search(text(h[:6000])) if mode == "li" else None
    if m:
        page_year = int(m.group(1))
    if mode == "li":
        # Ceremony page: categories are headings (<b>, <th>, <h3>), each followed by a list whose bold item won.
        cat = ""
        for tok in re.finditer(r"<h[34][^>]*>(.*?)</h[34]>|<th[^>]*>(.*?)</th>|<t[dh][^>]*>\s*(?:<div[^>]*>\s*)?<b>(.*?)</b>|<p>\s*<b>(.*?)</b>|<li>(.*?)</li>", h, re.S):
            if tok.group(5) is None:
                c = text(next(g for g in tok.groups()[:4] if g is not None))
                if 3 < len(c) < 120:
                    cat = re.sub(r"\[edit\]", "", c).strip()
                continue
            li = tok.group(5)
            if "<li" in li:
                li = li.split("<ul")[0]
            work = work_of(li)
            for t, x in links(li):
                if work and norm(x) == norm(work):
                    continue
                out.append({"t": t, "x": x, "c": cat, "y": page_year, "r": "win" if won(li) else "nom", "w": work})
    else:
        # Category page: table rows, the year carries down across rowspans.
        cat = re.sub(r"^(?:GMA |Grammy |Stellar )?(?:Dove )?Awards? for ", "", title, flags=re.I)
        for tb in re.findall(r"<table[^>]*wikitable.*?</table>", h, re.S):
            yr = None
            for row in re.findall(r"<tr[^>]*>.*?</tr>", tb, re.S):
                cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
                if not cells:
                    continue
                m = YEAR.search(text(cells[0]))
                if m:
                    yr = int(m.group(1))
                work = work_of(row)
                for t, x in links(row):
                    if YEAR.fullmatch(x.strip()) or "Grammy Awards" in t or "Dove Awards" in t or (work and norm(x) == norm(work)):
                        continue
                    out.append({"t": t, "x": x, "c": cat, "y": yr, "r": "win" if won(row) else "nom", "w": work})
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
    for e in out:
        e["u"] = url
        e["s"] = show
    return out


def dump(titles):
    """Debug: print the raw markup the li parser sees on some pages (AWARDS_DUMP="Title|Title")."""
    for title in titles:
        j = api({"action": "parse", "page": title, "prop": "text", "redirects": "1"})
        h = (j or {}).get("parse", {}).get("text", "")
        print("=" * 30, title, len(h))
        for tok in re.finditer(r"<h[234][^>]*>.*?</h[234]>|<th[^>]*>.*?</th>|<td[^>]*>.{0,300}|<p>.{0,200}|<li>.{0,200}", h, re.S):
            print(re.sub(r"\s+", " ", tok.group(0))[:300])


def main():
    if os.environ.get("AWARDS_DUMP"):
        return dump(os.environ["AWARDS_DUMP"].split("|"))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    age = (date.today() - datetime.strptime(old["updated"], "%Y-%m-%d").date()).days if old.get("updated") else 999
    if os.environ.get("AWARDS_WIKI") != "1" and age < REFRESH_DAYS:
        print(f"awards_wiki: cache is {age} days old, skipping")
        return
    arts = list(csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")))
    by_name = defaultdict(list)
    for a in arts:
        by_name[norm(a["artist"])].append(a["key"])
    wd = json.loads((ROOT / "data/awards_wd.json").read_text(encoding="utf-8")) if (ROOT / "data/awards_wd.json").exists() else {}
    by_title = {urllib.parse.unquote(u.rsplit("/", 1)[-1]).replace("_", " "): k for k, u in (wd.get("wiki") or {}).items()}
    ps = pages()
    print(f"awards_wiki: {len(ps)} award pages")
    items = defaultdict(list)
    seen = set()
    rows = 0
    for show, title, mode in ps:
        for e in parse_page(show, title, mode):
            rows += 1
            k = by_title.get(e["t"])
            if not k:
                ks = by_name.get(norm(e["t"])) or by_name.get(norm(e["x"]))
                k = ks[0] if ks and len(ks) == 1 else None
            if not k or not e["y"]:
                continue
            cat = re.sub(r"\s+", " ", e["c"]).strip(" :")
            key = (k, e["s"], e["y"], norm(cat), norm(e["w"]))
            if key in seen:
                if e["r"] == "win":
                    for x in items[k]:
                        if (x["s"], x["y"], norm(x["c"]), norm(x["w"])) == key[1:]:
                            x["r"] = "win"
                continue
            seen.add(key)
            items[k].append({"s": e["s"], "c": cat, "y": e["y"], "r": e["r"], "w": e["w"][:120], "u": e["u"]})
    if not items and old.get("items"):
        print("awards_wiki: nothing parsed, keeping the old cache")
        return
    OUT.write_text(json.dumps({"updated": date.today().isoformat(), "pages": len(ps), "items": items}, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    print(f"awards_wiki: {rows} rows read, {sum(len(v) for v in items.values())} entries for {len(items)} artists")


if __name__ == "__main__":
    main()
