"""The Bible verses and topics behind each charting song.

Every night, for charting songs not read before:
  1. Gets the song's words from LRCLIB (lrclib.net, a free open lyrics database). The words are only read,
     never saved or shown on TORCH (copyright).
  2. Claude reads them and returns: is it really a song, a one-line summary in TORCH's own words, topics from a
     fixed list (TOPICS), and the Bible verses the song draws from, each with one line on why.
     Songs go out as one Message Batch (half price); its results are collected on the next run.
  3. Verified artists can confirm or replace their own song's verses on the song page (Supabase table
     song_scripture, supabase/scripture.sql). Those win over Claude's reading and show "Confirmed by the artist".
  4. Without ANTHROPIC_API_KEY only titles that name a passage ("Psalm 23", "John 3:16") are tagged.

Writes data/scripture.json (cache, by song) and site/scripture.json (what the site reads: verses + KJV text by
video id, topics, books). Verse text is the King James Version (public domain), data/bible/kjv.json.
Fix one song by hand: edit its entry in data/scripture.json and set "hand": 1 so it is never redone.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build import core, nrm  # noqa: E402
from producers import clean_title, title_ok  # noqa: E402

KEY = os.environ.get("ANTHROPIC_API_KEY", "").strip()
MODEL = os.environ.get("SCRIPTURE_MODEL", "claude-sonnet-5-5").strip()  # Philip, Dec 20: Sonnet 5.5 to save credits
EFFORT = os.environ.get("SCRIPTURE_EFFORT", "low").strip()
BUDGET = int(os.environ.get("SCRIPTURE_BUDGET", "1500"))      # songs sent to Claude per night
MAX_SECONDS = int(os.environ.get("SCRIPTURE_SECONDS", "900"))  # time for lyrics lookups per night
CACHE = ROOT / "data/scripture.json"
STATE = ROOT / "data/scripture_batch.json"
OUT = ROOT / "site/scripture.json"
SB_URL = "https://mdulvyiuzsvqwkppacwy.supabase.co"
SB_KEY = "sb_publishable_ybhfrueGMkgDCLbSmkkvxg_-ZxkR2AX"  # public key, same as in the site
UA = "TORCH charts (https://torchcharts.com)"

# (code, name, other names people type). Same order as data/bible/kjv.json.
BOOKS = [("GEN", "Genesis", "gen gn"), ("EXO", "Exodus", "ex exod"), ("LEV", "Leviticus", "lev lv"), ("NUM", "Numbers", "num nm"),
         ("DEU", "Deuteronomy", "deut dt"), ("JOS", "Joshua", "josh"), ("JDG", "Judges", "judg"), ("RUT", "Ruth", "ru"),
         ("1SA", "1 Samuel", "1sam isamuel"), ("2SA", "2 Samuel", "2sam iisamuel"), ("1KI", "1 Kings", "1kgs ikings"), ("2KI", "2 Kings", "2kgs iikings"),
         ("1CH", "1 Chronicles", "1chr"), ("2CH", "2 Chronicles", "2chr"), ("EZR", "Ezra", ""), ("NEH", "Nehemiah", "neh"),
         ("EST", "Esther", "esth"), ("JOB", "Job", ""), ("PSA", "Psalms", "psalm ps psa salmo salmos psaume"), ("PRO", "Proverbs", "prov proverbios"),
         ("ECC", "Ecclesiastes", "eccl"), ("SNG", "Song of Solomon", "songofsongs song"), ("ISA", "Isaiah", "isa isaias"), ("JER", "Jeremiah", "jer jeremias"),
         ("LAM", "Lamentations", "lam"), ("EZK", "Ezekiel", "ezek"), ("DAN", "Daniel", "dan"), ("HOS", "Hosea", "hos"),
         ("JOL", "Joel", ""), ("AMO", "Amos", ""), ("OBA", "Obadiah", "obad"), ("JON", "Jonah", ""),
         ("MIC", "Micah", "mic"), ("NAM", "Nahum", "nah"), ("HAB", "Habakkuk", "hab"), ("ZEP", "Zephaniah", "zeph"),
         ("HAG", "Haggai", "hag"), ("ZEC", "Zechariah", "zech"), ("MAL", "Malachi", "mal"), ("MAT", "Matthew", "matt mt mateo"),
         ("MRK", "Mark", "mk marcos"), ("LUK", "Luke", "lk lucas"), ("JHN", "John", "jn juan"), ("ACT", "Acts", "hechos"),
         ("ROM", "Romans", "rom romanos"), ("1CO", "1 Corinthians", "1cor"), ("2CO", "2 Corinthians", "2cor"), ("GAL", "Galatians", "gal"),
         ("EPH", "Ephesians", "eph"), ("PHP", "Philippians", "phil"), ("COL", "Colossians", "col"), ("1TH", "1 Thessalonians", "1thess"),
         ("2TH", "2 Thessalonians", "2thess"), ("1TI", "1 Timothy", "1tim"), ("2TI", "2 Timothy", "2tim"), ("TIT", "Titus", ""),
         ("PHM", "Philemon", "phlm"), ("HEB", "Hebrews", "heb"), ("JAS", "James", "jas"), ("1PE", "1 Peter", "1pet"),
         ("2PE", "2 Peter", "2pet"), ("1JN", "1 John", "1jn"), ("2JN", "2 John", "2jn"), ("3JN", "3 John", "3jn"),
         ("JUD", "Jude", ""), ("REV", "Revelation", "rev revelations apocalipsis")]
CODES = [b[0] for b in BOOKS]

# The fixed topic list fans browse by. Change names freely; the slug is made from the name.
TOPICS = ["Worship & Praise", "God's Love", "Grace", "Salvation", "The Cross", "The Blood of Jesus", "Resurrection",
          "Christmas & the Birth of Jesus", "The Name of Jesus", "Holy Spirit", "Faithfulness of God", "Trust", "Hope",
          "Peace", "Joy", "Thankfulness", "Healing", "Fear & Anxiety", "Depression & Mental Health", "Grief & Loss",
          "Suffering & Trials", "Strength", "Perseverance", "Provision", "Deliverance & Freedom", "Forgiveness",
          "Repentance", "Redemption", "Surrender", "Prayer", "Identity in Christ", "Purpose & Calling", "Holiness",
          "Sin & Temptation", "Spiritual Warfare", "Doubt & Questions", "Heaven & Eternity", "The Return of Jesus",
          "The Kingdom of God", "Evangelism & Mission", "Justice & the Poor", "The Church & Unity", "Family & Marriage",
          "Testimony", "Revival", "Creation", "God's Sovereignty", "Comfort", "Celebration", "Majesty & Holiness of God"]

SYSTEM = f"""You help TORCH, a Christian music chart site, show fans the Bible passages behind each song and let them find songs by verse or topic.

