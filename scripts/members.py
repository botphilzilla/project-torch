"""Who is in which group (Philip, Dec 22): members on group profiles, groups on solo artists' profiles.

Sources, best first; each member is kept once, with the years and the "past member" flag when known:
  1. data/group_members.csv (group,member,member_key,from,to,past,note) hand list. member "-" = ignore every
     automatic source for that group; past "x" = this person is NOT a member (drops a wrong automatic entry).
     member_key links a member to a TORCH profile, "-" = never link.
  2. The group's English Wikipedia infobox (current_members / past_members).
  3. Wikidata: has part (P527) on the group, member of (P463) on the person. CC0.
  4. MusicBrainz "member of band" (data/mb.json). CC0.
  5. Discogs artist members. CC0. Only for groups the first four know nothing about.
A member is linked to a TORCH profile only when it is surely the same person: hand key, same Wikidata item or
Wikipedia page, or the same full name (two words or more) on a profile that isn't a group itself.
  -> data/members.json {"t", "g": {group: [{n, k?, f?, t?, e?}]}, "dc": {discogs id: [date, [[name, active]]]}}
Run weekly by enrich.yml. "--no-discogs" skips Discogs.
"""
import csv
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import discogs  # noqa: E402
import wiki  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/members.json"
HAND = ROOT / "data/group_members.csv"
SECONDS = int(os.environ.get("MEMBERS_SECONDS", "900"))
NOT_NAMES = {"see below", "various", "none", "others", "see members", "see list", "members", "former members", "current members",
             "see members section", "see full list", "see band members", "n/a", "unknown", "more", "list"}


def fold(s):
    s = unicodedata.normalize("NFKD", re.sub(r"\s*\([^)]*\)", "", s or "")).casefold()
    return re.sub(r"[^a-z0-9]", "", s) or re.sub(r"[\W_]", "", s)  # names in Cyrillic, Japanese... keep their own letters


def clean(s):
    s = re.sub(r"\s*\((?:[^()]*)\)\s*$", "", s or "")
    s = re.sub(r"\s*\((?:[^()]*)\)\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip(" .,;*•·:-–—'\"") if not re.search(r"(?:Jr|Sr|\b[A-Z])\.$", s or "") else re.sub(r"\s+", " ", s).strip(" ,;*•·:-–—'\"").strip()


# ---------- Wikipedia infobox ----------
def field(text, name):
    """The raw value of an infobox field, with nested {{ }} and [[ ]] kept whole."""
    m = re.search(r"\|\s*" + name + r"\s*=", text, re.I)
    if not m:
        return ""
    i, dep, out = m.end(), 0, []
    while i < len(text):
        two = text[i:i + 2]
        if two in ("{{", "[["):
            dep += 1
            out.append(two)
            i += 2
            continue
        if two in ("}}", "]]"):
            if dep == 0:
                break
            dep -= 1
            out.append(two)
            i += 2
            continue
        if text[i] == "|" and dep == 0:
            break
        out.append(text[i])
        i += 1
    return "".join(out)


