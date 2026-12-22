"""The Archive Drop: vintage pieces from jesusvintage.com (Feu de Dieu) for the TORCH home page.

Browsers can't read another shop's products.json from torchcharts.com (CORS), so this script reads it on the
server side and saves a small, clean copy the home page loads instantly:

  https://jesusvintage.com/products.json  (Shopify's public product feed, no key needed)
    -> site/archive.json {"asof", "shop", "n", "items": [{h, t, full, sub, p, cp, sz, era, img, img2, bd, ak, an, ar, d}]}

  - Only pieces that can be bought right now (at least one variant in stock) with a photo.
  - t: short card title (the design + garment type), sub: tag brand / fit / made-in line, p: price in USD,
    sz: fit size, era: year or decade, img / img2: front and second photo (hover swap), bd: small badges.
  - ak / an / ar: when a piece is tour or concert merch of an artist on TORCH (the title says tour, concert or
    "live in", and a product tag is exactly the artist's name), the artist's TORCH key, name and Top Artists rank,
    so the card links to the chart. A slogan that happens to be an artist's name is never linked.
  - If the shop can't be reached or nothing is in stock, the file already saved is kept. The home page never
    shows an empty or broken shelf.

Run by .github/workflows/archive-drop.yml (hourly, saved to the "shop" branch the site reads directly) and by the
nightly update (saved with the site). Test without the network: python scripts/archive_drop.py --from FILE [OUT]
"""
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOP = "https://jesusvintage.com"
UA = "TorchCharts/1.0 (+https://torchcharts.com)"
OUT = ROOT / "site/archive.json"
KEEP = 36  # pieces saved; the home page shows 6 at a time and rotates through them
SIZES = {"XXS": "XXS", "XS": "XS", "S": "S", "M": "M", "L": "L", "XL": "XL", "XXL": "2XL", "2XL": "2XL",
         "XXXL": "3XL", "3XL": "3XL", "4XL": "4XL", "OS": "One size", "ONE SIZE": "One size"}
SIZE_RX = r"(XXS|XS|S|M|L|XL|XXL|2XL|XXXL|3XL|4XL)"
DASH = re.compile(r"\s+[–—-]\s+")


def fetch_all():
    """Every product in the public feed (250 a page)."""
    out = []
    for page in range(1, 21):
        u = f"{SHOP}/products.json?limit=250&page={page}"
        for a in range(3):
            try:
                req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/json"})
                got = json.loads(urllib.request.urlopen(req, timeout=40).read()).get("products") or []
                break
            except Exception as e:
                print("  archive drop retry", a + 1, str(e)[:120])
                time.sleep(4 * (a + 1))
        else:
            raise RuntimeError("shop feed did not answer")
        out += got
        if len(got) < 250:
            break
    return out


def artists():
    """TORCH artist names -> (key, name, Top Artists rank or None), from the built chart file."""
    p = ROOT / "site/data.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    rank = {x["k"]: i + 1 for i, x in enumerate((d.get("artists") or {}).get("All") or [])}
    return {x["a"].strip().lower(): (x["k"], x["a"], rank.get(x["k"])) for x in d.get("index") or []}


def tags_of(p):
    t = p.get("tags") or []
    if isinstance(t, str):
        t = t.split(",")
    return [str(x).strip() for x in t if str(x).strip()]