You get one song: artist, title, and usually its words. Return:
- is_song: false when this is not a song (a sermon, talk, interview, podcast, trailer, instrumental with no words, a full album or medley over 20 minutes). Then leave the other fields empty.
- summary: one plain sentence (at most 25 words) saying what the song is about, in your own words. Never quote more than four words of the lyrics.
- topics: 1 to 4 topics from this list only, the strongest first: {", ".join(TOPICS)}.
- verses: 1 to 5 Bible passages the song clearly draws from, strongest first. Use a passage only when a line quotes it, paraphrases it, retells it, or is plainly built on it (for example "the Lord is my shepherd" is Psalm 23:1, "way maker, miracle worker" is Isaiah 43:16-19, a Christmas song about the angels is Luke 2:8-14). Do not pad the list with verses that only share a general theme. Give the smallest range that fits (at most 8 verses): book as its 3-letter code, chapter, verse, and to (the last verse, same as verse for one verse). why: one short sentence on how the song uses it, no lyric quotes over four words.

Songs can be in any language; answer in English. If no words are given and you do not know this exact song's words, return is_song true with empty topics and verses and an empty summary. Never guess verses for a song you do not know."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["is_song", "summary", "topics", "verses"],
          "properties": {
              "is_song": {"type": "boolean"},
              "summary": {"type": "string"},
              "topics": {"type": "array", "items": {"type": "string", "enum": TOPICS}},
              "verses": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                    "required": ["book", "chapter", "verse", "to", "why"],
                                                    "properties": {"book": {"type": "string", "enum": CODES},
                                                                   "chapter": {"type": "integer"}, "verse": {"type": "integer"},
                                                                   "to": {"type": "integer"}, "why": {"type": "string"}}}}}}


