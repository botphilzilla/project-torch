"""Full year-by-year history of every Christian / gospel award category: ALL winners and nominees, on TORCH or not.

The artist profiles (awards.py) only keep entries for artists on TORCH, so the award pages (#award-<show>) had empty
years whenever nobody on TORCH was nominated. This reads each show's Christian/gospel category pages on Wikipedia and
keeps every name, so each award page can show the whole year: winner first, then every nominee.

Sources (Philip, Dec 21: "make sure we have all the data, every year"):
- Wikipedia category pages (Billboard, BET, Soul Train, AMA, Juno, Latin GRAMMY, GRAMMY gospel/Christian): tables
- Wikipedia ceremony pages (GMA Dove Awards, Headies, SAMA, Covenant Awards): only the gospel / Christian categories
- data/award_history.csv: hand-researched years Wikipedia doesn't list (Stellar, K-LOVE Fan Awards, MOBO, Rapzilla
  Readers' Choice, Jesus Freak Hideout and other media awards). Columns: show,year,category,name,result,work,source
  A show-year in the CSV replaces the scraped rows for that show-year (it is the checked one).
Output: data/award_history.json, read by awards.py. Refreshed weekly (AWARD_HISTORY=1 forces).
Pages are read with index.php?action=render (the API's parse endpoint rate-limits shared IPs).
"""
import csv, html, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "data/award_history.json"
HAND = ROOT / "data/award_history.csv"
UA = {"User-Agent": "TorchChartsBot/1.0 (https://torchcharts.com; award lists)"}
REFRESH_DAYS = 6
YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
CACHE_DIR = os.environ.get("HIST_CACHE")  # dev only: keep fetched pages on disk

GRAMMY = """Best Contemporary Christian Music Album|Best Contemporary Christian Music Performance/Song|Best Contemporary Christian Music Song
Best Contemporary R&B Gospel Album|Best Gospel/Contemporary Christian Music Performance|Best Gospel Album|Best Gospel Choir or Chorus Album
Best Gospel Performance, Contemporary|Best Gospel Performance, Traditional|Best Gospel Performance/Song|Best Gospel Song
Best Gospel Vocal Performance, Female|Best Gospel Vocal Performance, Male|Best Gospel Vocal Performance by a Duo or Group, Choir or Chorus
Best Inspirational Performance|Best Pop/Contemporary Gospel Album|Best Rock Gospel Album|Best Roots Gospel Album|Best Soul Gospel Performance
Best Soul Gospel Performance, Contemporary|Best Soul Gospel Performance, Female|Best Soul Gospel Performance, Male
Best Soul Gospel Performance, Male or Female|Best Soul Gospel Performance, Traditional
Best Soul Gospel Performance by a Duo or Group, Choir or Chorus|Best Southern, Country or Bluegrass Gospel Album|Best Traditional Gospel Album"""

# (show, Wikipedia title, mode, category filter). mode "table" = a category page; "ceremony" = a whole show's page.
PAGES = [("GRAMMY", "Grammy Award for " + c, "table", None) for c in re.split(r"\||\n", GRAMMY)]
PAGES += [("Billboard Music Award", "Billboard Music Award for Top " + c, "table", None)
          for c in ("Christian Artist", "Christian Song", "Christian Album", "Gospel Artist", "Gospel Song", "Gospel Album")]
