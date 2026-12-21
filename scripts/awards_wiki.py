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


CREDIT = re.compile(r"\(?\b(writers?|producers?|songwriters?|arrangers?|publishers?|directors?|director & producer|engineers?|executive producers?)\b\)?\s*:?", re.I)
ROLE = {"writer": "writer", "songwriter": "writer", "producer": "producer", "executive producer": "producer"}
# h2 sections of a ceremony page that list winners/nominees (Performers, Presenters, Hosts etc. are skipped).
AWARD_H2 = re.compile(r"nomin|winner|award|recipient|categor|honou?r|result", re.I)
SKIP_H2 = re.compile(r"perform|present|host|multiple|most|ceremon|broadcast|televis|background|controvers|in memoriam|contents|announcement", re.I)
SUBHEAD = re.compile(r"^(winners?|nominees?|nominations?|nominee)( \(tied\))?$", re.I)


def credit_names(seg):
    """Names in a credits segment such as 'Jason Ingram, Paul Mabury and Lauren Daigle' (linked or not)."""
    t = text(seg)
    t = re.sub(r"\[[^\]]*\]", "", t)
    names = []
    for n in re.split(r",|\band\b|&|/|;", t):
        n = re.sub(r"\(.*?\)", "", n).strip(" .:-–\"'“”")
        if 2 < len(n) < 40 and not re.search(r"\d|music|publishing|records|ascap|bmi|sesac|songs\b|entertainment|team", n, re.I) and len(n.split()) <= 4:
            names.append(n)
    return names


def flatten_tables(h):
    """Tables that put two category headings in one row (<th>A</th><th>B</th>) and both lists in the next row
    (<td>listA</td><td>listB</td>): rewrite as heading, list, heading, list so each list gets its own category."""
    def fix(m):
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S)
        out, i = [], 0
        while i < len(rows):
            ths = re.findall(r"<th[^>]*>(.*?)</th>", rows[i], re.S)
            tds = re.findall(r"<td[^>]*>(.*?)</td>", rows[i + 1], re.S) if i + 1 < len(rows) else []
            if len(ths) >= 2 and len(tds) == len(ths) and not re.search(r"<td", rows[i]):
                for th, td in zip(ths, tds):
                    out.append(f"<p><b>{th}</b></p>{td}")
                i += 2
                continue
            out.append(rows[i])  # leave other rows as they are (wrapped so the cell regexes still see them)
            i += 1
        return "".join(x if x.startswith("<p><b>") else f"<table><tr>{x}</tr></table>" for x in out)
    return re.sub(r"<table[^>]*>.*?</table>", fix, h, flags=re.S)


