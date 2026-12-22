"""Find official YouTube channels for artists who have none, with the Gemini API + Google Search (Philip, Dec 21).

Reads the artist lists in data/gemini_inputs/*.csv (the same batches Philip pasted into Gemini by hand), skips
every artist that already has a channel or a Gemini answer with a channel, and asks Gemini about 5 artists per
request, grounded with Google Search. Answers go to data/gemini_channels/gemini-api-NN.csv in the same columns as
the hand batches (key,artist,channel_url,channel_id,kind,confidence,note), so find_channels.py --gemini checks
every one against the artist's Deezer songs before anything is used.

Pacing: one request at a time, GEMINI_GAP seconds apart (default 20), and a long pause on 429 so the church
setlist job (same key) still gets its turn. Stops after GEMINI_CH_SECONDS or GEMINI_CH_MAX requests per run.
data/gemini_channels_api_done.json remembers who was asked (each artist is asked once; empty answers once more).
"""
import csv
import io
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INP = ROOT / "data/gemini_inputs"
OUTD = ROOT / "data/gemini_channels"
DONE = ROOT / "data/gemini_channels_api_done.json"
ARTS = ROOT / "data/artists.csv"
GKEY = os.environ.get("GEMINI_API_KEY", "")
MODELS = [m for m in [os.environ.get("GEMINI_MODEL", "")] if m] + ["gemini-3.5-flash", "gemini-flash-latest", "gemini-3.5-flash-lite"]
SECONDS = int(os.environ.get("GEMINI_CH_SECONDS", "2700"))
MAXREQ = int(os.environ.get("GEMINI_CH_MAX", "80"))
GAP = float(os.environ.get("GEMINI_GAP", "20"))
# Paid tier (Philip, Dec 21): one spending log and cap shared with the church setlists (data/gemini_spend.json)
SPEND = ROOT / "data/gemini_spend_finder.json"
import gemini_cap
SPENT = gemini_cap.spent  # this month, all Gemini jobs together
BUDGET = gemini_cap.CAP  # monthly cap (scripts/gemini_cap.py)
PRICE = {"gemini-3.5-flash": (1.50, 9.00), "gemini-2.5-flash-lite": (0.10, 0.40)}
PER = 5
COLS = ["key", "artist", "channel_url", "channel_id", "kind", "confidence", "note"]
INFO = ["genre", "subgenre", "country", "active_from", "hometown", "wikipedia", "website", "instagram", "label", "recent_releases", "musicbrainz", "discogs"]

PROMPT = """You are helping a Christian music charts website match artists to their official YouTube channels.
Search the web and YouTube for each artist below. Use the details given (genre, country, years, hometown, links,
label, releases) to be sure it is the RIGHT artist: many names are shared with secular artists or other people.

For each artist find:
1. Their OFFICIAL YouTube channel (run by the artist, band or their team). Good signs: their website, Instagram or
   Wikipedia links to it; it posts the artist's music videos; it has the songs in recent_releases.
2. If there is no official channel: the auto-generated YouTube Music "Artist - Topic" channel (kind = topic).
3. If you can't find either with confidence, leave channel_url empty. A wrong channel is much worse than none.
Do NOT use fan channels, lyric-video channels, label or compilation channels with many artists, church channels
(unless the artist IS that church's band), or a channel of a different artist with the same name.
If the name is really a song title, hymn title, album or anything that is not a music artist, leave channel_url
empty and put "not an artist" in note.

Answer with ONLY CSV (no code fences, no other text), with this header and one row per artist, same order:
key,artist,channel_url,channel_id,kind,confidence,note
channel_url = full link (https://www.youtube.com/@handle or https://www.youtube.com/channel/UC...); channel_id =
the 24-character UC... id if you can see it, else empty; kind = own or topic; confidence = high, medium or low;
note = a few words on how you know. Quote any value that has a comma.

Artists:
{rows}"""