def clean(p, names):
    vs = p.get("variants") or []
    live = [v for v in vs if v.get("available")]
    ims = [i.get("src") for i in (p.get("images") or []) if i.get("src")]
    if not live or not ims:
        return None
    full = re.sub(r"\s+", " ", p.get("title") or "").strip()
    tags = tags_of(p)
    low = {t.lower() for t in tags}
    parts = DASH.split(full)
    # Card title: the design and the garment type, without the shop's "Jesus Vintage" search words
    t = re.sub(r"\bJesus Vintage\s+", "", parts[0]).strip() or parts[0]
    sub = " · ".join(x.strip() for x in parts[1:] if x.strip())
    # Fit size: a size tag (the shop tags the size a piece really fits), else "Fits L" in the title, else its variants
    sz = next((SIZES[x.upper()] for x in tags if x.upper() in SIZES), "")
    if not sz:
        m = re.search(r"\bFits\s+" + SIZE_RX + r"\b", full)
        sz = SIZES[m.group(1)] if m else ""
    if not sz and len(vs) > 1:
        got = [SIZES.get(str(v.get("title", "")).upper()) for v in live]
        got = [x for x in got if x]
        sz = got[0] if len(got) == 1 else (got[0] + "–" + got[-1] if got else "")
    if not sz:
        m = re.findall(r"\b" + SIZE_RX + r"\b", " ".join(parts[1:]))
        sz = SIZES[m[-1]] if m else ""
    year = next((x for x in tags if re.fullmatch(r"(19|20)\d\d", x)), "")
    decs = [x.replace("'", "").lower() for x in tags if re.fullmatch(r"\d0'?s", x, re.I)]
    dec = next((x for x in decs if re.search(r"\b" + x + r"\b", full, re.I)), decs[0] if decs else "")
    era = year or dec or ("Y2K" if "y2k" in low else "")
    ptype = str(p.get("product_type") or "").lower()
    vintage = bool(era) or "vintage" in ptype or "vintage" in full.lower() or any("vintage" in x for x in low)
    bd = []
    # The public feed has no stock count. A piece from the shop's vintage shelves (a vintage product type or an
    # era tag) with a single variant is one garment: when it sells it is gone. Anything else vintage is "Archive piece".
    if (era or "vintage" in ptype) and len(vs) == 1:
        bd.append("1 of 1")
    elif vintage:
        bd.append("Archive piece")
    if "deadstock" in low:
        bd.append("Deadstock")
    if "made in usa" in low:
        bd.append("Made in USA")
    if "back print" in low:
        bd.append("Back print")
    price = min(float(v.get("price") or 0) for v in live)
    cps = [float(v["compare_at_price"]) for v in live if v.get("compare_at_price")]
    cp = max(cps) if cps and max(cps) > price else None
    # Tour and concert merch of an artist on TORCH: the tag has to be the artist's exact name
    ak = an = ar = None
    merch = bool(low & {"tour", "concert"}) or bool(re.search(r"\b(tour|concert|live in)\b", full, re.I))
    for x in tags:
        hit = names.get(x.lower())
        if hit and merch and re.search(r"\b" + re.escape(x) + r"\b", full, re.I):
            ak, an, ar = hit
            break
    num = lambda n: int(n) if n == int(n) else round(n, 2)
    it = {"h": p.get("handle"), "t": t, "full": full, "sub": sub, "p": num(price), "sz": sz, "era": era,
          "img": ims[0], "bd": bd, "d": str(p.get("published_at") or p.get("created_at") or "")[:10]}
    if cp:
        it["cp"] = num(cp)
    if len(ims) > 1:
        it["img2"] = ims[1]
    if ak:
        it.update(ak=ak, an=an)
        if ar:
            it["ar"] = ar
    return it


def build(products):
    names = artists()
    items = [x for x in (clean(p, names) for p in products) if x and x["h"]]
    n = len(items)
    # Artist tour pieces first, then pieces with a second photo (front and back), newest first within each
    items.sort(key=lambda x: x["d"], reverse=True)
    items.sort(key=lambda x: (0 if x.get("ak") else 1, 0 if x.get("img2") else 1))
    return {"asof": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "shop": SHOP, "n": n, "items": items[:KEEP]}


def main():
    a = sys.argv[1:]
    out = OUT
    try:
        if a and a[0] == "--from":
            products = json.loads(Path(a[1]).read_text(encoding="utf-8"))
            products = products.get("products", products) if isinstance(products, dict) else products
            if len(a) > 2:
                out = Path(a[2])
        else:
            if a:
                out = Path(a[0])
            products = fetch_all()
    except Exception as e:
        print("archive drop: shop feed not read, keeping the saved file:", str(e)[:160])
        return
    j = build(products)
    if not j["items"]:
        print("archive drop: nothing in stock in the feed, keeping the saved file")
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(j, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"archive drop: {j['n']} pieces in stock, {len(j['items'])} saved, "
          f"{sum(1 for x in j['items'] if x.get('ak'))} linked to TORCH artists -> {out}")


if __name__ == "__main__":
    main()