def names_of(raw):
    """Infobox list -> [(shown name, linked Wikipedia page or '')]."""
    raw = re.sub(r"<!--.*?-->|<ref[^>/]*/>|<ref.*?</ref>", "", raw, flags=re.S)
    raw = re.sub(r"&nbsp;?|&#160;", " ", raw)
    for _ in range(4):  # citations, with templates inside them
        raw = re.sub(r"\{\{\s*(?:cite|citation)\b(?:[^{}]|\{\{[^{}]*\}\})*\}\}", "", raw, flags=re.I)
    raw = re.sub(r"\{\{\s*(?:nowrap|nobr|small|smaller)\s*\|([^{}]*)\}\}", r"\1", raw, flags=re.I)
    raw = re.sub(r"\{\{\s*(?:efn|refn|sfn|cite|cn|citation needed|clear)\b[^{}]*\}\}|\{\{\s*(?:end ?|start ?)?(?:plainlist|flatlist)(?:\s*/?end)?\s*\}\}", "\n", raw, flags=re.I)
    raw = re.sub(r"\{\{\s*(?:plainlist|flatlist|hlist|ubl|unbulleted list|plain list|flat list|cslist|startplainlist)\s*\|?", "\n", raw, flags=re.I)
    raw = re.sub(r"\s*\((?![^()]*\]\])[^()\[\]]*\)(?!\]|\|)", "", re.sub(r",\s*(Jr|Sr)\b\.?", r" \1.", raw))  # "(vocals, guitar, 1999-2004)"
    links = {}

    def hold(m):
        links[len(links)] = m.group(1).split("|")
        return f"\x01{len(links) - 1}\x02"
    raw = re.sub(r"\[\[([^\[\]]+)\]\]", hold, raw)
    raw = re.sub(r"\{\{[^{}]*\}\}", "", raw)
    out = []
    for part in re.split(r"<br\s*/?>|</?li>|\n|\||\*|•|·|,|;", raw.replace("}}", "\n").replace("{{", "")):
        part = re.sub(r"<[^>]+>|'{2,}", "", part)
        page = ""
        m = re.search("\x01(\\d+)\x02", part)
        if m:
            page = links[int(m.group(1))][0].split("#")[0].strip()
        part = re.sub("\x01(\\d+)\x02", lambda q: links[int(q.group(1))][-1], part)
        n = clean(part.replace("&nbsp;", " ").replace("&amp;", "&"))
        n = clean(re.sub(r"\s+[-–—]\s+.*$|\s*cite (?:web|news|book|magazine).*$", "", n))
        if (len(n) < 2 or len(n) > 45 or fold(n) == "" or re.search(r"\d{4}|=|https?:|^(?:see|and|on|with|class|style)\b|\b(?:vocals|guitar|bass|drums|keyboards|members?)\b", n, re.I)
                or n.casefold() in NOT_NAMES or not re.search(r"[A-Za-zÀ-ÿ]", n) or n[0].islower() or re.search(r"[\[\]{}<>/]|\bImperials\b", n)):
            continue
        two = n.split(" and ")
        if len(two) == 2 and all(len(x.split()) > 1 for x in two):  # "Davi Sacer and Verônica Sacer"
            out += [(x.strip(), "") for x in two]
            continue
        out.append((n, page if not re.match(r"(?:file|image|category):", page, re.I) else ""))
    return out


def section_members(t):
    """Members listed in the article's own "Members" section, for infoboxes that leave them out."""
    cur, past, on, lvl, old = [], [], False, 0, False
    for ln in t.split("\n"):
        h = re.match(r"(=+)\s*(.*?)\s*=+\s*$", ln) or (on is not False and re.match(r"()[;']+\s*([^']+?)[':]*\s*$", ln))
        if h:
            n, ti = len(h.group(1)) or lvl + 1, re.sub(r"[^a-z ]", "", h.group(2).lower().replace("-", ""))
            if on and n <= lvl:
                on = False
            if not on and re.fullmatch(r"(?:(?:current|former|past|original|final|last|classic|known|notable|and|band|group|quartet|founding|official|the) ?)*(?:members|lineup|member history|membership)(?: and former members)?", ti):
                on, lvl = True, n
            old = bool(re.search(r"former|past|previous", ti)) and "current" not in ti
            if on and n > lvl and re.search(r"touring|session|timeline|guest|live|crew|staff|additional|album|discography|award|references|single", ti):
                on = None  # sub-list of people who weren't members
            elif on is None:
                on = True
            continue
        m = re.match(r"[*#]+\s*(.+)", ln) if on else None
        if not m or re.match(r"[*#]{2,}", ln):
            continue
        x = re.split(r"\s+[-–—]+\s+|\s*[–—:]\s*|\s*(?<!\[)\((?=[^)]*(?:\d{4}|vocal|guitar|bass|drum|key|tenor|lead|bari|piano))|,\s(?!Jr|Sr)", re.sub(r"'{2,}", "", m.group(1)), maxsplit=1)[0]
        got = names_of(x)
        gone = old or bool(re.search(r"\d{4}\s*[-–—]\s*\d{4}", ln) and not re.search(r"present|now|current", ln, re.I))
        if len(got) == 1 and len(got[0][0].split()) <= 5:
            (past if gone else cur).append(got[0])
    return cur, past