def ask(rows):
    txt = "\n".join(json.dumps({k: v for k, v in r.items() if v and k in ["key", "artist"] + INFO}, ensure_ascii=False) for r in rows)
    body = {"contents": [{"parts": [{"text": PROMPT.format(rows=txt)}]}], "tools": [{"google_search": {}}],
            "generationConfig": {"temperature": 0.1}}
    t = 0
    while True:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELS[0]}:generateContent"
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GKEY})
        try:
            j = json.loads(urllib.request.urlopen(req, timeout=180).read())
            break
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "ignore")[:300]
            if e.code == 404 and len(MODELS) > 1:
                print(f"  model {MODELS.pop(0)} not available, trying {MODELS[0]}")
                continue
            t += 1
            if e.code in (429, 500, 503) and t < 4:
                print(f"  {e.code}, waiting {90 * t}s")
                time.sleep(90 * t)  # shared free tier with the church setlist job: back off well
                continue
            raise RuntimeError(f"{e.code} {msg}") from None
        except (TimeoutError, OSError) as e:
            t += 1
            if t < 3:
                time.sleep(20)
                continue
            raise RuntimeError(f"{type(e).__name__} {e}") from None
    um = j.get("usageMetadata", {})
    tot, pin = um.get("totalTokenCount", 0), um.get("promptTokenCount", 0)
    a, b = PRICE.get(MODELS[0], (1.50, 9.00))
    usd = (pin * a + (tot - pin) * b) / 1e6 + gemini_cap.search_fee(j)
    sp = json.loads(SPEND.read_text(encoding="utf-8")) if SPEND.exists() else {"usd": 0.0, "calls": 0}
    gemini_cap.add(sp, usd)
    sp["finder_usd"] = round(sp.get("finder_usd", 0) + usd, 4)
    sp["calls"] = sp.get("calls", 0) + 1
    SPEND.write_text(json.dumps(sp, indent=0), encoding="utf-8")
    out = "".join(p.get("text", "") for p in (j.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
    out = re.sub(r"^```\w*\s*|```\s*$", "", out.strip(), flags=re.M)
    i = out.find("key,artist")
    if i < 0:
        return []
    want = {r["key"] for r in rows}
    got = []
    for r in csv.DictReader(io.StringIO(out[i:])):
        k = (r.get("key") or "").strip()
        if k in want:
            got.append({c: (r.get(c) or "").strip() for c in COLS})
    return got


def main():
    if not GKEY:
        print("gemini channels: no GEMINI_API_KEY, skipping")
        return
    arts = {r["key"]: r for r in csv.DictReader(open(ARTS, encoding="utf-8"))}
    have = {k for k, a in arts.items() if a.get("channel_id")}
    answered, empty = set(), set()
    for f in sorted(OUTD.glob("*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            k = (r.get("key") or "").strip()
            if (r.get("channel_url") or r.get("channel_id") or "").strip() or "not an artist" in (r.get("note") or "").lower():
                answered.add(k)
            else:
                empty.add(k)
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    todo = []
    for f in sorted(INP.glob("*.csv")):
        for r in csv.DictReader(open(f, encoding="utf-8-sig")):
            k = r.get("key")
            if not k or k not in arts or k in have or k in answered:
                continue
            n = (done.get(k) or {}).get("n", 0)
            if n >= 2 or (n == 1 and k not in empty):
                continue  # asked by the API already; an empty answer gets one more try
            todo.append(r)
    # Philip (Dec 22): best-known and older artists first. Known = has a Wikipedia page, then more albums on Deezer;
    # older = active before 2010 (active_from, or the first release in the discography).
    def first_year(k):
        try:
            al = json.loads((ROOT / f"site/disco/{k}.json").read_text(encoding="utf-8")).get("al", [])
            ys = [x["d"][:4] for x in al if x.get("d")]
            return (min(ys) if ys else "9999"), len(al)
        except (OSError, ValueError):
            return "9999", 0
    def rank(r):
        y, n = first_year(r["key"])
        y = min(y, (r.get("active_from") or "9999")[:4])
        return (not r.get("wikipedia"), y >= "2010", -n)
    todo.sort(key=rank)
    print(f"gemini channels: {len(todo)} artists to ask")
    if not todo:
        return
    n_out = 1 + max([int(m.group(1)) for f in OUTD.glob("gemini-api-*.csv") if (m := re.search(r"gemini-api-(\d+)", f.name))] or [0])
    outp = OUTD / f"gemini-api-{n_out:02d}.csv"
    rows_out = []
    t0, reqs, found, stopped = time.time(), 0, 0, False
    for i in range(0, len(todo), PER):
        if time.time() - t0 > SECONDS or reqs >= MAXREQ:
            break
        if SPENT() >= BUDGET:
            print(f"  spending cap ${BUDGET:.0f} reached: stopping")
            stopped = True
            break
        chunk = todo[i:i + PER]
        try:
            got = ask(chunk)
        except RuntimeError as e:
            print("  stopped:", e)
            stopped = True
            break
        reqs += 1
        by = {g["key"]: g for g in got}
        for r in chunk:
            g = by.get(r["key"]) or {"key": r["key"], "artist": r.get("artist", ""), "channel_url": "", "channel_id": "", "kind": "", "confidence": "low", "note": "no answer"}
            g["note"] = ("api: " + g.get("note", "")).strip()
            rows_out.append(g)
            done[r["key"]] = {"n": (done.get(r["key"]) or {}).get("n", 0) + 1, "t": date.today().isoformat()}
            found += bool(g.get("channel_url") or g.get("channel_id"))
        with open(outp, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS)
            w.writeheader()
            w.writerows(rows_out)
        DONE.write_text(json.dumps(done, separators=(",", ":"), sort_keys=True), encoding="utf-8")
        time.sleep(GAP)
    print(f"gemini channels: {reqs} requests, {len(rows_out)} artists asked, {found} channels suggested -> {outp.name}; {len(todo) - len(rows_out)} left")
    # GitHub runs our schedules rarely, so a run that worked and has artists left starts the next one itself
    if reqs and not stopped and len(todo) > len(rows_out) and os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as fh:
            fh.write("MORE=1\n")


if __name__ == "__main__":
    main()