def get(url, headers=None, tries=3):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    for a in range(tries):
        try:
            return json.loads(urllib.request.urlopen(req, timeout=20).read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(1 + 2 * a)
        except Exception:
            time.sleep(1 + 2 * a)
    return None


def charting():
    """Every song on any chart in site/data.json, one entry per song (merged uploads share one)."""
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    out = {}

    def walk(o):
        if isinstance(o, dict):
            if "id" in o and "t" in o and "k" in o and "a" in o:
                key = o.get("mid") or f"m:{o['k']}:{core(o) or o['id']}"
                e = out.setdefault(key, {"k": o["k"], "a": o["a"], "t": o["t"], "ids": set(), "ln": o.get("ln", ""), "sc": 0})
                e["ids"].update(o.get("ids") or [o["id"]])
                e["sc"] = max(e["sc"], o.get("sc") or 0, o.get("v") or 0)
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(D)
    return out


def everything(songs):
    """Add every other song on the site (site/search.json, one entry per song) to the charting ones (Philip, Dec 21)."""
    f = ROOT / "site/search.json"
    if not f.exists():
        return songs
    D = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    A = {x["k"]: x for x in D.get("index", [])}
    for vid, t, k, v, *_ in json.loads(f.read_text(encoding="utf-8")):
        if k not in A:
            continue
        a = A[k]["a"]
        key = f"m:{k}:{core({'a': a, 't': t}) or vid}"
        if key in songs and not songs[key].get("cat"):
            songs[key]["ids"].add(vid)
            continue
        e = songs.setdefault(key, {"k": k, "a": a, "t": t, "ids": set(), "ln": A[k].get("l", ""), "sc": 0, "cat": 1})
        e["ids"].add(vid)
        e["sc"] = max(e["sc"], v or 0)
    return songs


def lyrics(a, t):
    """Plain words for the song from LRCLIB, or "" when none match the artist and title."""
    title = clean_title({"a": a, "t": t})
    want = nrm(title)
    if not want:
        return ""
    for q in ({"track_name": title, "artist_name": a}, {"q": f"{a} {title}"}):
        res = get("https://lrclib.net/api/search?" + urllib.parse.urlencode(q)) or []
        for r in res:
            if r.get("instrumental") or not r.get("plainLyrics"):
                continue
            ra = nrm(r.get("artistName", ""))
            if title_ok(nrm(r.get("trackName", "")), want) and (nrm(a)[:5] in ra or ra[:5] in nrm(a)):
                return r["plainLyrics"].strip()
    return ""


REF = None


def title_refs(t):
    """Passages named in a title, like "Psalm 23" or "(Isaiah 40:31)"."""
    global REF
    if REF is None:
        names = {}
        for i, (c, n, alt) in enumerate(BOOKS):
            for x in [n, c] + alt.split():
                names[nrm(x)] = i
        alts = sorted({re.escape(n) for c, n, alt in BOOKS} | {re.escape(x) for c, n, alt in BOOKS for x in alt.split() if len(x) > 3}, key=len, reverse=True)
        REF = (names, re.compile(r"\b(" + "|".join(alts) + r")\.?\s+(\d{1,3})(?:\s*[:;]\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?)?\b", re.I))
    names, rx = REF
    out = []
    for m in rx.finditer(t):
        b = names.get(nrm(m.group(1)))
        if b is None:
            continue
        ch = int(m.group(2))
        v = int(m.group(3) or 0)
        out.append({"book": CODES[b], "chapter": ch, "verse": v or 1, "to": int(m.group(4) or v or 0) or None, "why": "Named in the song's title."})
    return out


SERMONS = ROOT / "data/sermons.json"
HAND_SERMONS = ROOT / "data/sermon_refs.csv"  # id,refs (refs like "John 3:16-21; Psalm 23") to add or fix by hand


def sermon_refs(t, bible):
    """Passages a sermon title names. A whole chapter ("Romans 8") is kept as verse 0."""
    out = []
    for r in title_refs(t):
        b = CODES.index(r["book"])
        if r["chapter"] > len(bible[b]):
            continue
        n = len(bible[b][r["chapter"] - 1])
        whole = r["to"] is None
        v, to = r["verse"], r["to"] or r["verse"]
        if whole:
            v = to = 0
        else:
            v, to = min(v, n), max(min(to, n), min(v, n))
        x = [b, r["chapter"], v, to]
        if x not in out:
            out.append(x)
    return out[:6]


TS_RX = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?![\d:])")
READ_RX = re.compile(r"(?i)scripture|reading|lectura|leitura|text\b|passage|bible|biblia|bíblia|word of god|sermon|message|mensaje|mensagem|preaching|predica")


