"""News feed placeholder: the latest headlines from the media outlets on Torch, via their RSS feeds.

For each outlet in data/outlets.csv (media section) with a website, find its RSS or Atom feed
(the homepage's <link rel="alternate">, then /feed and /rss), and keep each item's headline,
link, date, image and a short snippet. Only headlines and short snippets are shown on Torch, and
every item links to the outlet's own article. Writes site/news.json. Feed URLs that worked are
remembered in data/news_feeds.json so later runs go straight to them.
"""
import csv, html, json, re, time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36 TorchNews",
      "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html;q=0.8, */*;q=0.5"}
PER_OUTLET = 30
KEEP = 2000
SNIP = 180
MAX_AGE_DAYS = 45


def get(url, n=1_500_000):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.geturl(), r.read(n).decode("utf-8", "replace")
    except Exception:
        return None, None


def is_feed(text):
    return bool(text) and bool(re.search(r"<(rss|feed|rdf:RDF)\b", text[:3000], re.I))


def find_feed(site):
    base = site if site.startswith("http") else "https://" + site
    final, h = get(base)
    cands = []
    if h:
        for m in re.finditer(r"<link\b[^>]*>", h, re.I):
            tag = m.group(0)
            if re.search(r"rel=[\"']?alternate", tag, re.I) and re.search(r"(rss|atom)\+xml", tag, re.I):
                hm = re.search(r"href=[\"']([^\"']+)", tag, re.I)
                if hm and "comments" not in hm.group(1):
                    cands.append(urljoin(final or base, html.unescape(hm.group(1))))
        # plain <a href=".../feed.xml"> links (e.g. Jesus Freak Hideout's /news/feed.xml; its root /feed.xml is stale)
        for hm in re.finditer(r"href=[\"']([^\"']*(?:feed\.xml|rss\.xml|/feed/?|/rss/?))[\"']", h, re.I):
            u = html.unescape(hm.group(1))
            if "comments" not in u and "libsyn" not in u:
                cands.append(urljoin(final or base, u))
    root = (final or base).rstrip("/")
    cands += [root + "/feed", root + "/feed/", root + "/rss", root + "/rss.xml", root + "/feed.xml", root + "/index.xml"]
    for c in dict.fromkeys(cands):
        u, t = get(c)
        if is_feed(t):
            return u or c, t
    return None, None


def strip(s):
    s = re.sub(r"<!\[CDATA\[|\]\]>", " ", s or "")  # CDATA markers (WAY-FM feed showed "]]>")
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s, flags=re.S | re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()


def snippet(s):
    s = strip(s)
    s = re.sub(r"\s*(The post .* appeared first on .*|Continue reading.*|Read more.*|\[…\]|\[\.\.\.\])$", "", s)
    if len(s) <= SNIP:
        return s
    return s[:SNIP].rsplit(" ", 1)[0].rstrip(",.;:") + "…"


def when(s):
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except Exception:
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)