PAGES += [
    ("BET Award", "BET Award for Dr. Bobby Jones Best Gospel/Inspirational Award", "table", None),
    ("Soul Train Award", "Soul Train Music Award for Best Gospel/Inspirational Song", "table", None),
    ("Soul Train Award", "Soul Train Music Award for Best Gospel Album", "table", None),
    ("Soul Train Award", "Soul Train Music Award for Best Gospel Album – Group or Band", "table", None),
    ("Soul Train Award", "Soul Train Music Award for Best Gospel Album – Solo", "table", None),
    ("American Music Award", "American Music Award for Favorite Contemporary Inspirational Artist", "table", None),
    ("Juno Award", "Juno Award for Contemporary Christian/Gospel Album of the Year", "table", None),
    ("Latin GRAMMY", "Latin Grammy Award for Best Christian Album (Spanish Language)", "table", None),
    ("Latin GRAMMY", "Latin Grammy Award for Best Christian Album (Portuguese Language)", "table", None),
]
ORD = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
PAGES += [("Dove Award", f"{ORD(n)} GMA Dove Awards", "ceremony", None) for n in range(1, 58)]
GOSPEL_CAT = re.compile(r"gospel|christian (?:album|music|song|performance|artist|rock|pop|rap)|contemporary christian|cristian[oa]|inspiration|worship|praise|religious|sacred|spiritual album", re.I)
PAGES += [("The Headies", f"The Headies {y}", "ceremony", GOSPEL_CAT) for y in range(2006, 2027)]
PAGES += [("The Headies", f"{ORD(n)} Headies Awards", "ceremony", GOSPEL_CAT) for n in range(2, 20)]
PAGES += [("SAMA", f"{ORD(n)} South African Music Awards", "ceremony", GOSPEL_CAT) for n in range(1, 33)]
PAGES += [("SAMA", f"{ORD(n)} Annual South African Music Awards", "ceremony", GOSPEL_CAT) for n in range(30, 34)]
PAGES += [("American Music Award", f"American Music Awards of {y}", "ceremony", GOSPEL_CAT) for y in range(2021, 2027)]
PAGES += [("Billboard Music Award", f"{y} Billboard Music Awards", "ceremony", GOSPEL_CAT) for y in range(2022, 2027)]
PAGES += [("BET Award", f"BET Awards {y}", "ceremony", GOSPEL_CAT) for y in range(2001, 2027)]
PAGES += [("Soul Train Award", f"{y} Soul Train Music Awards", "ceremony", GOSPEL_CAT) for y in range(2009, 2027)]
PAGES += [("Juno Award", f"Juno Awards of {y}", "ceremony", GOSPEL_CAT) for y in range(2022, 2027)]
PAGES += [("Latin GRAMMY", f"{ORD(n)} Annual Latin Grammy Awards", "ceremony", GOSPEL_CAT) for n in range(1, 28)]
# Whole ceremonies too, so a Christian act nominated in an open category (Best Rap Album, Top Christian... or Best New Artist)
# shows with everyone it was up against and who won. Rows outside GOSPEL_CAT are flagged "x"; awards.py keeps those
# categories only when a TORCH artist is in them (Philip, Dec 21).
PAGES += [("GRAMMY", f"{ORD(n)} Annual Grammy Awards", "ceremony", GOSPEL_CAT) for n in range(1, 70)]
PAGES += [("American Music Award", f"American Music Awards of {y}", "ceremony", GOSPEL_CAT) for y in range(1974, 2021)]
PAGES += [("Billboard Music Award", f"{y} Billboard Music Awards", "ceremony", GOSPEL_CAT) for y in range(1990, 2022)]
PAGES += [("Juno Award", f"Juno Awards of {y}", "ceremony", GOSPEL_CAT) for y in range(1971, 2022)]
PAGES += [("MOBO Award", "MOBO Award for Best Gospel Act", "table", None)]
PAGES += [("Dove Award", t, "table", None) for t in ("Dove Award for New Artist of the Year", "Dove Award for Pop/Contemporary Album of the Year",
          "Dove Award for Song of the Year", "Dove Award for Songwriter of the Year", "Dove Award for Worship Album of the Year",
          "GMA Dove Award for Vocalist of the Year")]
PAGES += [("Gospel Music Hall of Fame", "Gospel Music Hall of Fame", "hof", None)]
PAGES += [("GMA Canada Covenant Award", "Covenant Awards", "ceremony", None)]
PAGES += [("Stellar Award", f"{ORD(n)} Annual Stellar Awards", "ceremony", None) for n in range(1, 42)]
PAGES += [("Stellar Award", f"{ORD(n)} Stellar Awards", "ceremony", None) for n in range(1, 42)]
PAGES += [("K-LOVE Fan Award", f"{y} K-Love Fan Awards", "ceremony", None) for y in range(2013, 2027)]


def fetch(title, tries=4):
    if CACHE_DIR:
        p = Path(CACHE_DIR) / (re.sub(r"[^\w.-]", "_", title) + ".html")
        if p.exists():
            return p.read_text(encoding="utf-8")
    url = "https://en.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"title": title, "action": "render"})
    for a in range(tries):
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf-8")
            time.sleep(0.7)
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                h = ""
                break
            print("  wiki", e.code, title, "retry", a + 1)
            time.sleep(int(e.headers.get("Retry-After") or 0) or 8 * (a + 1))
        except Exception as e:
            print("  wiki retry", a + 1, title, str(e)[:80])
            time.sleep(5 * (a + 1))
    else:
        return None
    if CACHE_DIR:
        Path(CACHE_DIR).mkdir(parents=True, exist_ok=True)
        p.write_text(h, encoding="utf-8")
    return h