def parse_ceremony(h, page_year):
    """Ceremony page: entries are list items under category headings (h3/h4, <dt>, <p><b>, bold table cells).
    Performer links come first in an item; '(writers) ...' / 'Writers: ...' / '(producers) ...' parts are credits."""
    h = flatten_tables(h)
    toks = re.finditer(r"<h2[^>]*>(.*?)</h2>|<h[34][^>]*>(.*?)</h[34]>|<dt>(.*?)</dt>|<th[^>]*>(.*?)</th>|<t[dh][^>]*>\s*(?:<div[^>]*>\s*)?<b>(.*?)</b>|<p>\s*<b>(.*?)</b>\s*</p>|<li>(.*?)(?=<li>|</li>|</ul>|</ol>)", h, re.S)
    has_award_h2 = bool(re.search(r"<h2[^>]*>(?:(?!</h2>).)*(?:nomin|winner|recipient|categor)", h, re.S | re.I))
    on = not has_award_h2
    cat, win_sec, last = "", False, None
    out = []
    for tok in toks:
        g = tok.groups()
        if g[0] is not None:
            t = text(g[0])
            on = bool(AWARD_H2.search(t)) and not SKIP_H2.search(t) if has_award_h2 else not SKIP_H2.search(t)
            cat, win_sec, last = "", False, None
            continue
        if not on:
            continue
        if g[6] is None:
            c = re.sub(r"\[edit\]", "", text(next(x for x in g[1:6] if x is not None))).strip(" :")
            if SUBHEAD.match(c):
                win_sec = c.lower().startswith("winner")
            elif 3 < len(c) < 120:
                cat, win_sec, last = c, False, None
            continue
        li = g[6]
        t = text(li)
        if not t or not cat:
            continue
        bold = win_sec or won(li)
        cat_role = "producer" if re.search(r"producer of the year", cat, re.I) else "writer" if re.search(r"songwriter of the year", cat, re.I) else ""
        nm_ = CREDIT.match(t)
        if nm_ and last:  # a nested credits line under the previous item
            role = ROLE.get(nm_.group(1).lower().rstrip("s"), ROLE.get(nm_.group(1).lower(), ""))
            if role:
                for n in credit_names(re.split(r"\(publishers?\)", t[nm_.end():])[0]):
                    out.append({"t": "", "x": n, "c": cat, "y": page_year, "r": "win" if (bold or last["r"] == "win") else "nom", "w": last["w"], "ro": role, "by": last["x"]})
            continue
        m = re.search(r"\((?:writers?|producers?|songwriters?|arrangers?|publishers?|directors?)\b", li, re.I)
        head, creds = (li[:m.start()], li[m.start():]) if m else (li, "")
        work = work_of(head)
        perf = None
        for lt, lx in links(head):
            if work and norm(lx) == norm(work) or "/" in lt and lt.startswith("File:"):
                continue
            if re.search(r"\b(album|song|EP|soundtrack)\)$", lt):
                continue
            e = {"t": lt, "x": lx, "c": cat, "y": page_year, "r": "win" if bold else "nom", "w": work, "ro": cat_role}
            out.append(e)
            perf = perf or e
        if not perf:
            # unlinked performer: 'Title – Name, Label' or a bare name
            rest = re.split(r"\s[–-]\s", text(head), 1)
            nm = (rest[1] if len(rest) > 1 else ("" if work else rest[0])).split(",")[0].strip()
            if 2 < len(nm) < 40:
                perf = {"t": "", "x": nm, "c": cat, "y": page_year, "r": "win" if bold else "nom", "w": work, "ro": cat_role}
                out.append(perf)
        last = perf or {"x": "", "r": "win" if bold else "nom", "w": work}
        # inline credits: '(writers) A, B, (producers) C'
        for cm in re.finditer(r"\((writers?|producers?|songwriters?)\)\s*(.*?)(?=\(\w+\)|$)", creds, re.S | re.I):
            role = ROLE[cm.group(1).lower().rstrip("s")]
            for n in credit_names(cm.group(2)):
                out.append({"t": "", "x": n, "c": cat, "y": page_year, "r": last["r"], "w": work, "ro": role, "by": last["x"]})
    return out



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
        out = parse_ceremony(h, page_year)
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


# Categories whose linked names are not recording artists (designers, film makers, choirs' arrangers...).
NOT_ARTIST = re.compile(r"packaging|film|musical|choral|songwriter|producer|director|engineer|art direction|video|book|youth|children|special event|televis|broadcast|radio|lifetime|hall of fame", re.I)
CRED_OUT = ROOT / "data/award_credits.json"
CAND_OUT = ROOT / "data/award_candidates.csv"


def write_credits(credits):
    """Producers and songwriters credited on Christian award nominations (used by producers.py)."""
    out = {}
    for n, es in credits.items():
        seen, keep = set(), []
        for e in sorted(es, key=lambda e: (-(e["y"] or 0), e["r"] != "win")):
            key = (e["s"], e["y"], norm(e["c"]), norm(e["w"]), e["ro"])
            if key in seen or not e["y"]:
                continue
            seen.add(key)
            keep.append(e)
        if keep:
            out[n] = keep
    CRED_OUT.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    print(f"awards_wiki: {len(out)} producers/songwriters with award credits")