def desc_marks(d, bible):
    """Chapter marks in a video description, like "24:10 Scripture reading" or "Romans 8 - 31:05"."""
    out = []
    for ln in (d or "").splitlines()[:120]:
        ms = list(TS_RX.finditer(ln))
        if not ms:
            continue
        m = ms[0] if ms[0].start() < 4 else ms[-1]  # "24:10 Romans 8:28" or "Romans 8:28 - 31:05"
        h, mi, se = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
        if se > 59 or (h and mi > 59):
            continue
        sec = h * 3600 + mi * 60 + se
        refs = sermon_refs(ln[:m.start()] + " " + ln[m.end():], bible)
        out.append((sec, refs[0] if refs else None, ln))
    return out


def describe(cache):
    """Fetch YouTube descriptions for church videos that don't have one yet (videos.list, 1 unit per 50).
    Needs YOUTUBE_API_KEY; without it, sermons keep title-only passages and no start times."""
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    todo = [v for v, c in cache.items() if "d" not in c][:1500]
    if not key or not todo:
        return
    for i in range(0, len(todo), 50):
        ids = todo[i:i + 50]
        url = "https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode({"part": "snippet", "id": ",".join(ids), "key": key})
        try:
            with urllib.request.urlopen(url, timeout=30) as f:
                items = json.load(f).get("items", [])
        except Exception as e:  # noqa: BLE001
            print("scripture: descriptions failed", e)
            return
        got = {x["id"]: x["snippet"].get("description", "") for x in items}
        for v in ids:
            cache[v]["d"] = got.get(v, "")[:3000]


def sermons(bible):
    """Every church video seen in the nightly outlet snapshots, kept forever in data/sermons.json, with
    the passages its title names (or ones added by hand in data/sermon_refs.csv)."""
    import csv
    rows = list(csv.DictReader((ROOT / "data/outlets.csv").open(encoding="utf-8")))
    ch = {r["key"]: r["name"] for r in rows if r.get("section") == "churches"}
    cache = json.loads(SERMONS.read_text(encoding="utf-8")) if SERMONS.exists() else {}
    snaps = sorted((ROOT / "data/outlet_snapshots").glob("*.json"))
    if snaps:
        cur = json.loads(snaps[-1].read_text(encoding="utf-8"))
        for k, r in cur.get("outlets", {}).items():
            if k not in ch:
                continue
            for v in ((r.get("yt") or {}).get("vids") or []):
                c = cache.setdefault(v["id"], {})
                c.update({"k": k, "t": v["t"], "p": v.get("p", ""), "v": v.get("v", 0)})
    describe(cache)
    hand = {}
    if HAND_SERMONS.exists():
        for r in csv.DictReader(HAND_SERMONS.open(encoding="utf-8")):
            refs = []
            for part in (r.get("refs") or "").split(";"):
                refs += sermon_refs(part.strip(), bible)
            hand[r["id"].strip()] = refs
    # A passage in nearly every description from one church is boilerplate (a church motto verse), not the sermon text
    from collections import Counter
    per, seen = Counter(), Counter()
    for c in cache.values():
        if c.get("d"):
            per[c.get("k")] += 1
            for r in {tuple(x[:2]) for x in sermon_refs(c["d"], bible)}:
                seen[(c.get("k"), r)] += 1
    boiler = {kr for kr, n in seen.items() if n >= 3 and n >= 0.4 * per[kr[0]]}
    out = {}
    for vid, c in cache.items():
        if c.get("k") not in ch:
            continue
        src = "hand" if vid in hand else "title"
        refs = hand.get(vid) if vid in hand else sermon_refs(c.get("t", ""), bible)
        marks = desc_marks(c.get("d", ""), bible)  # [(seconds, ref or None, line)]
        if not refs and vid not in hand:  # no passage in the title: take the ones the description names
            refs = [r for _, r, _ in marks if r][:6] or sermon_refs(" ".join(c.get("d", "").splitlines()[:3]), bible)
            refs = [r for r in refs if (c["k"], tuple(r[:2])) not in boiler]
            src = "description" if refs else src
        refs = [list(r[:4]) for r in refs]
        for r in refs:  # start time: a chapter mark naming this passage, else a "Scripture reading" mark
            hit = next((t for t, m, _ in marks if m and m[0] == r[0] and m[1] == r[1]), None)
            if hit is None:
                hit = next((t for t, m, ln in marks if not m and READ_RX.search(ln)), None)
            if hit:
                r.append(hit)
        c["r"] = refs
        if refs:
            out[vid] = {"k": c["k"], "n": ch[c["k"]], "t": c["t"], "p": c.get("p", ""), "v": c.get("v", 0), "r": refs, "src": src}
    SERMONS.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    return out