FAILED = []


def wikipedia(titles, full=False):
    """{title: (current, past)} for a list of page titles. full = read the whole article's Members section."""
    out = {}
    tl = sorted(set(titles))
    size = 25 if full else 40
    for i in range(0, len(tl), size):
        base = {"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main", "rvsection": "0", "redirects": "1",
                "titles": "|".join(tl[i:i + size]), "format": "json", "formatversion": "2", "maxlag": "5"}
        if full:
            base.pop("rvsection")
        got, cont = {"normalized": [], "redirects": [], "pages": []}, {}
        while cont is not None:  # big answers come in parts ("continue")
            j = None
            for a in range(4):
                try:
                    req = urllib.request.Request("https://en.wikipedia.org/w/api.php", data=urllib.parse.urlencode({**base, **cont}).encode(), headers={"User-Agent": wiki.UA})
                    j = json.loads(urllib.request.urlopen(req, timeout=60).read())
                    if "query" in j:
                        break
                except Exception as e:  # noqa: BLE001
                    print("  wikipedia retry:", str(e)[:100])
                time.sleep(20 * (a + 1))
            q = (j or {}).get("query") or {}
            if not q:
                FAILED.append(tl[i])
            for s in got:
                got[s] += q.get(s, [])
            cont = (j or {}).get("continue") if q else None
            time.sleep(1)
        back = {}
        for s in ("normalized", "redirects"):
            for r in got[s]:
                back.setdefault(r["to"], []).append(r["from"])
        for p in got["pages"]:
            if not p.get("revisions"):
                continue
            t = p["revisions"][0]["slots"]["main"]["content"]
            if full:
                r, m = section_members(t), None
            else:
                m = re.search(r"\{\{\s*Infobox (?:musical artist|band|musical ensemble|comedian|person|choir)", t, re.I)
                t = t[m.start():] if m else ""
                r = (names_of(field(t, "current_members")), names_of(field(t, "past_members")))
            todo, seen = [p["title"]], set()
            while todo:  # every title that leads here
                x = todo.pop()
                if x not in seen:
                    seen.add(x)
                    out[x] = r
                    todo += back.get(x, [])
    return out


# ---------- Wikidata ----------
def wikidata(groups):
    """{group qid: [(person qid, name, from, to)]}"""
    out, qs = {}, sorted(groups)
    for i in range(0, len(qs), 150):
        vals = " ".join("wd:" + q for q in qs[i:i + 150])
        rs = wiki.sparql(f"""SELECT DISTINCT ?g ?p ?pL ?f ?t WHERE {{ VALUES ?g {{ {vals} }}
          {{ ?g p:P527 ?s . ?s ps:P527 ?p . }} UNION {{ ?p p:P463 ?s . ?s ps:P463 ?g . }}
          ?p wdt:P31 wd:Q5 ; rdfs:label ?pL . FILTER(LANG(?pL) = "en")
          OPTIONAL {{ ?s pq:P580 ?f }} OPTIONAL {{ ?s pq:P582 ?t }} }}""")
        for b in rs or []:
            out.setdefault(wiki.q_of(wiki.v(b, "g")), []).append((wiki.q_of(wiki.v(b, "p")), wiki.v(b, "pL"), wiki.v(b, "f")[:4], wiki.v(b, "t")[:4]))
    return out


