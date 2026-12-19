"""Apple Music charts: Apple's own Christian & Gospel chart in each country, through the Apple Music API.

Needs three GitHub secrets from Philip's Apple Developer account (MusicKit key):
  APPLE_TEAM_ID     the 10-character Team ID (Membership details)
  APPLE_KEY_ID      the 10-character Key ID of the MusicKit key
  APPLE_MUSIC_KEY   the whole text of the downloaded AuthKey_XXXXXXXXXX.p8 file
Without them this does nothing. Apple gives chart positions, not play counts, so TORCH shows Apple's ranks
as its own "Apple Music" source; they never mix into the YouTube view counts.
Output: site/apple.json {"asof", "charts": {storefront: {"songs": [...], "albums": [...]}}} and a dated copy in
data/apple/ for chart history. Songs are matched to TORCH artists by exact name.
"""
import csv, json, os, re, time, unicodedata, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GENRE = "22"  # Apple's "Christian" genre (Christian & Gospel)
STORES = ["us", "ca", "gb", "au", "nz", "za", "ng", "gh", "ke", "br", "mx", "co", "ar", "es", "fr", "de", "nl",
          "kr", "ph", "id", "jm", "ie", "se", "no", "fi", "it", "pt", "ug", "zw", "in"]


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


def token():
    import jwt  # PyJWT, with cryptography for ES256
    key = os.environ["APPLE_MUSIC_KEY"].strip().replace("\\n", "\n")
    now = int(time.time())
    return jwt.encode({"iss": os.environ["APPLE_TEAM_ID"].strip(), "iat": now, "exp": now + 3600 * 12}, key,
                      algorithm="ES256", headers={"kid": os.environ["APPLE_KEY_ID"].strip()})


def get(url, tok):
    for a in range(3):
        try:
            req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok, "User-Agent": "TorchCharts/1.0"})
            return json.loads(urllib.request.urlopen(req, timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SystemExit(f"apple music: key refused ({e.code}). Check APPLE_TEAM_ID, APPLE_KEY_ID and APPLE_MUSIC_KEY.")
            if e.code == 404:
                return {}
            time.sleep(5 * (a + 1))
        except Exception:
            time.sleep(5 * (a + 1))
    return None


def item(x, r, have):
    at = x.get("attributes") or {}
    an = at.get("artistName", "")
    k = have.get(norm(an)) or next((have[norm(p)] for p in re.split(r"\s*(?:&|,| and | x | feat\. )\s*", an) if norm(p) in have), "")
    art = ((at.get("artwork") or {}).get("url") or "").replace("{w}", "300").replace("{h}", "300")
    return {"r": r, "id": x.get("id"), "t": at.get("name", "")[:120], "a": an[:120], "k": k, "u": at.get("url", ""),
            "im": art, "d": at.get("releaseDate", "")}


def main():
    if not all(os.environ.get(v) for v in ("APPLE_TEAM_ID", "APPLE_KEY_ID", "APPLE_MUSIC_KEY")):
        print("apple music: no MusicKit key saved yet, skipping")
        return
    tok = token()
    arts = list(csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8")))
    have = {norm(a["artist"]): a["key"] for a in arts if not a.get("hub")}
    charts = {}
    for sf in STORES:
        out = {}
        for ty in ("songs", "albums"):
            l, off = [], 0
            while off < 100:
                q = urllib.parse.urlencode({"types": ty, "genre": GENRE, "limit": 50, "offset": off})
                j = get(f"https://api.music.apple.com/v1/catalog/{sf}/charts?{q}", tok)
                if not j:
                    break
                ch = ((j.get("results") or {}).get(ty) or [{}])[0]
                data = ch.get("data") or []
                l += [item(x, len(l) + i + 1, have) for i, x in enumerate(data)]
                if not ch.get("next") or not data:
                    break
                off += 50
                time.sleep(0.3)
            if l:
                out[ty] = l
        if out:
            charts[sf] = out
    if not charts:
        print("apple music: no charts came back")
        return
    res = {"asof": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "genre": "Christian", "charts": charts}
    (ROOT / "site/apple.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hd = ROOT / "data/apple"
    hd.mkdir(exist_ok=True)
    (hd / f"{res['asof']}.json").write_text(json.dumps({sf: {t: [[x["r"], x["id"]] for x in l] for t, l in c.items()} for sf, c in charts.items()}, separators=(",", ":")), encoding="utf-8")
    print(f"apple music: Christian charts for {len(charts)} countries, {sum(len(c.get('songs', [])) for c in charts.values())} songs")


if __name__ == "__main__":
    main()
