"""Songs sung in church livestreams, read by Gemini from the stream itself (Philip, Dec 21).

After a church's livestream ends (scripts/church_live.py saves start/end in the live branch history.json), Gemini
2.5 Flash watches the public YouTube video at a low frame rate and low resolution: the first hour plus the last
20 minutes, where the worship sets are. It returns each song that is actually sung, with the second it starts.
Results go to data/church_gemini_setlists.json in the same shape as data/church_report_setlists.json, and
scripts/church_songs.py adds them to the Sung in Church chart. Only titles and times are kept: never lyrics,
captions or the video.

Free checks first, so Gemini is only paid for when needed:
- the stream must have ended at least 45 minutes ago and be 20+ minutes long (not a 24/7 loop);
- YouTube must still show it as public and processed (11 of 45 Dec 20 streams went private within hours);
- a video whose description or chapters already list 3+ songs (data/church_songs.json) is skipped;
- one stream per church per day (the one most people watched), at most GEMINI_MAX streams a run.

Needs GEMINI_API_KEY and YOUTUBE_API_KEY. Usage: python scripts/gemini_setlists.py <live folder> [video id ...]
"""
import sys as _s, os as _o
_s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GKEY = os.environ.get("GEMINI_API_KEY", "").strip()
YKEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
# Newest Flash first; if Google retires one for new keys (404), the next one is tried
# Paid tier (Philip, Dec 21: $40 credit, $15 cap for now): 3.1 Flash-Lite reads video at $0.25 per 1M tokens (~5 cents a service)
# Philip (Dec 21, after the side-by-side test): Flash-Lite, songs only. Its start times were 10-30 min off, so no
# times are kept from it (no ▶ links); 3.5 Flash times were within ~1 minute. ~5 cents a 2-hour service.
MODELS = [m for m in [os.environ.get("GEMINI_MODEL", "")] if m] + ["gemini-3.1-flash-lite", "gemini-3.5-flash"]
# USD per 1M tokens (input, output), from ai.google.dev pricing, Dec 21 2026
PRICE = {"gemini-3.1-flash-lite": (0.25, 1.50), "gemini-3.5-flash": (1.50, 9.00)}
SPEND = Path(__file__).resolve().parent.parent / "data/gemini_spend_setlists.json"
import gemini_cap
SPENT = gemini_cap.spent  # this month, all Gemini jobs together
BUDGET = gemini_cap.CAP  # monthly cap (scripts/gemini_cap.py)
GAP = int(os.environ.get("GEMINI_STREAM_GAP", "5"))
MAXN = int(os.environ.get("GEMINI_MAX", "12"))
FIRST, LAST = 3600, 1200  # seconds read from the start and from the end
OUT = ROOT / "data/church_gemini_setlists.json"
DONE = ROOT / "data/church_gemini_done.json"  # video -> {"at", "n" songs or "skip" reason, "tok" tokens}
PROMPT = """This is part of a church service livestream (the part starts at {off} seconds into the video).
List every song that is actually sung or performed live by the worship team, choir or congregation in this part:
worship songs, hymns, Christmas carols, gospel songs, special music. Do NOT include background or walk-in music
played from a recording, music under a prayer or announcement, or songs that are only mentioned in the sermon.
For each song give the song's real, commonly known title (not a line of lyrics unless that is the title),
the original artist or writer if you are confident (else ""), and the second IN THE WHOLE VIDEO where the singing
of that song starts (add {off} to the time within this part). If you are not sure a song was sung, leave it out.
If no songs are sung in this part, return an empty list."""
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "title": {"type": "STRING"}, "artist": {"type": "STRING"}, "start": {"type": "INTEGER"}},
    "required": ["title", "start"]}}


def load(p, e):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else e


def iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


PUB = {}  # video id -> published time (for extra streams from reports)