def main():
    arts = {a["key"]: a for a in wiki.artists() if not a.get("hub")}
    wd = wiki.load(ROOT / "data/wikidata.json", {}).get("f") or {}
    mb = wiki.load(ROOT / "data/mb.json", {})
    old = wiki.load(OUT, {})
    dc = old.get("dc") or {}
    old_of = {r["old_key"]: r["key"] for r in csv.DictReader(open(ROOT / "data/aliases.csv", encoding="utf-8")) if r.get("old_key")}

    hand, block, drop = {}, set(), {}
    for r in csv.DictReader(open(HAND, encoding="utf-8")) if HAND.exists() else []:
        g, n = r["group"].strip(), r["member"].strip()
        if g not in arts:
            print("  group_members.csv: no such artist", g)
        elif n == "-":
            block.add(g)
        elif (r.get("past") or "").strip() == "x":
            drop.setdefault(g, set()).add(fold(n))
        else:
            mk = (r.get("member_key") or "").strip()
            if mk and mk != "-" and mk not in arts:
                print("  group_members.csv: no such member_key", mk)
                mk = ""
            hand.setdefault(g, []).append({"n": n, "hk": mk, "f": (r.get("from") or "").strip(), "t": (r.get("to") or "").strip(), "e": 1 if (r.get("past") or "").strip() else 0})

    # Wikipedia page / Wikidata item: hand fixes (data/wiki_titles.csv, wiki_qid.csv) win over the weekly match.
    wd = {k: dict(f) for k, f in wd.items()}
    for r in csv.DictReader(open(ROOT / "data/wiki_titles.csv", encoding="utf-8")):
        if r["key"] in arts and r["title"] and not (wd.get(r["key"]) or {}).get("h"):
            wd.setdefault(r["key"], {})["wp"] = r["title"]
    qp = ROOT / "data/wiki_qid.csv"
    for r in csv.DictReader(open(qp, encoding="utf-8")) if qp.exists() else []:
        f = wd.setdefault(r["key"], {})
        if f.get("q") != r["qid"]:
            f["q"] = r["qid"] if r["qid"] != "-" else ""
            if r["qid"] == "-":
                f.pop("wp", None)
    grp = {k: wd[k] for k in arts if k in wd and not wd[k].get("h")}
    wp = wikipedia([f["wp"].replace("_", " ") for f in grp.values() if f.get("wp")])
    bare = [t for t, x in wp.items() if not x[0] and not x[1]]
    wp.update({t: x for t, x in wikipedia([f["wp"].replace("_", " ") for f in grp.values() if f.get("wp") and f["wp"].replace("_", " ") in set(bare)], full=True).items() if x[0] or x[1]})
    wq = wikidata({f["q"] for f in grp.values() if f.get("q")})
    if not wp and not wq:
        print("  members: Wikipedia and Wikidata not answering; keeping the old list")
        return
    print(f"  {len(grp)} groups on Wikidata, {sum(1 for x in wp.values() if x[0] or x[1])} Wikipedia pages and {len(wq)} Wikidata items list members")

    # Who is who on TORCH.
    persons = {f["q"]: k for k, f in wd.items() if k in arts and f.get("h") and f.get("q")}
    pages = {f["wp"].replace("_", " "): k for k, f in wd.items() if k in arts and f.get("wp") and f.get("h")}
    byname = {}
    for k, a in arts.items():
        byname.setdefault(fold(a["artist"]), []).append(k)

    raw = {}

    def add(g, n, past=0, f="", t="", q="", page="", hk=""):
        n = clean(n)
        if not n or fold(n) in drop.get(g, set()) or (fold(n) == fold(arts[g]["artist"]) and not hk):
            return
        L = raw.setdefault(g, [])
        x = next((x for x in L if fold(x["n"]) == fold(n) or (q and x.get("q") == q) or (page and x.get("page") == page)), None)
        if x is None:  # "Jon Foreman" and "Jonathan Mark Foreman" are one person: same surname, first name starts the same
            w = n.casefold().split()
            x = next((x for x in L if len(w) > 1 and len(x["n"].split()) > 1 and x["n"].casefold().split()[-1] == w[-1] and x["n"].casefold()[:3] == n.casefold()[:3]), None)
        if x is None:
            L.append({"n": n, "e": past, "f": f, "t": t, "q": q, "page": page, "hk": hk})
        else:
            for kk, vv in (("f", f), ("t", t), ("q", q), ("page", page), ("hk", hk)):
                if vv and not x.get(kk):
                    x[kk] = vv

    for g, l in hand.items():
        for m in l:
            add(g, m["n"], m["e"], m["f"], m["t"], hk=m["hk"])
    for g, f in grp.items():
        if g in block:
            continue
        cur, past = wp.get((f.get("wp") or "").replace("_", " "), ([], []))
        for n, p in cur:
            add(g, n, 0, page=p)
        for n, p in past:
            add(g, n, 1, page=p)
        haswp = bool(cur or past)
        for q, n, a, b in wq.get(f.get("q"), []):
            add(g, n, 1 if b else 0, a, b, q=q) if not haswp or any(fold(x["n"]) == fold(n) for x in raw.get(g, [])) or q in persons else None
    for g, m in mb.items():
        if g in arts and g not in block and g not in raw:
            for x in m.get("m") or []:
                add(g, x["n"], 1 if x.get("e") else 0, x.get("f", ""), x.get("t", ""))
    # Groups known only from the hand list still get Discogs' members (unless the hand list says to ignore other sources).
    known = {g for g, L in raw.items() if len(L) > len(hand.get(g, []))}
    if "--no-discogs" not in sys.argv:
        t0, today, n = time.time(), date.today(), 0
        ids = {}
        for k in arts:
            d = (mb.get(k) or {}).get("dc") or (wd.get(k) or {}).get("dc")
            if d and str(d).isdigit() and k not in known and k not in block and not (wd.get(k) or {}).get("h") and (mb.get(k) or {}).get("ty") != "Person":
                ids[k] = str(d)
        for k, d in ids.items():
            if d not in dc or (today - date.fromisoformat(dc[d][0])).days >= 60:
                if time.time() - t0 > SECONDS:
                    break
                try:
                    j = discogs.get("https://api.discogs.com/artists/" + d) or {}
                except RuntimeError:
                    print("  Discogs not answering; stopping for now")
                    break
                dc[d] = [today.isoformat(), [[clean(m["name"]), 1 if m.get("active") else 0] for m in j.get("members", [])][:40]]
                n += 1
        for k, d in ids.items():
            l = (dc.get(d) or ["", []])[1]
            for name, act in l:  # Discogs often marks nobody active once a band is over: then nobody is "past"
                add(k, name, 0 if act or not any(a for _, a in l) else 1)
        print(f"  Discogs: asked about {n} groups, {sum(1 for d in ids.values() if (dc.get(d) or ['', []])[1])} of {len(ids)} have members")

    out, linked = {}, 0
    for g, L in raw.items():
        res = []
        for x in L[:40]:
            k = x["hk"] if x["hk"] != "-" else ""
            if not k and x["hk"] != "-":
                k = persons.get(x["q"]) or pages.get(x["page"].replace("_", " ")) or ""
                if not k and len(x["n"].split()) > 1:
                    c = [c for c in byname.get(fold(x["n"]), []) if c != g and c not in raw and (c not in wd or wd[c].get("h"))]
                    k = c[0] if len(c) == 1 else ""
                    f = wd.get(k) or {}
                    if (x["q"] and f.get("q")) or (x["page"] and f.get("wp")):  # same name, but a different item or page
                        k = ""
                    if k and "--review" in sys.argv:
                        print(f"  by name: {arts[g]['artist']} [{arts[g]['genre']}] <- {x['n']} = {k} [{arts[k]['genre']}] {f.get('wp', '')}")
            k = old_of.get(k, k)
            if k == g:
                k = ""
            if k and any(y.get("k") == k for y in res):  # the same person under two names (Toby McKeehan / TobyMac)
                continue
            linked += 1 if k else 0
            res.append({kk: vv for kk, vv in (("n", x["n"]), ("k", k), ("f", x["f"]), ("t", x["t"]), ("e", 1 if x["e"] else 0)) if vv})
        if res:
            out[g] = res
    if FAILED:  # Wikipedia skipped some pages this time: keep what we had for those groups
        for g, l in (old.get("g") or {}).items():
            if g in arts and g not in out and g not in block:
                out[g] = l
    OUT.write_text(json.dumps({"t": date.today().isoformat(), "g": out, "dc": dc}, ensure_ascii=False, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    print(f"  members: {len(out)} groups, {sum(len(x) for x in out.values())} members, {linked} linked to their own TORCH profile")


if __name__ == "__main__":
    main()
