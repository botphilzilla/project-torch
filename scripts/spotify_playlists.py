"""Weekly TORCH playlists on Spotify (Philip, Dec 21).

Every Friday after the Thursday 9 PM CT chart close this refreshes public playlists on the TORCH Spotify account:
  TORCH Hot 100, one Top 25 per genre (Christmas only in Nov/Dec) and TORCH New Releases.
Songs are matched by Spotify search (title + artist), and a match must have the same artist name. Matches are cached in
data/spotify_match.json (misses are tried again after 14 days). Playlist ids live in data/spotify_playlists.json, so
the same playlists are updated every week (and followers keep them).

Secrets (one-time setup, see site/spotify-auth/): SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET, SPOTIFY_REFRESH_TOKEN.
Without them it prints a note and exits 0. Uses the Feb 2026 endpoints (POST /me/playlists, PUT/POST /playlists/{id}/items,
search limit 10). Nothing here is paid.
"""
import base64, datetime as dt, difflib, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MATCH = ROOT / "data/spotify_match.json"
LISTS = ROOT / "data/spotify_playlists.json"
API = "https://api.spotify.com/v1"
SITE = "torchcharts.com"
MAX_SEARCH = int(os.environ.get("SPOTIFY_MAX_SEARCH", "900"))  # searches per run (rate limit friendly)
GENRE_N, HOT_N, NEW_N = 25, 100, 50


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"&", " and ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


DROP = re.compile(r"\s*[\(\[][^\)\]]*(official|video|lyric|audio|visuali|ao vivo|live|clipe|performance|session|acoustic|feat|ft\.|with )[^\)\]]*[\)\]]", re.I)


def song_name(x):
    """Same idea as songName() on the site: drop (Official Video) etc. and a leading 'Artist - '."""
    t = DROP.sub("", str(x.get("t", "")))
    parts = re.split(r"\s+[-–|]\s+", t)
    a4 = str(x.get("a", "")).lower()[:4]
    if len(parts) > 1 and norm(parts[1]).startswith(norm(x.get("a", ""))) and not norm(parts[0]).startswith(norm(x.get("a", ""))):
        t = parts[0]
    elif len(parts) > 1 and a4 in parts[0].lower():
        t = " - ".join(parts[1:])
    else:
        t = parts[0]
    t = re.sub(r"\s*@\S+", "", t)
    t = re.split(r"\s+//\s+|\s+-\s+EP\b", t)[0]
    t = re.split(r"\s+(?:feat\.?|ft\.?|featuring)\s+", t, flags=re.I)[0]
    t = re.sub(r"\s*\|.*$", "", t).strip(" \"'“”")
    return t or str(x.get("t", ""))