def yt_status(ids):
    """video id -> (public and processed?, duration seconds, title, published day)."""
    out = {}
    for i in range(0, len(ids), 50):
        q = urllib.parse.urlencode({"part": "status,contentDetails,snippet", "id": ",".join(ids[i:i + 50]), "key": YKEY})
        try:
            r = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?" + q, headers={"User-Agent": "TORCH charts (https://torchcharts.com)"})
            j = json.loads(urllib.request.urlopen(r, timeout=20).read())
        except urllib.error.HTTPError as e:
            print("  videos.list failed", e.code, e.read().decode("utf-8", "ignore")[:160].replace("\n", " "))
            return None  # quota used up: main() falls back to the free oEmbed check
        for x in j.get("items", []):
            m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", x["contentDetails"].get("duration", ""))
            d = sum(int(v or 0) * k for v, k in zip(m.groups(), (86400, 3600, 60, 1))) if m else 0
            st = x["status"]
            # "gone" = private/unlisted (skip for good); "wait" = public but YouTube is still processing the
            # ended stream (duration 0, not processed yet, or still live): try again on a later run.
            if st.get("privacyStatus") != "public":
                state = "gone"
            elif st.get("uploadStatus") == "processed" and x["snippet"].get("liveBroadcastContent") == "none" and d:
                state = "ok"
            else:
                state = "wait"
            out[x["id"]] = (state, d, x["snippet"].get("title", ""))
            PUB[x["id"]] = (x["snippet"].get("publishedAt") or "")[:19] + "Z"
        for v in ids[i:i + 50]:
            out.setdefault(v, ("gone", 0, ""))  # not returned = deleted or private
    return out


def ask(vid, off, end):
    body = {"contents": [{"parts": [
        {"fileData": {"fileUri": "https://www.youtube.com/watch?v=" + vid, "mimeType": "video/*"},
         "videoMetadata": {"startOffset": f"{off}s", "endOffset": f"{end}s", "fps": 0.2}},
        {"text": PROMPT.format(off=off)}]}],
        "generationConfig": {"mediaResolution": "MEDIA_RESOLUTION_LOW", "temperature": 0.1,
                             "responseMimeType": "application/json", "responseSchema": SCHEMA,
                             "thinkingConfig": {"thinkingBudget": 1024}}}
    t = 0
    while True:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELS[0]}:generateContent"
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GKEY})
        try:
            j = json.loads(urllib.request.urlopen(req, timeout=600).read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "ignore")[:300]
            if e.code == 404 and len(MODELS) > 1:
                print(f"  model {MODELS.pop(0)} not available, trying {MODELS[0]}")
                continue
            if e.code == 400 and "thinking" in msg.lower() and "thinkingConfig" in body["generationConfig"]:
                body["generationConfig"].pop("thinkingConfig")
                continue
            t += 1
            if e.code in (429, 500, 503) and t < 4:
                print(f"  {e.code} from Gemini, waiting {65 * t}s")
                time.sleep(65 * t)
                continue
            raise RuntimeError(f"{e.code} {msg}") from None
        except (TimeoutError, OSError) as e:  # a slow read must not lose the streams already read this run
            t += 1
            if t < 2:
                time.sleep(20)
                continue
            raise RuntimeError(f"{type(e).__name__} {e}") from None
    um = j.get("usageMetadata", {})
    tok = um.get("totalTokenCount", 0)
    pin, pout = PRICE.get(MODELS[0], (1.50, 9.00))
    usd = (um.get("promptTokenCount", 0) * pin + (tok - um.get("promptTokenCount", 0)) * pout) / 1e6
    sp = json.loads(SPEND.read_text(encoding="utf-8")) if SPEND.exists() else {"usd": 0.0, "calls": 0}
    gemini_cap.add(sp, usd)
    sp["calls"] = sp.get("calls", 0) + 1
    sp["last"] = {"model": MODELS[0], "usd": round(usd, 4), "tokens": tok}
    SPEND.write_text(json.dumps(sp, indent=0), encoding="utf-8")
    txt = "".join(p.get("text", "") for p in (j.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
    try:
        songs = json.loads(txt or "[]")
    except ValueError:
        songs = []
    return [s for s in songs if isinstance(s, dict) and str(s.get("title", "")).strip()], tok


def tidy(t):
    t = re.sub(r"\s+", " ", str(t)).strip(" \"'“”-–")
    return t[:120]


def main():
    import ytpause
    if ytpause.GEMINI_VIDEO:
        return ytpause.note("Gemini church setlists (reads YouTube videos)")
    if not GKEY or not YKEY:
        print("gemini setlists: no GEMINI_API_KEY / YOUTUBE_API_KEY, skipped")
        return
    live = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "live")
    only = sys.argv[2:]
    hist = load(live / "history.json", {})
    out, done = load(OUT, {}), load(DONE, {})
    known = load(ROOT / "data/church_songs.json", {})
    now = datetime.now(timezone.utc)
    skip = set()
    sk = ROOT / "data/outlet_skip.txt"
    if sk.exists():
        skip = {l.strip() for l in sk.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")}
    # Extra past streams from reports Philip shares (data/gemini_extra_streams.csv: key,video), checked once each.
    # Their length comes from the YouTube API, so they wait for a run with API quota.
    extra = set()
    ex = ROOT / "data/gemini_extra_streams.csv"
    if ex.exists():
        import csv
        for r in csv.DictReader(open(ex, encoding="utf-8")):
            v = (r.get("video") or "").strip()
            if v and v not in hist and r.get("key"):
                t = (now - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
                hist[v] = {"k": r["key"].strip(), "s": (now - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M:%SZ"), "e": t, "pk": 0}
                extra.add(v)
    # Philip (Dec 21): every church, not just ones caught live. Recent uploads that look like a full service
    # (site/media.json "vids"), one per church, newest first; the API length check below needs 40+ minutes.
    SVC = re.compile(r"\b(service|full gathering|gathering|worship experience|sunday (live|worship|morning|experience)|mass|"
                     r"candlelight|carols|christmas (production|concert|spectacular|celebration|eve)|singing christmas tree|"
                     r"live stream|livestream|en vivo|culto)\b", re.I)
    NOT = re.compile(r"\b(sermon|preached|message only|podcast|shorts?|clip|trailer|promo|announcement|news|kids|youth night)\b|#shorts", re.I)
    mj = load(ROOT / "site/media.json", {}).get("outlets", {})
    have = {h.get("k") for h in hist.values()}
    for k, o in mj.items():
        if o.get("sec") != "churches" or k in skip:
            continue
        for x in o.get("vids") or []:
            v, t = x.get("id", ""), x.get("t", "")
            if not v or v in hist or v in done or v in out or x.get("p", "") < (now - timedelta(days=8)).strftime("%F"):
                continue
            if SVC.search(t) and not NOT.search(t):
                tt = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
                hist[v] = {"k": k, "s": (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), "e": tt, "pk": 0, "vod": 1}
                extra.add(v)
                break
    # Candidates: ended streams from the last 7 days, not done yet; one per church per Central day (most watched)
    best = {}
    for v, h in hist.items():
        if only and v not in only:
            continue
        if not only and (v in done or v in out or not h.get("e") or h.get("k") in skip):
            continue
        if not h.get("e"):
            continue
        e, s = iso(h["e"]), iso(h.get("s") or h["e"])
        if not only and (e > now - timedelta(minutes=45) or e < now - timedelta(days=7)):
            continue
        if (e - s).total_seconds() < 1200:
            done[v] = {"at": now.strftime("%F"), "n": "skip: shorter than 20 minutes"}
            continue
        if len((known.get(v) or {}).get("s", [])) >= 3:
            done[v] = {"at": now.strftime("%F"), "n": "skip: description already lists the songs"}
            continue
        day = (s - timedelta(hours=6)).strftime("%F")
        cur = best.get((h["k"], day))
        if not cur or h.get("pk", 0) > hist[cur].get("pk", 0):
            best[(h["k"], day)] = v
    # Streams caught live first (they leave the 7-day window), then report and upload extras
    cand = sorted(best.values(), key=lambda v: (v not in extra, hist[v].get("e", "")), reverse=True)[:MAXN]
    print(f"gemini setlists: {len(cand)} streams to read")
    stat = yt_status(cand) if cand else {}
    if stat is None:  # no YouTube API quota left today: oEmbed (no key) answers only for public/unlisted videos
        stat = {}
        for v in cand:
            if v in extra:
                continue  # no real length without the API: wait for a run with quota
            try:
                r = urllib.request.Request("https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v=" + v,
                                           headers={"User-Agent": "TORCH charts (https://torchcharts.com)"})
                t = json.loads(urllib.request.urlopen(r, timeout=20).read()).get("title", "")
                h = hist[v]
                stat[v] = ("ok", int((iso(h["e"]) - iso(h["s"])).total_seconds()), t)
            except Exception as e:  # noqa: BLE001
                code = getattr(e, "code", 0)
                if code in (403, 404):  # 401 = public but embedding is off, which Gemini can still read
                    stat[v] = ("gone", 0, "")
                elif code == 401:
                    h = hist[v]
                    stat[v] = ("ok", int((iso(h["e"]) - iso(h["s"])).total_seconds()), "")
                else:
                    print(f"  oEmbed check failed for {v}: {e}; tried again next run")
    spent = 0
    for v in cand:
        if SPENT() >= BUDGET:
            print(f"  spending cap reached (${SPENT():.2f} of ${BUDGET:.0f}): stopping")
            break
        h = hist[v]
        if v not in stat:
            continue
        state, dur, title = stat[v]
        if state == "wait":
            print(f"  {h['k']} {v}: YouTube still processing the stream, tried again next run")
            continue
        if v in extra and state == "ok" and dur < 2400:
            done[v] = {"at": now.strftime("%F"), "n": "skip: under 40 minutes (not a full service)"}
            continue
        if state != "ok" or not dur:
            done[v] = {"at": now.strftime("%F"), "n": "skip: not public on YouTube"}
            print(f"  {h['k']} {v}: not public, skipped")
            continue
        parts = [(0, min(FIRST, dur))]
        if dur > FIRST + 300:
            parts.append((max(FIRST, dur - LAST), dur))
        songs, tok, endn = [], 0, 0  # endn: songs found in the last 20 minutes (Philip asked if that read pays off)
        if spent:
            time.sleep(GAP)
        try:
            for a, b in parts:
                got, t = ask(v, a, b)
                tok += t
                for x in got:
                    st = int(x.get("start") or 0)
                    if a - 60 <= st <= b + 60:
                        endn += a > 0
                        songs.append([tidy(x["title"]), tidy(x.get("artist", "")), ""] + ([] if "lite" in MODELS[0] else [st]))
        except RuntimeError as e:
            print(f"  {h['k']} {v}: Gemini error {e}")
            continue  # tried again next run
        spent += tok
        seen, clean = set(), []
        for x in songs:
            k = re.sub(r"[^a-z0-9]", "", x[0].lower())
            if k and k not in seen:
                seen.add(k)
                clean.append(x)
        if clean:
            out[v] = {"k": h["k"], "p": (iso(PUB[v] if v in extra and len(PUB.get(v, "")) > 5 else h["s"]) - timedelta(hours=6)).strftime("%F"), "t": title or h.get("t", ""), "s": clean, "src": "gemini"}
        done[v] = {"at": now.strftime("%F"), "n": len(clean), "tok": tok, "m": MODELS[0], "end": endn, "parts": len(parts)}
        print(f"  {h['k']} {v}: {len(clean)} songs ({tok} tokens): " + "; ".join((f"{x[0]} @{x[3]}s" if len(x) > 3 else x[0]) for x in clean))
        OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")  # save after each stream
        DONE.write_text(json.dumps(done, sort_keys=True, indent=0), encoding="utf-8")
    OUT.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    DONE.write_text(json.dumps(done, sort_keys=True, indent=0), encoding="utf-8")
    print(f"gemini setlists: {spent} tokens this run")


if __name__ == "__main__":
    main()