GENRE_OF = [(r"rap|hip hop", "Hip-Hop", ""), (r"rock|metal|hard music|alternative", "Rock & Metal", ""), (r"southern gospel", "Country & Roots", "Southern Gospel"),
            (r"bluegrass", "Country & Roots", "Bluegrass"), (r"country", "Country & Roots", "Christian Country"), (r"gospel|urban", "Gospel", ""),
            (r"worship|praise", "Praise & Worship", ""), (r"spanish|latin", "Latin", ""), (r"inspirational", "CCM / Pop", "Inspirational / AC")]


CHRISTIAN_MUSIC = re.compile(r"(christian|gospel|worship|ccm|praise)[^,]*(music|musician|singer|band|group|rapper|hip hop|artist|songwriter|choir|vocal|quartet|ensemble|duo|performers|record label artists)|(christian|gospel) (music|rock|metal|hip hop|pop) |^(Christian|Gospel|Southern gospel|Urban contemporary gospel|Contemporary Christian music) .*(musicians|singers|groups|bands|performers)", re.I)
MUSICIAN = re.compile(r"musicians|singers|bands|groups|rappers|performers|choirs|quartets|duos|vocalists|pianists|guitarists|songwriters", re.I)
NOT_ACT = re.compile(r"record labels|songs|singles|albums|churches|megachurches|organizations|companies", re.I)
NOT_MUSIC = re.compile(r"pastors|televangelist|evangelists|preachers|authors|writers\b|films|television series|companies|streaming|baseball|sports|actors", re.I)