def normalize(h):
    """action=render HTML -> the API parse HTML awards_wiki's parser expects (bare <li>, <p>, <b>, /wiki/ links)."""
    h = re.sub(r"\s(?:id|about|typeof|rel|data-mw|data-mw-[\w-]+|aria-labelledby)=(?:\"[^\"]*\"|'[^']*')", "", h)
    return h.replace('href="https://en.wikipedia.org/wiki/', 'href="/wiki/')


def text(h):
    h = re.sub(r"<sup[^>]*>.*?</sup>|<style[^>]*>.*?</style>", "", h or "", flags=re.S)
    h = re.sub(r"<br\s*/?>", ", ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).replace(" ,", ",").strip()


LINK = re.compile(r'<a [^>]*href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"[^>]*>(.*?)</a>', re.S)


def links(h):
    out = [(urllib.parse.unquote(html.unescape(t)).replace("_", " "), text(x)) for t, x in LINK.findall(h or "")]
    return [(t, x) for t, x in out if ":" not in t]


class Tables(HTMLParser):
    """Every wikitable as a grid of cell HTML, with rowspan/colspan expanded. Nested tables stay inside their cell."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tables, self.depth, self.cur, self.row, self.cell, self.buf = [], 0, None, None, None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        raw = self.get_starttag_text()
        if tag == "table":
            self.depth += 1
            if self.depth == 1:
                self.cur = {"cls": a.get("class") or "", "rows": []}
                return
        if self.depth == 1 and self.cell is None:
            if tag == "tr":
                self.row = {"style": a.get("style") or "", "cells": []}
                return
            if tag in ("td", "th") and self.row is not None:
                self.cell = {"tag": tag, "rs": int(re.sub(r"\D", "", a.get("rowspan") or "1") or 1),
                             "cs": int(re.sub(r"\D", "", a.get("colspan") or "1") or 1), "style": a.get("style") or ""}
                self.buf = []
                return
        if self.cell is not None:
            self.buf.append(raw)

    def handle_endtag(self, tag):
        if tag == "table":
            if self.depth == 1 and self.cur is not None:
                self.close_cell()
                self.close_row()
                self.tables.append(self.cur)
                self.cur = None
            self.depth -= 1
            if self.cell is not None and self.depth >= 1:
                self.buf.append("</table>")
            return
        if self.depth == 1:
            if tag in ("td", "th") and self.cell is not None:
                self.close_cell()
                return
            if tag == "tr":
                self.close_cell()
                self.close_row()
                return
        if self.cell is not None:
            self.buf.append(f"</{tag}>")

    def handle_data(self, d):
        if self.cell is not None:
            self.buf.append(d)

    def handle_entityref(self, n):
        if self.cell is not None:
            self.buf.append(f"&{n};")

    def handle_charref(self, n):
        if self.cell is not None:
            self.buf.append(f"&#{n};")

    def close_cell(self):
        if self.cell is not None and self.row is not None:
            self.cell["h"] = "".join(self.buf)
            self.row["cells"].append(self.cell)
        self.cell = None

    def close_row(self):
        if self.row is not None and self.cur is not None and self.row["cells"]:
            self.cur["rows"].append(self.row)
        self.row = None


def grids(h):
    p = Tables()
    p.feed(h)
    out = []
    for tb in p.tables:
        if "wikitable" not in tb["cls"]:
            continue
        grid, carry = [], {}
        for r in tb["rows"]:
            line, col, cells = [], 0, list(r["cells"])
            while cells or col in carry:
                if col in carry:
                    c, left = carry[col]
                    line.append(dict(c, carried=True))
                    carry[col] = (c, left - 1)
                    if left - 1 <= 0:
                        del carry[col]
                    col += 1
                    continue
                c = cells.pop(0)
                c = dict(c, rowstyle=r["style"])
                for _ in range(c["cs"]):
                    line.append(c)
                    if c["rs"] > 1:
                        carry[col] = (c, c["rs"] - 1)
                    col += 1
            grid.append(line)
        out.append(grid)
    return out


WIN = re.compile(r"background:\s*#?(?:FAEB86|B0C4DE|gold|ffd700|ccffcc|ADD8E6|FFFF99|98FB98)|‡|double-dagger", re.I)


def won(c):
    return bool(WIN.search(c.get("style", "") + c.get("rowstyle", "")) or re.match(r"\s*(?:<span[^>]*>\s*)*<b[ >]", c["h"]) or "‡" in c["h"])


def work_of(h):
    t = text(h)
    m = re.search(r'[“"]([^”"]{2,140})[”"]', t)
    if m:
        return m.group(1).strip()
    m = re.search(r"<i[ >](.*?)</i>", h or "", re.S)
    return text(m.group(1)) if m else ""


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def ceremony_year(title, h):
    m = re.match(r"(\d+)(?:st|nd|rd|th) GMA Dove Awards", title)
    if m and int(m.group(1)) >= 44:  # 44th = 2013, one a year since (the 45th page's infobox otherwise reads as 1969)
        return 1969 + int(m.group(1))
    m = re.match(r"(\d+)(?:st|nd|rd|th) Annual Grammy Awards", title)
    if m:  # 1st GRAMMYs = 1959
        return 1958 + int(m.group(1))
    m = re.match(r"(\d+)(?:st|nd|rd|th) Annual Latin Grammy Awards", title)
    if m:  # 1st Latin GRAMMYs = 2000
        return 1999 + int(m.group(1))
    m = YEAR.search(title)
    if m:
        return int(m.group(1))
    m = re.search(r">\s*Date\s*</th>\s*<td[^>]*>(.*?)</td>", h, re.S)
    m = YEAR.search(text(m.group(1))) if m else YEAR.search(text(h[:6000]))
    return int(m.group(1)) if m else None


def clean_name(n):
    n = re.sub(r"\[[^\]]*\]|[‡†*§¶]", "", n)
    n = re.sub(r"\s*\((?:feat|featuring|with)\.?[^)]*\)", "", n, flags=re.I)
    return re.sub(r"\s+", " ", n).strip(" ,;:–-—·*")


def split_item(h):
    """A nominee list item: 'Artist – Work', 'Artist, Work', '"Work" – Artist' or '<i>Work</i> – Artist'."""
    t = text(h)
    w = work_of(h)
    rest = t
    if w:
        rest = re.sub(r'[“"]?' + re.escape(w) + r'[”"]?', "|", t, count=1)
    parts = [p for p in re.split(r"\s[–—-]\s|\||,\s(?=[“\"]|$)", rest) if clean_name(p)]
    name = clean_name(parts[0]) if parts else ""
    if w and not parts:
        name = ""
    lk = [l for l in links(h) if not (w and l[1] == w)]
    t0 = next((x for x in lk if clean_name(x[1]) and clean_name(x[1]) in name), lk[0] if lk else ("", ""))
    return name, w, t0[0]


ROLE_COLS = {"year": r"^(year|ceremony|award year|edition)", "name": r"artist|winner|recipient|performer|nominee|honoree|act|inductee|writer|songwriter",
             "work": r"song|album|work|title|single|record|video", "noms": r"^nominees?$|other nominees|nominated"}


def parse_table_page(h, cat):
    out = []
    for g in grids(h):
        if len(g) < 2:
            continue
        head = [text(c["h"]).lower() for c in g[0]]
        if not any(re.search(ROLE_COLS["year"], x) for x in head):
            continue
        role = {}
        for i, x in enumerate(head):
            for k, rx in ROLE_COLS.items():
                if k not in role and re.search(rx, x) and not (k == "name" and re.search(ROLE_COLS["noms"], x) and "noms" not in role and "winner" not in x):
                    role[k] = i
                    break
        if "noms" not in role:
            for i, x in enumerate(head):
                if re.search(ROLE_COLS["noms"], x):
                    role["noms"] = i
        if "name" not in role:
            # One column per category ('Male Vocalist of the Year' | 'Female Vocalist of the Year'), winners only
            cols = [i for i, x in enumerate(head) if re.search(r"of the year|artist|vocalist", x)]
            yr = None
            for line in g[1:]:
                m = YEAR.search(text(line[0]["h"])) if line else None
                yr = int(m.group(1)) if m else yr
                for i in cols:
                    if i < len(line) and not line[i].get("carried") and yr:
                        n = clean_name(text(line[i]["h"]))
                        lk = links(line[i]["h"])
                        if n and len(n) < 100:
                            out.append({"y": yr, "c": text(g[0][i]["h"]).replace(", ", " "), "n": n, "t": lk[0][0] if lk else "", "r": "win", "w": ""})
            continue
        yr = None
        for line in g[1:]:
            if not line:
                continue
            yc = line[role.get("year", 0)] if role.get("year", 0) < len(line) else None
            m = YEAR.search(text(yc["h"])) if yc else None
            if m:
                yr = int(m.group(1))
            if role["name"] >= len(line) or not yr:
                continue
            nc = line[role["name"]]
            if nc is yc:
                continue
            wc = line[role["work"]] if "work" in role and role["work"] < len(line) else None
            nm = clean_name(text(nc["h"]))
            if nm and not nc.get("carried"):
                lk = links(nc["h"])
                w = clean_name(text(wc["h"])).strip('"“” ') if wc and wc is not nc and not wc.get("carried") else ""
                w = "" if re.fullmatch(r"n/?a|—|–|-|tba|tbd", w, re.I) else w
                out.append({"y": yr, "c": cat, "n": nm, "t": lk[0][0] if lk else "", "w": w,
                            "r": "win" if ("noms" in role or won(nc) or (wc is not None and won(wc))) else "nom"})
            if "noms" in role and role["noms"] < len(line) and not line[role["noms"]].get("carried"):
                lis = re.findall(r"<li[^>]*>(.*?)</li>", line[role["noms"]]["h"], re.S) or re.split(r"<br\s*/?>", line[role["noms"]]["h"])
                for li in lis:
                    n, w, t = split_item(li)
                    if n and len(n) < 120:
                        out.append({"y": yr, "c": cat, "n": n, "t": t, "r": "nom", "w": w})
    # A name in the winner column with no highlight on a page that marks winners another way: if a year has no win
    # at all on a one-row-per-nominee table, the first row of that year is the winner (Wikipedia lists it first).
    by = {}
    for e in out:
        by.setdefault(e["y"], []).append(e)
    for y, es in by.items():
        if not any(e["r"] == "win" for e in es) and y < date.today().year:
            es[0]["r"] = "win"
    return out


JUNK_CAT = r"(?:albums?|artists?|songs?|videos?|general|miscellaneous|musicals|special|other|performers?|presenters?|country & bluegrass|gospel \(soul/black\)|inspirational|praise & worship|rap/hip hop & urban|rock|hosted by|southern gospel|hosts?)"


def parse_ceremony_page(h, year, catrx):
    """Ceremony pages: reuse awards_wiki's list parser (category headings, bold winners), plus category tables."""
    import awards_wiki as aw
    out = []
    for e in aw.parse_ceremony(h, year):
        if e.get("ro") or not e.get("x"):
            continue
        c = re.sub(r"\s+", " ", e["c"]).strip(" :")
        if re.search(r"categories$|^categories", c, re.I) or re.fullmatch(JUNK_CAT, c, re.I):
            continue
        row = {"y": e["y"], "c": c, "n": clean_name(e["x"]), "t": e.get("t", ""), "r": e["r"], "w": e.get("w", "")}
        if catrx and not catrx.search(c):
            row["x"] = 1  # open (non-gospel) category: kept only if a TORCH artist is in it
        out.append(row)
    return out


def parse_covenant(h):
    """Covenant Awards page: one h2/h3 per year ('GMA Canada 2009 Covenant Award Winners'), winners listed under it."""
    out = []
    for sec in re.split(r"(?=<h[23][^>]*>)", h):
        m = re.match(r"<h[23][^>]*>(.*?)</h[23]>", sec, re.S)
        if not m:
            continue
        y = YEAR.search(text(m.group(1)))
        if not y or "covenant" not in text(m.group(1)).lower():
            continue
        y = int(y.group(1))
        for li in re.findall(r"<li[^>]*>(.*?)</li>", sec, re.S):
            t = text(li)
            mm = re.match(r"(.{3,90}?)\s*[:–—-]\s+(.+)$", t)
            if not mm:
                continue
            cat, rest = mm.group(1).strip(), mm.group(2).strip()
            rest = re.split(r"\.\s+(?=[A-Z][^.]*\bsongwriters?\b)|\s+\((?:written|songwriters?)\b", rest)[0]
            parts = re.split(r"\s[–—]\s|\s-\s", rest, 1)
            if len(parts) == 2:  # 'Work – Artist' (album/song categories)
                w, nm = parts[0].strip(' "“”'), parts[1]
            else:
                w, nm = "", parts[0]
            nm = clean_name(re.split(r"\s+(?:feat\.?|featuring)\s", nm)[0])
            lk = [l for l in links(li) if norm(l[1]) == norm(nm)] or links(li)
            if nm:
                out.append({"y": y, "c": cat, "n": nm[:100], "t": lk[0][0] if lk else "", "r": "win", "w": w})
    return out


def scrape():
    rows, seen_pages, sigs = {}, 0, set()
    for show, title, mode, catrx in PAGES:
        h = fetch(title)
        if not h:
            continue
        sig = hash(h[:20000])
        if sig in sigs:  # a missing ceremony page redirects to the show's main page
            continue
        sigs.add(sig)
        seen_pages += 1
        h = normalize(h)
        h = re.split(r'<h2[^>]*>\s*(?:<span[^>]*>)?\s*(?:References|See also|External links|Notes|Footnotes)\b', h)[0]
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        if mode == "table":
            cat = re.sub(r"^.*? (?:Award|Awards) for ", "", title)
            es = parse_table_page(h, cat)
        elif mode == "hof":
            es = []
            for i, g in enumerate(grids(h)[:2]):
                for line in g[1:]:
                    m = YEAR.search(text(line[0]["h"])) if line else None
                    if m and len(line) > 1:
                        lk = links(line[1]["h"])
                        es.append({"y": int(m.group(1)), "c": "Inducted" + (" (group)" if i else ""), "n": clean_name(text(line[1]["h"])),
                                   "t": lk[0][0] if lk else "", "r": "win", "w": ""})
        elif show == "GMA Canada Covenant Award":
            es = parse_covenant(h)
        else:
            es = parse_ceremony_page(h, ceremony_year(title, h), catrx)
            if show in ("GRAMMY", "Latin GRAMMY"):  # their gospel/Christian categories come from the category pages
                es = [e for e in es if e.get("x")]
        n = 0
        for e in es:
            if not e["y"] or len(norm(e["n"])) < 2 or re.fullmatch(r"(?i)n/?a|tba|tbd|none|various( artists)?|winner|nominees?", e["n"].strip()):
                continue
            tt = re.sub(r"\s*\([^)]*\)$", "", e.get("t") or "")
            if tt and len(e["n"].split()) == 1 and norm(e["n"]) != norm(tt) and norm(e["n"]) in norm(tt):
                e["n"] = tt  # 'Bill' from 'Bill and Gloria Gaither' -> the linked page's name
            e["u"] = url
            k = (e["y"], e["c"].lower(), e["n"].lower(), e["w"].lower())
            cur = rows.setdefault(show, {})
            if k in cur:
                if e["r"] == "win":
                    cur[k]["r"] = "win"
                continue
            cur[k] = e
            n += 1
        print(f"  {show}: {title} -> {n}")
    print(f"award_history: {seen_pages} pages read")
    # The same award listed twice under two names (category page "Dr. Bobby Jones Best Gospel/Inspirational Award" and
    # ceremony page "Best Gospel Artist"): drop the ceremony-page copy when its names match a category-page list.
    for show, cur in rows.items():
        cats = {}
        for e in cur.values():
            cats.setdefault((e["y"], e["c"], e["u"]), set()).add(norm(e["n"]))
        drop = set()
        for (y, c, u), ns in cats.items():
            if "Award_for_" in u or (y, c, u) in drop:
                continue
            for (y2, c2, u2), ns2 in cats.items():
                if y2 == y and u2 != u and "Award_for_" in u2 and len(ns & ns2) >= max(2, 0.6 * len(ns)):
                    drop.add((y, c, u))
                    break
        for k in [k for k, e in cur.items() if (e["y"], e["c"], e["u"]) in drop]:
            del cur[k]
    return {s: sorted(v.values(), key=lambda e: (-e["y"], e["c"], e["r"] != "win")) for s, v in rows.items()}


def main():
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    age = (date.today() - datetime.strptime(old["updated"], "%Y-%m-%d").date()).days if old.get("updated") else 999
    if os.environ.get("AWARD_HISTORY") != "1" and age < REFRESH_DAYS:
        print(f"award_history: cache is {age} days old, skipping")
        return
    shows = scrape()
    if sum(len(v) for v in shows.values()) < 0.7 * sum(len(v) for v in old.get("shows", {}).values()):
        print("award_history: far fewer rows than last time, keeping the old file")
        return
    OUT.write_text(json.dumps({"updated": date.today().isoformat(), "shows": shows}, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    for s, v in sorted(shows.items()):
        ys = sorted({e["y"] for e in v})
        print(f"  {s}: {len(v)} rows, {len(ys)} years {ys[0]}-{ys[-1]}")


if __name__ == "__main__":
    main()