def local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def parse(text, feed_url):
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text.lstrip("\ufeff"))
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError:
        return []
    out = []
    for it in root.iter():
        if local(it.tag) not in ("item", "entry"):
            continue
        f = {"title": "", "link": "", "date": None, "img": "", "desc": "", "content": ""}
        for c in it:
            n = local(c.tag)
            if n == "title":
                f["title"] = strip(c.text or "".join(c.itertext()))
            elif n == "link":
                href = c.get("href")
                if href and c.get("rel", "alternate") == "alternate":
                    f["link"] = href
                elif c.text and not f["link"]:
                    f["link"] = c.text.strip()
            elif n in ("pubdate", "published", "updated", "date") and not f["date"]:
                f["date"] = when(c.text)
            elif n in ("description", "summary") and not f["desc"]:
                f["desc"] = c.text or "".join(c.itertext())
            elif n in ("encoded", "content") and not f["content"]:
                f["content"] = c.text or "".join(c.itertext())
            elif n in ("thumbnail", "content") and c.get("url") and not f["img"]:
                if (c.get("medium") or "image") == "image" and not re.search(r"\.(mp3|mp4|m4a)(\?|$)", c.get("url"), re.I):
                    f["img"] = c.get("url")
            elif n == "group":
                for g in c:
                    if local(g.tag) in ("thumbnail", "content") and g.get("url") and not f["img"]:
                        f["img"] = g.get("url")
            elif n == "enclosure" and (c.get("type") or "").startswith("image") and not f["img"]:
                f["img"] = c.get("url")
        if not f["img"]:
            m = re.search(r"<img[^>]+src=[\"']([^\"']+)", (f["content"] or "") + (f["desc"] or ""), re.I)
            if m and not re.search(r"feeds\.feedburner|pixel|gravatar|emoji|\.gif(\?|$)", m.group(1), re.I):
                f["img"] = html.unescape(m.group(1))
        if f["title"] and f["link"].startswith("http"):
            out.append({"t": f["title"][:200], "u": f["link"], "d": f["date"].isoformat()[:16] if f["date"] else "",
                        "im": urljoin(feed_url, f["img"]) if f["img"] else "", "s": snippet(f["desc"] or f["content"])})
    return out


def og_image(url):
    _, h = get(url, 300_000)
    if not h:
        return ""
    m = re.search(r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)[\"'][^>]+content=[\"']([^\"']+)", h, re.I) or \
        re.search(r"<meta[^>]+content=[\"']([^\"']+)[\"'][^>]+(?:property|name)=[\"'](?:og:image|twitter:image)", h, re.I)
    return urljoin(url, html.unescape(m.group(1))) if m else ""



def _skipped():
    f = ROOT / "data/outlet_skip.txt"  # outlets Philip removed: never come back
    return {l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if f.exists() else set()

def main():
    outlets = [r for r in csv.DictReader(open(ROOT / "data/outlets.csv", encoding="utf-8"))
               if r.get("section", "") not in ("churches", "creators") and r.get("website")]
    outlets = [r for r in outlets if r["key"] not in _skipped() and r.get("youtube", "") not in _skipped()]
    fp = ROOT / "data/news_feeds.json"
    feeds = json.loads(fp.read_text()) if fp.exists() else {}
    now = datetime.now(timezone.utc)

    def one(o):
        k = o["key"]
        url, text = None, None
        if feeds.get(k):
            url = feeds[k]
            _, text = get(url)
            if not is_feed(text):
                url, text = None, None
        if not text:
            url, text = find_feed(o["website"])
        if not text:
            return k, None, []
        items = []
        for x in parse(text, url):
            if x["d"]:
                age = (now - datetime.fromisoformat(x["d"] + ":00+00:00" if len(x["d"]) == 16 else x["d"])).days
                if age > MAX_AGE_DAYS or age < -2:
                    continue
            items.append({**x, "k": k, "o": o["name"]})
        items.sort(key=lambda x: x["d"], reverse=True)
        items = items[:PER_OUTLET]
        for x in items[:3]:
            if not x["im"]:
                x["im"] = og_image(x["u"])
        return k, url, items

    with ThreadPoolExecutor(12) as ex:
        res = list(ex.map(one, outlets))
    allitems = []
    for k, url, items in res:
        if url:
            feeds[k] = url
        allitems += items
    seen, out = set(), []
    for x in sorted(allitems, key=lambda x: x["d"], reverse=True):
        key = re.sub(r"\W+", "", x["t"].lower())[:60]
        if key in seen or x["u"] in seen:
            continue
        seen.update((key, x["u"]))
        out.append(x)
    out = out[:KEEP]
    fp.write_text(json.dumps(feeds, indent=0, sort_keys=True), encoding="utf-8")
    (ROOT / "site/news.json").write_text(json.dumps({"asof": now.isoformat()[:16], "items": out}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"News: {sum(1 for _, u, _ in res if u)}/{len(outlets)} outlets with a feed, {len(out)} headlines, {sum(1 for x in out if x['im'])} with images")


if __name__ == "__main__":
    main()