def write_candidates(unmatched, have, credited=frozenset()):
    """Artists on the award lists who aren't on TORCH yet; discover.py checks them for an official channel.
    Kept only with a win or 2+ nominations, and a name specific enough to match a channel safely."""
    sp = ROOT / "data/discover_skip.txt"
    skip = {norm(l) for l in sp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if sp.exists() else set()
    rows = []
    for t, u in unmatched.items():
        n = re.sub(r"\s+", " ", html.unescape(u["n"])).strip()
        k = norm(n)
        if not k or k in have or norm(t) in have or k in skip or k in credited:  # producers/songwriters go to Producers
            continue
        wins = sum(1 for e in u["e"] if e[3] == "win")
        if not wins and len(u["e"]) < 2:
            continue
        if len(k) < 6 and " " not in n:  # one short word ("Red", "Selah"): too easy to match the wrong channel
            continue
        cats = " ".join(e[2] for e in u["e"])
        genre, sub = next(((g, sg) for rx, g, sg in GENRE_OF if re.search(rx, cats, re.I)), ("CCM / Pop", ""))
        shows = sorted({e[0] for e in u["e"]})
        last = max(e[1] for e in u["e"])
        rows.append({"name": n, "wiki": t, "genre": genre, "subgenre": sub, "shows": "|".join(shows), "noms": len(u["e"]), "wins": wins, "last": last})
    # Only Christian / gospel music acts: their Wikipedia page must sit in a Christian or gospel music category.
    # (GRAMMY gospel and Dove lists also name crossover pop/country stars, pastors, films and TV shows.)
    cats = {}
    titles = [r["wiki"] for r in rows]
    for i in range(0, len(titles), 40):
        j = api({"action": "query", "prop": "categories", "titles": "|".join(titles[i:i + 40]), "cllimit": "max", "clshow": "!hidden", "redirects": "1"}) or {}
        q = j.get("query", {})
        back = {x["to"]: x["from"] for x in q.get("redirects", []) + q.get("normalized", [])}
        for pg in q.get("pages", []):
            t = back.get(pg.get("title"), pg.get("title"))
            cats[t] = [c["title"][9:] for c in pg.get("categories", [])]
    keep = []
    for r in rows:
        cs = cats.get(r["wiki"], [])
        music = [c for c in cs if CHRISTIAN_MUSIC.search(c)]
        acts = [c for c in music if MUSICIAN.search(c) and not NOT_ACT.search(c)]
        if acts and not any(NOT_ACT.search(c) for c in cs):
            r["why"] = acts[0]
            keep.append(r)
    print(f"awards_wiki: {len(keep)} of {len(rows)} award-list names are in a Christian/gospel music category")
    rows = keep
    rows.sort(key=lambda r: (-r["last"], -r["wins"], -r["noms"]))
    with open(CAND_OUT, "w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["name", "wiki", "genre", "subgenre", "shows", "noms", "wins", "last", "why"])
        wr.writeheader()
        wr.writerows(rows)
    print(f"awards_wiki: {len(rows)} award-list artists not on TORCH yet (data/award_candidates.csv)")


def dump(titles):
    """Debug: print the raw markup the li parser sees on some pages (AWARDS_DUMP="Title|Title")."""
    for title in titles:
        j = api({"action": "parse", "page": title, "prop": "text", "redirects": "1"})
        h = (j or {}).get("parse", {}).get("text", "")
        print("=" * 30, title, len(h))
        if os.environ.get("AWARDS_DUMP_RAW"):
            for tok in re.finditer(r"<h[234][^>]*>.*?</h[234]>|<th[^>]*>.*?</th>|<td[^>]*>.{0,300}|<p>.{0,200}|<li>.{0,200}", h, re.S):
                print(re.sub(r"\s+", " ", tok.group(0))[:300])
        for e in parse_page("Dove Award", title, "li"):
            print(json.dumps({k: e.get(k) for k in ("x", "t", "c", "y", "r", "w", "ro", "by")}, ensure_ascii=False))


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
        if norm(a["artist"]):  # non-Latin names normalize to "" and used to catch every unmatched award entry
            by_name[norm(a["artist"])].append(a["key"])
    wd = json.loads((ROOT / "data/awards_wd.json").read_text(encoding="utf-8")) if (ROOT / "data/awards_wd.json").exists() else {}
    by_title = {urllib.parse.unquote(u.rsplit("/", 1)[-1]).replace("_", " "): k for k, u in (wd.get("wiki") or {}).items()}
    ps = pages()
    print(f"awards_wiki: {len(ps)} award pages")
    items = defaultdict(list)
    seen = set()
    rows = 0
    credits = defaultdict(list)   # producer / songwriter name -> award credits
    unmatched = {}                # performer not on TORCH -> award entries (discovery candidates)
    for show, title, mode in ps:
        for e in parse_page(show, title, mode):
            rows += 1
            if e.get("ro"):
                n = re.sub(r"\s+", " ", html.unescape(e["x"])).strip()
                if n:
                    credits[n].append({"s": e["s"], "c": re.sub(r"\s+", " ", e["c"]).strip(" :"), "y": e["y"], "r": e["r"], "w": e["w"][:120], "ro": e["ro"], "by": e.get("by", ""), "u": e["u"]})
                continue
            k = by_title.get(e["t"])
            if not k:
                ks = by_name.get(norm(e["t"])) or by_name.get(norm(e["x"]))
                k = ks[0] if ks and len(ks) == 1 else None
            if not k and e["y"] and e["t"] and not NOT_ARTIST.search(e["c"]):
                u = unmatched.setdefault(e["t"], {"n": e["x"], "t": e["t"], "e": []})
                u["e"].append((e["s"], e["y"], e["c"], e["r"]))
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
    write_credits(credits)
    write_candidates(unmatched, set(by_name), {norm(n) for n in credits})
    OUT.write_text(json.dumps({"updated": date.today().isoformat(), "pages": len(ps), "items": items}, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    print(f"awards_wiki: {rows} rows read, {sum(len(v) for v in items.values())} entries for {len(items)} artists")


if __name__ == "__main__":
    main()
