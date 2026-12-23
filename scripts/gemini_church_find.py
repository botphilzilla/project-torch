"""Find a recent full service video for churches in the setlist report that came with no video link (Philip, Dec 21:
"ask gemini api to get the set list"). Gemini (with Google Search) names each church's official YouTube channel and a
recent full worship service. Every answer is checked on YouTube (oEmbed): the video must exist and its channel name
must share a real word with the church's name, else it's dropped. Good finds go to:
  data/church_report.csv  (church-only row: church_report.py checks it again with the API and adds the church)
  data/gemini_extra_streams.csv  (gemini_setlists.py then reads the service for its song list)
Log: data/gemini_church_find.json. Uses the shared Gemini spend log and cap (data/gemini_spend.json).
"""
import sys as _s, os as _o
_s.path.insert(0, _o.path.dirname(_o.path.abspath(__file__)))
import csv, io, json, os, re, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = ROOT / "data/church_report_status.json"
REPORT = ROOT / "data/church_report.csv"
EXTRA = ROOT / "data/gemini_extra_streams.csv"
LOG = ROOT / "data/gemini_church_find.json"
SPEND = ROOT / "data/gemini_spend_churchfind.json"
import gemini_cap
SPENT = gemini_cap.spent  # this month, all Gemini jobs together
GKEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
BUDGET = gemini_cap.CAP  # monthly cap (scripts/gemini_cap.py)
STOP = {"church", "the", "of", "saint", "st", "first", "and", "ucc", "united", "baptist", "cathedral", "temple", "fellowship",
        "assembly", "god", "christ", "holy", "a", "at", "in", "community", "ministries", "methodist", "presbyterian", "orthodox"}

PROMPT = """For each church below, search the web and YouTube and find:
1. The church's OWN official YouTube channel (linked from the church website or social pages). Not a TV network,
   not a member's personal channel, not a different church with a similar name.
2. The URL of its most recent FULL worship service video on that channel (a whole service or Mass with music,
   ideally from December 2026). Not a short clip, not a sermon-only upload, not a concert.
If you can't find both with confidence, leave video_url empty. A wrong video is much worse than none.
Answer with ONLY CSV (no code fences), this header, one row per church, same order:
key,channel_url,video_url,service_date,confidence,note
Churches:
{rows}"""


def gemini(text):
    body = {"contents": [{"parts": [{"text": text}]}], "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0.1}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": GKEY})
    j = json.loads(urllib.request.urlopen(req, timeout=240).read())
    um = j.get("usageMetadata", {})
    tot, pin = um.get("totalTokenCount", 0), um.get("promptTokenCount", 0)
    usd = (pin * 1.50 + (tot - pin) * 9.00) / 1e6 + gemini_cap.search_fee(j)
    sp = json.loads(SPEND.read_text(encoding="utf-8")) if SPEND.exists() else {"usd": 0.0, "calls": 0}
    gemini_cap.add(sp, usd)
    sp["calls"] = sp.get("calls", 0) + 1
    SPEND.write_text(json.dumps(sp, indent=0), encoding="utf-8")
    out = "".join(p.get("text", "") for p in (j.get("candidates") or [{}])[0].get("content", {}).get("parts", []))
    return re.sub(r"^```\w*\s*|```\s*$", "", out.strip(), flags=re.M)


def vid(u):
    m = re.search(r"(?:v=|youtu\.be/|/live/|/shorts/|/embed/)([A-Za-z0-9_-]{11})", u or "")
    return m.group(1) if m else ""


def oembed(v):
    try:
        q = urllib.parse.urlencode({"url": f"https://www.youtube.com/watch?v={v}", "format": "json"})
        return json.loads(urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/oembed?" + q, headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read())
    except urllib.error.HTTPError as e:
        return {"embed_off": True} if e.code == 401 else None
    except Exception:
        return None


def words(s):
    return {w for w in re.findall(r"[a-z]+", (s or "").lower().replace("'", "")) if w not in STOP and len(w) > 2}


def main():
    import ytpause
    if ytpause.GEMINI_VIDEO:
        return ytpause.note("Gemini church video finder")
    if not GKEY:
        print("church find: no GEMINI_API_KEY, skipping")
        return
    if SPENT() >= BUDGET:
        print("church find: Gemini spend cap reached")
        return
    miss = [m for m in json.loads(STATUS.read_text(encoding="utf-8")).get("missing", []) if m.get("why") == "no video link"]
    rep = list(csv.DictReader(REPORT.open(encoding="utf-8", newline="")))
    info = {r["key"]: r for r in rep}
    log = json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}
    todo = [m for m in miss if m["key"] not in log or not log[m["key"]].get("ok") and log[m["key"]].get("tries", 0) < 2]
    if not todo:
        print("church find: nothing to look up")
        return
    rows = "\n".join(json.dumps({"key": m["key"], "name": m["name"], "city": m.get("city"), "state": m.get("state"),
                                 "denomination": (info.get(m["key"]) or {}).get("denomination", "")}, ensure_ascii=False) for m in todo)
    out = gemini(PROMPT.format(rows=rows))
    i = out.find("key,channel_url")
    ans = {r["key"].strip(): r for r in csv.DictReader(io.StringIO(out[i:]))} if i >= 0 else {}
    extra = EXTRA.read_text(encoding="utf-8") if EXTRA.exists() else "key,video,note\n"
    add_rep, add_ex = [], []
    for m in todo:
        a = ans.get(m["key"]) or {}
        v = vid(a.get("video_url"))
        e = {"tries": (log.get(m["key"]) or {}).get("tries", 0) + 1, "gemini": {k: (a.get(k) or "").strip() for k in ("channel_url", "video_url", "service_date", "confidence", "note")}}
        o = oembed(v) if v else None
        if not v:
            e["why"] = "Gemini found no service video"
        elif o is None:
            e["why"] = "video doesn't exist or is private"
        elif not o.get("embed_off") and not (words(o.get("author_name")) & words(m["name"])):
            e["why"] = f"video is on another channel ({o.get('author_name')})"
        elif (a.get("confidence") or "").strip().lower() == "low":
            e["why"] = "Gemini not sure"
        else:
            e.update(ok=1, video=v, channel=(o or {}).get("author_name", ""))
            r = info.get(m["key"]) or {}
            add_rep.append({"key": m["key"], "name": m["name"], "city": m.get("city", ""), "state": m.get("state", ""),
                            "denomination": r.get("denomination", ""), "video": v, "start": "0", "title": ""})
            if f"{m['key']},{v}" not in extra:
                add_ex.append(f"{m['key']},{v},Gemini found {e['gemini']['service_date'] or 'recent'} service (Dec 21)")
        log[m["key"]] = e
        print(f"  {m['name']}: {'OK ' + v if e.get('ok') else e['why']}")
    if add_rep:
        raw = REPORT.read_bytes().decode("utf-8")
        nl = "\r\n" if raw.rstrip("\n").endswith("\r") or "\r\n" in raw[-400:] else "\n"
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["key", "name", "city", "state", "denomination", "video", "start", "title"], lineterminator=nl)
        w.writerows(add_rep)
        with REPORT.open("a", encoding="utf-8", newline="") as f:
            if not raw.endswith("\n"):
                f.write(nl)
            f.write(buf.getvalue())
    if add_ex:
        with EXTRA.open("a", encoding="utf-8") as f:
            if not extra.endswith("\n"):
                f.write("\n")
            f.write("\n".join(add_ex) + "\n")
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"church find: {len(add_rep)} of {len(todo)} churches now have a service video")


if __name__ == "__main__":
    main()