def http(method, url, tok=None, data=None, form=None, basic=None):
    h = {}
    body = None
    if tok:
        h["Authorization"] = "Bearer " + tok
    if basic:
        h["Authorization"] = "Basic " + basic
    if form is not None:
        body = urllib.parse.urlencode(form).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    elif data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    for i in range(5):
        req = urllib.request.Request(url, data=body, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                wait = int(e.headers.get("Retry-After") or 3 * (i + 1))
                time.sleep(min(wait, 60))
                continue
            try:
                return e.code, json.loads(e.read() or b"{}")
            except Exception:
                return e.code, {}
        except Exception:
            time.sleep(3 * (i + 1))
    return 0, {}


def token():
    cid, sec, ref = (os.environ.get(k, "").strip() for k in ("SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET", "SPOTIFY_REFRESH_TOKEN"))
    if not (cid and sec and ref):
        return None
    st, j = http("POST", "https://accounts.spotify.com/api/token", form={"grant_type": "refresh_token", "refresh_token": ref},
                 basic=base64.b64encode(f"{cid}:{sec}".encode()).decode())
    if st != 200 or "access_token" not in j:
        print(f"spotify: token refresh failed ({st} {j.get('error', '')} {j.get('error_description', '')})")
        sys.exit(1)
    if j.get("refresh_token") and j["refresh_token"] != ref:
        print("spotify: NOTE Spotify sent a new refresh token. The old one still works until it is revoked; "
              "re-run the one-time setup page if the next run fails.")
    return j["access_token"]


def artist_ok(want, got_names):
    w = norm(want)
    for g in got_names:
        g = norm(g)
        if g == w or (len(w) > 3 and (g.startswith(w) or w.startswith(g) and len(g) > 3)):
            return True
    return False


def title_ok(want, got):
    w, g = norm(want), norm(re.split(r" - |\(", got)[0])
    if not w or not g:
        return False
    return w == g or g.startswith(w) or w.startswith(g) or difflib.SequenceMatcher(None, w, g).ratio() >= 0.8


def search(tok, x):
    t, a = song_name(x), str(x.get("a", ""))
    qs = [f'track:"{t}" artist:"{a}"', f"{t} {a}"]
    for q in qs:
        st, j = http("GET", f"{API}/search?" + urllib.parse.urlencode({"q": q, "type": "track", "limit": 10}), tok)
        if st != 200:
            if st in (401, 403):
                print(f"spotify: search refused ({st}). Check the app and its secrets.")
                sys.exit(1)
            continue
        for it in (j.get("tracks") or {}).get("items") or []:
            if not it or not it.get("uri"):
                continue
            if artist_ok(a, [z.get("name", "") for z in it.get("artists") or []]) and title_ok(t, it.get("name", "")):
                return it["uri"]
    return ""


def main():
    tok = token()
    if not tok:
        print("spotify: no SPOTIFY_CLIENT_ID / SPOTIFY_CLIENT_SECRET / SPOTIFY_REFRESH_TOKEN yet, skipped")
        return
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    today = dt.date.today()
    weekly = D.get("mode") == "weekly"
    label = "this week" if weekly else "all-time (weekly charts start soon)"
    lists = [("hot", "TORCH Hot 100", f"The TORCH Hot 100: the biggest Christian songs {label}. Updated every Friday. {SITE}",
              (D["songs"].get("All") or [])[:HOT_N])]
    for g in D.get("genres") or [k for k in D["songs"] if k != "All"]:
        if g == "All" or not D["songs"].get(g):
            continue
        if g == "Christmas" and today.month not in (11, 12):
            continue
        lists.append(("g:" + g, f"TORCH {g} Top {GENRE_N}", f"The top {GENRE_N} {g} songs on TORCH {label}. Updated every Friday. {SITE}",
                      D["songs"][g][:GENRE_N]))
    fresh = sorted(D.get("fresh") or [], key=lambda x: (x.get("p") or "", x.get("v") or 0), reverse=True)
    lists.append(("new", "TORCH New Releases", f"New Christian music from the artists TORCH tracks. Updated every Friday. {SITE}", fresh[:NEW_N]))

    M = json.loads(MATCH.read_text(encoding="utf-8")) if MATCH.exists() else {}
    P = json.loads(LISTS.read_text(encoding="utf-8")) if LISTS.exists() else {}
    retry = (today - dt.timedelta(days=14)).isoformat()
    n_search = 0
    for _, _, _, songs in lists:
        for x in songs:
            vid = x.get("id")
            m = M.get(vid)
            if m and (m.get("u") or m.get("at", "") > retry):
                continue
            if n_search >= MAX_SEARCH:
                break
            M[vid] = {"u": search(tok, x), "at": today.isoformat(), "q": song_name(x) + " / " + x.get("a", "")}
            n_search += 1
    MATCH.write_text(json.dumps(M, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")

    for key, name, desc, songs in lists:
        uris, seen = [], set()
        for x in songs:
            u = (M.get(x.get("id")) or {}).get("u")
            if u and u not in seen:
                seen.add(u)
                uris.append(u)
        pid = (P.get(key) or {}).get("id")
        if not pid:
            if not uris:
                continue
            st, j = http("POST", f"{API}/me/playlists", tok, {"name": name, "description": desc, "public": True})
            if st not in (200, 201) or not j.get("id"):
                print(f"spotify: could not create {name} ({st} {j})")
                continue
            pid = j["id"]
            P[key] = {"id": pid, "name": name, "url": f"https://open.spotify.com/playlist/{pid}"}
        else:
            http("PUT", f"{API}/playlists/{pid}", tok, {"name": name, "description": desc})
        st, _ = http("PUT", f"{API}/playlists/{pid}/items", tok, {"uris": uris[:100]})
        for i in range(100, len(uris), 100):
            http("POST", f"{API}/playlists/{pid}/items", tok, {"uris": uris[i:i + 100]})
        P[key].update({"n": len(uris), "of": len(songs), "at": today.isoformat()})
        print(f"spotify: {name}: {len(uris)} of {len(songs)} songs ({'ok' if st in (200, 201) else 'error ' + str(st)})")
    LISTS.write_text(json.dumps(P, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    (ROOT / "site/spotify.json").write_text(json.dumps({k: {"n": v["name"], "u": v["url"], "c": v.get("n", 0)} for k, v in P.items()},
                                                      ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    hit = sum(1 for v in M.values() if v.get("u"))
    print(f"spotify: {n_search} searches this run, {hit} of {len(M)} songs matched so far")


if __name__ == "__main__":
    main()