def clean(res, bible):
    """Keep only verses that exist in the KJV and topics from the list."""
    vs = []
    for v in (res.get("verses") or [])[:5]:
        if v.get("book") not in CODES:
            continue
        b = CODES.index(v["book"])
        ch, a = int(v.get("chapter") or 0), int(v.get("verse") or 0)
        if not (1 <= ch <= len(bible[b])):
            continue
        n = len(bible[b][ch - 1])
        to = v.get("to")
        if to is None:  # a whole chapter named in a title: show its first 6 verses
            a, to = 1, min(n, 6)
        to = int(to or a)
        if not (1 <= a <= n):
            continue
        to = max(a, min(to, n, a + 7))
        vs.append({"book": v["book"], "chapter": ch, "verse": a, "to": to, "why": (v.get("why") or "")[:220]})
    return {"song": bool(res.get("is_song", True)), "sum": (res.get("summary") or "")[:240],
            "tp": [t for t in (res.get("topics") or []) if t in TOPICS][:4], "v": vs}


def supabase_edits():
    """Artist-confirmed verses from the song_scripture table (public read)."""
    rows = get(f"{SB_URL}/rest/v1/song_scripture?select=artist_key,song_id,verses,topics,note,updated_at",
               {"apikey": SB_KEY, "Authorization": "Bearer " + SB_KEY}, tries=2)
    return rows if isinstance(rows, list) else []


def version_texts(X):
    """Same verses as "text" in each other Bible version (site/bible/<code>/text.json), so song pages and the verse
    of the day can quote the visitor's chosen version (BSB etc.). Verses a version lacks fall back to the KJV on the site."""
    for d in sorted((ROOT / "site/bible").iterdir()):
        if not (d.is_dir() and (d / "0.json").exists()):
            continue
        books, out = {}, {}
        for k in X:
            b, c, v = (int(n) for n in k.split("."))
            if b not in books:
                books[b] = json.loads((d / f"{b}.json").read_text(encoding="utf-8")) if (d / f"{b}.json").exists() else []
            try:
                t = books[b][c - 1][v - 1]
            except IndexError:
                t = ""
            if t:
                out[k] = t
        (d / "text.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    bible = json.loads((ROOT / "data/bible/kjv.json").read_text(encoding="utf-8"))
    songs = everything(charting())
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    today = date.today().isoformat()
    client = None
    if KEY:
        import anthropic
        client = anthropic.Anthropic()

    # 1. Collect last night's batch.
    got = 0
    if client and state.get("id"):
        b = client.messages.batches.retrieve(state["id"])
        if b.processing_status == "ended":
            for r in client.messages.batches.results(state["id"]):
                key = state["keys"].get(r.custom_id)
                if not key:
                    continue
                if r.result.type != "succeeded":
                    continue
                msg = r.result.message
                if msg.stop_reason != "end_turn":
                    cache[key] = {"err": msg.stop_reason, "d": today}
                    continue
                text = next((x.text for x in msg.content if x.type == "text"), "")
                try:
                    res = json.loads(text)
                except ValueError:
                    continue
                meta = state.get("meta", {}).get(r.custom_id, {})
                cache[key] = {**clean(res, bible), "src": "ai", "ly": meta.get("ly", 0), "m": MODEL, "d": today}
                got += 1
            state = {}
        else:
            print(f"scripture: batch {state['id']} still {b.processing_status}")

    # 2. Send tonight's songs (biggest first), unless a batch is still running.
    sent = 0
    if client and not state.get("id"):
        from datetime import timedelta
        import csv
        retry = (date.today() - timedelta(days=30)).isoformat()
        # Never pay to read songs by artists removed in an audit or on the never-add list, even if today's charts still show them
        live = {r["key"] for r in csv.DictReader((ROOT / "data/artists.csv").open(encoding="utf-8"))}
        skipf = ROOT / "data/discover_skip.txt"
        never = {nrm(l) for l in skipf.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if skipf.exists() else set()
        songs = {k: s for k, s in songs.items()
                 if (s.get("k") in live or str(s.get("k", "")).startswith("x-")) and nrm(s.get("a", "")) not in never}
        todo = sorted((k for k in songs if k not in cache or (cache[k].get("src") == "title" and not cache[k].get("hand") and cache[k].get("nl", "") < retry)
                       or (cache[k].get("src") == "nolyrics" and cache[k].get("d", "") < retry)),
                      key=lambda k: -songs[k]["sc"])[:BUDGET]
        reqs, keys, meta, t0 = [], {}, {}, time.time()
        # Look up words a few songs at a time (LRCLIB is slow one by one), until the time runs out.
        from concurrent.futures import ThreadPoolExecutor
        found = {}
        with ThreadPoolExecutor(6) as ex:
            for j in range(0, len(todo), 60):
                if time.time() - t0 > MAX_SECONDS:
                    break
                part = todo[j:j + 60]
                for key, w in zip(part, ex.map(lambda k: lyrics(songs[k]["a"], songs[k]["t"]), part)):
                    found[key] = w
        for i, key in enumerate(todo):
            if key not in found:
                break
            s = songs[key]
            words = found[key]
            if not words:  # no lyrics online: don't pay to guess; look again in 30 days (Philip, Dec 20)
                if cache.get(key, {}).get("src") == "title":  # keep the passage its title names
                    cache[key]["nl"] = today
                else:
                    cache[key] = {"song": True, "sum": "", "tp": [], "v": [], "src": "nolyrics", "d": today}
                continue
            cid = f"s{i}"
            keys[cid] = key
            meta[cid] = {"ly": 1 if words else 0}
            body = f"Artist: {s['a']}\nYouTube title: {s['t']}\nLanguage: {s['ln'] or 'unknown'}\n\n" + (f"Words:\n{words}" if words else "Words: not found. Answer only if you know this exact song's words.")
            reqs.append({"custom_id": cid, "params": {
                "model": MODEL, "max_tokens": 8000,
                "system": [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}],
                "output_config": {"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
                "messages": [{"role": "user", "content": body}]}})
        if reqs:
            b = client.messages.batches.create(requests=reqs)
            state = {"id": b.id, "sent": today, "keys": keys, "meta": meta}
            sent = len(reqs)

    # 3. Titles that name a passage (free, works without a key).
    for key, s in songs.items():
        if key in cache:
            continue
        refs = title_refs(s["t"])
        if refs:
            cache[key] = {**clean({"is_song": True, "verses": refs}, bible), "src": "title", "d": today}

    # 4. Artist-confirmed verses win.
    by_id = {i: key for key, s in songs.items() for i in s["ids"]}
    for e in supabase_edits():
        key = by_id.get(e.get("song_id")) or next((k for k, c in cache.items() if e.get("song_id") in c.get("ids", [])), None)
        if not key:
            continue
        c = cache.get(key, {})
        vs = clean({"verses": e.get("verses") or [], "topics": e.get("topics") or []}, bible)
        c.update({"song": True, "v": vs["v"], "src": "artist", "d": (e.get("updated_at") or today)[:10]})
        if vs["tp"]:
            c["tp"] = vs["tp"]
        if e.get("note"):
            c["note"] = str(e["note"])[:300]
        cache[key] = c

    # Songs read but no longer charting: find their videos in the artist's own page file.
    for key, c in cache.items():
        if c.get("ids") or key in songs or not key.startswith("m:"):
            continue
        k = key.split(":")[1]
        f = ROOT / "site/artists" / f"{k}.json"
        if not f.exists():
            continue
        try:
            P = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        ids = [x["id"] for x in P.get("songs", []) if x.get("id") and f"m:{k}:{core({'a': P.get('a', ''), 't': x.get('t', '')}) or x['id']}" == key]
        if ids:
            c["ids"] = ids
            x = next(x for x in P["songs"] if x["id"] == ids[0])
            c.update({"k": k, "a": P.get("a", ""), "t": x.get("t", ""), "sc": c.get("sc") or x.get("v", 0)})

    # Remember which videos each song is, so a song that leaves the charts keeps its verses on its page.
    for key, s in songs.items():
        if key in cache:
            cache[key]["ids"] = sorted(set(cache[key].get("ids", [])) | s["ids"])
            cache[key].update({"k": s["k"], "a": s["a"], "t": s["t"], "sc": s["sc"]})

    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    if state:
        STATE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    elif STATE.exists():
        STATE.unlink()

    # 5. Site file: by video id, with the KJV words of every verse used.
    S, X = {}, {}
    import csv  # artists removed from data/artists.csv (audit) drop off the Bible pages too
    live = {r["key"] for r in csv.DictReader((ROOT / "data/artists.csv").open(encoding="utf-8"))}
    for key, c in cache.items():
        if not c.get("song", True) or not (c.get("v") or c.get("tp")):
            continue
        if c.get("k") and c["k"] not in live and not c["k"].startswith("x-"):
            continue
        row = {"tp": [TOPICS.index(t) for t in c.get("tp", []) if t in TOPICS], "v": [], "s": c.get("sum", ""), "src": c.get("src", "ai"),
               "k": c.get("k", ""), "a": c.get("a", ""), "t": c.get("t", ""), "sc": c.get("sc", 0)}
        if c.get("note"):
            row["n"] = c["note"]
        for v in c.get("v", []):
            b = CODES.index(v["book"])
            row["v"].append([b, v["chapter"], v["verse"], v["to"], v.get("why", "")])
            for n in range(v["verse"], v["to"] + 1):
                X[f"{b}.{v['chapter']}.{n}"] = bible[b][v["chapter"] - 1][n - 1]
        ids = c.get("ids") or []
        if ids and ids[0] in S and isinstance(S[ids[0]], dict):
            continue
        if ids:
            S[ids[0]] = row
            for i in ids[1:]:
                S[i] = ids[0]  # other uploads of the same song point to the first
    SM = sermons(bible)
    for r in SM.values():
        for b, c, v, to, *_ in r["r"]:
            for n in range(v, to + 1):
                if v:
                    X[f"{b}.{c}.{n}"] = bible[b][c - 1][n - 1]
    OUT.write_text(json.dumps({"asof": today, "sermons": SM, "books": [[c, n, len(bible[i]), alt] for i, (c, n, alt) in enumerate(BOOKS)],
                               "topics": TOPICS, "songs": S, "text": X}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    version_texts(X)
    tagged = sum(1 for c in cache.values() if c.get("v"))
    print(f"scripture: {got} songs read by Claude from last batch, {sent} sent tonight, {tagged} songs with verses, "
          f"{len(S)} video ids on the site, {len(SM)} sermons with a passage" + ("" if KEY else " (no ANTHROPIC_API_KEY: titles only)"))


def todo(n, path):
    """For tagging inside a Claude chat (no API key): the next n songs not read yet, biggest first, with their words."""
    songs = charting()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    keys = sorted((k for k in songs if k not in cache or cache[k].get("src") == "title"), key=lambda k: -songs[k]["sc"])[:n]
    out = []
    for k in keys:
        s = songs[k]
        out.append({"key": k, "a": s["a"], "t": s["t"], "ln": s["ln"], "words": lyrics(s["a"], s["t"])})
    Path(path).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(out)} songs written to {path} ({sum(1 for x in out if x['words'])} with words); {len(songs) - len(cache)} songs not read yet")


def add(path, model="claude-in-thread"):
    """Merge answers written in a Claude chat: a JSON list of {key, is_song, summary, topics, verses, ly}."""
    bible = json.loads((ROOT / "data/bible/kjv.json").read_text(encoding="utf-8"))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    n = 0
    for r in json.loads(Path(path).read_text(encoding="utf-8")):
        if cache.get(r["key"], {}).get("hand") or cache.get(r["key"], {}).get("src") == "artist":
            continue
        bad = [t for t in r.get("topics", []) if t not in TOPICS]
        if bad:
            print("unknown topics", r["key"], bad)
        cache[r["key"]] = {**cache.get(r["key"], {}), **clean(r, bible), "src": "ai", "ly": r.get("ly", 0), "m": model, "d": date.today().isoformat()}
        n += 1
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    print(f"{n} songs added; {len(cache)} in cache")


def bible_files():
    """site/bible/<n>.json: one KJV book per file, for the Bible reader."""
    bible = json.loads((ROOT / "data/bible/kjv.json").read_text(encoding="utf-8"))
    d = ROOT / "site/bible"
    d.mkdir(exist_ok=True)
    for i, b in enumerate(bible):
        (d / f"{i}.json").write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "todo":
        todo(int(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == "add":
        add(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "bible":
        bible_files()
    else:
        main()
