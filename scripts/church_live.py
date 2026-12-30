"""LIVE badges: which churches TORCH follows are streaming on YouTube right now, and how many people are watching.

Runs every 15 minutes around service times (.github/workflows/church-live.yml). Churches are never ranked against
each other: the site only shows "LIVE · N watching" next to a church's name. Each stream's viewers are also saved
(peak, average, start, end) in history.json for later reports.

How it stays cheap: each church's newest videos come from its free YouTube RSS feed; only new videos and ones that
are live or scheduled are sent to videos.list (1 quota unit per 50 videos). Without a feed, playlistItems (1 unit).
Needs YOUTUBE_API_KEY. Reads and writes the folder given as the first argument (state.json, live.json, history.json).
"""
import csv, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Nightly break (Philip, Dec 22): no checks from midnight until the start hour, California time (follows daylight
# saving). SUNDAY_START is its own setting so Sunday mornings can start earlier.
QUIET_TZ = "America/Los_Angeles"
WEEKDAY_START = 7  # 7 AM Pacific, Monday to Saturday
SUNDAY_START = 7  # 7 AM Pacific on Sundays
KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
API = "https://www.googleapis.com/youtube/v3/"
US = set()  # churches in the United States, for the America totals
UA = {"User-Agent": "TORCH charts (https://torchcharts.com)"}


def get(url, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as f:
        b = f.read()
    return b.decode("utf-8", "ignore") if raw else json.loads(b)


def churches():
    """church key -> YouTube channel id, from outlets.csv and the newest outlet snapshot."""
    rows = [r for r in csv.DictReader((ROOT / "data/outlets.csv").open(encoding="utf-8")) if r.get("section") == "churches"]
    # Directory-only churches (no weekly livestream found) are listed but not watched for live streams.
    dp = ROOT / "data/church_directory_only.txt"
    dir_only = {l.strip() for l in dp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if dp.exists() else set()
    rows = [r for r in rows if r["key"] not in dir_only]
    US.update(r["key"] for r in rows if r.get("country") == "United States")
    out = {r["key"]: r["youtube"].strip() for r in rows if r.get("youtube", "").strip().startswith("UC")}
    snaps = sorted((ROOT / "data/outlet_snapshots").glob("*.json"))
    if snaps:
        cur = json.loads(snaps[-1].read_text(encoding="utf-8")).get("outlets", {})
        for r in rows:
            cid = ((cur.get(r["key"]) or {}).get("yt") or {}).get("id")
            if cid and r["key"] not in out:
                out[r["key"]] = cid
    return out


def newest(cid):
    """The channel's newest video ids (RSS first, then the uploads playlist)."""
    import ytpause
    if ytpause.RSS:  # RSS paused (data/youtube_pause.json): uploads playlist only, 1 quota unit
        try:
            j = get(API + "playlistItems?" + urllib.parse.urlencode({"part": "contentDetails", "playlistId": "UU" + cid[2:], "maxResults": 8, "key": KEY}))
            return [i["contentDetails"]["videoId"] for i in j.get("items", [])]
        except Exception:  # noqa: BLE001
            return None
    try:
        x = get("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid, raw=True)
        ids = re.findall(r"<yt:videoId>([\w-]{11})</yt:videoId>", x)
        if ids:
            return ids[:8]
    except Exception:  # noqa: BLE001
        pass
    try:
        j = get(API + "playlistItems?" + urllib.parse.urlencode({"part": "contentDetails", "playlistId": "UU" + cid[2:], "maxResults": 8, "key": KEY}))
        return [i["contentDetails"]["videoId"] for i in j.get("items", [])]
    except Exception:  # noqa: BLE001
        return []


def main():
    d = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "live")
    d.mkdir(parents=True, exist_ok=True)
    if not KEY:
        print("church live: no YOUTUBE_API_KEY, skipped")
        return
    load = lambda n, e: json.loads((d / n).read_text(encoding="utf-8")) if (d / n).exists() else e  # noqa: E731
    from zoneinfo import ZoneInfo
    pt = datetime.now(ZoneInfo(QUIET_TZ))  # noqa: F841 (also used for due times below)
    if pt.hour < (SUNDAY_START if pt.weekday() == 6 else WEEKDAY_START):
        # Taking a break: clear every LIVE badge so none stays stuck overnight, and spend no YouTube quota.
        old = load("live.json", {})
        if old.get("live") or "quiet" not in old:
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            (d / "live.json").write_text(json.dumps({"asof": stamp, "quiet": True, "live": {}, "soon": old.get("soon", {}), "tot": {"us": 0, "us_n": 0, "all": 0, "all_n": 0}}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"church live: nightly break ({pt:%a %H:%M} Pacific), LIVE badges cleared, no checks")
        return
    state, hist = load("state.json", {}), load("history.json", {})
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    ch = churches()
    import ytpause
    chk = load("check.json", {})
    if ytpause.RSS:
        # Without RSS every look at a church's uploads costs a quota unit, so a church is looked at only when due:
        # around the times it has streamed before (from history.json, same weekday, from 40 minutes before to an
        # hour after, every half hour), and otherwise once a day (on Sundays every 3 hours in the morning, then every
        # 6, for churches with no Sunday history yet). Streams already found (live or scheduled) are still checked every run through videos.list,
        # so a LIVE badge is never left on after a stream ends.
        slots = {}
        for h in hist.values():
            try:
                t = datetime.fromisoformat(h["s"].replace("Z", "+00:00")).astimezone(ZoneInfo(QUIET_TZ))
            except (KeyError, ValueError):
                continue
            if h.get("last") and h.get("s") and h["last"] > h["s"] and (datetime.fromisoformat(h["last"].replace("Z", "+00:00")) - datetime.fromisoformat(h["s"].replace("Z", "+00:00"))) > timedelta(hours=10):
                continue
            slots.setdefault(h["k"], set()).add((t.weekday(), t.hour * 60 + t.minute))
        # Known stream times (Pacific weekday and minute) for churches added recently, until their own history exists.
        sp = ROOT / "data/church_slots.json"
        for k, l in (json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}).items():
            slots.setdefault(k, {(wd, m) for wd, m in l})
        on_air = {s["k"] for s in state.values() if s["s"] == "live"}  # videos.list follows these already
        nm = pt.hour * 60 + pt.minute
        def since(k):
            try:
                return (now - datetime.fromisoformat(chk[k].replace("Z", "+00:00"))).total_seconds() / 60
            except (KeyError, ValueError):
                return 10 ** 9
        def due(k):
            if k in on_air:
                return False
            near = any(wd == pt.weekday() and -40 <= nm - m <= 60 for wd, m in slots.get(k, ()))
            if near:
                return since(k) >= 25
            if pt.weekday() == 6 and not any(wd == 6 for wd, m in slots.get(k, ())):
                return since(k) >= (180 if pt.hour < 13 else 360)  # no Sunday stream seen yet: look more often
            return since(k) >= 24 * 60
        ch = {k: c for k, c in ch.items() if due(k)}
    with ThreadPoolExecutor(12) as ex:
        found = dict(zip(ch, ex.map(newest, ch.values())))
    for k, ids in found.items():
        if ids is not None:
            chk[k] = stamp
    failed = sum(ids is None for ids in found.values())
    if failed:
        print(f"church live: {failed} of {len(found)} upload lists not answered (quota or network)")
    found = {k: ids or [] for k, ids in found.items()}
    (d / "check.json").write_text(json.dumps(chk, sort_keys=True, indent=0), encoding="utf-8")
    todo = []
    for k, ids in found.items():
        for v in ids:
            s = state.get(v)
            if not s:
                state[v] = {"k": k, "s": "new", "c": stamp}
            if not s or s["s"] in ("new", "live", "upcoming"):
                todo.append(v)
    for v, s in state.items():  # live or soon-starting streams that dropped out of the feed
        if s["s"] in ("live", "upcoming") and v not in todo:
            todo.append(v)
    info = {}
    for i in range(0, len(todo), 50):
        try:
            j = get(API + "videos?" + urllib.parse.urlencode({"part": "snippet,liveStreamingDetails", "id": ",".join(todo[i:i + 50]), "key": KEY}))
        except Exception as e:  # noqa: BLE001
            print("church live: videos.list failed", e)
            continue
        for x in j.get("items", []):
            info[x["id"]] = x
    live, soon = {}, {}
    for v in todo:
        x, s = info.get(v), state[v]
        if not x:
            if s["s"] == "new":
                s["s"] = "none"
            continue
        sn, ls = x["snippet"], x.get("liveStreamingDetails") or {}
        b = sn.get("liveBroadcastContent", "none")
        started = ls.get("actualStartTime", "")
        loop = re.search(r"24/7|24-7|24 hours|nonstop|non-stop", sn.get("title", ""), re.I) or (
            started and datetime.fromisoformat(started.replace("Z", "+00:00")) < now - timedelta(hours=10))
        if b == "live" and loop:  # an always-on worship stream, not a service
            s.update({"s": "none", "c": stamp})
            continue
        if b == "live" and not ls.get("actualEndTime"):
            n = ls.get("concurrentViewers")
            n = int(n) if n is not None else None
            s.update({"s": "live", "c": stamp})
            cur = live.get(s["k"])
            if not cur or (n or 0) > (cur["n"] or 0):  # a church streaming twice: show the bigger stream
                live[s["k"]] = {"id": v, "t": sn.get("title", ""), "n": n, "s": ls.get("actualStartTime", "")}
            h = hist.setdefault(v, {"k": s["k"], "t": sn.get("title", ""), "s": ls.get("actualStartTime", stamp), "pk": 0, "sum": 0, "cnt": 0})
            if n is not None:
                h["pk"] = max(h["pk"], n)
                h["sum"] += n
                h["cnt"] += 1
            h["last"] = stamp
        elif b == "upcoming":
            at = ls.get("scheduledStartTime", "")
            s.update({"s": "upcoming", "c": stamp})
            # Scheduled streams that never started are dropped after a day
            try:
                if at and datetime.fromisoformat(at.replace("Z", "+00:00")) < now - timedelta(days=1):
                    s["s"] = "none"
            except ValueError:
                pass
            if at and s["s"] == "upcoming":
                t0 = datetime.fromisoformat(at.replace("Z", "+00:00"))
                if t0 < now + timedelta(hours=24) and (s["k"] not in soon or at < soon[s["k"]]["at"]):
                    soon[s["k"]] = {"id": v, "t": sn.get("title", ""), "at": at}
        else:
            s["s"] = "none"
            if v in hist and ls.get("actualEndTime"):
                hist[v]["e"] = ls["actualEndTime"]
    # Forget old finished videos so state.json stays small (they never come back into the 8 newest)
    cut = (now - timedelta(days=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
    state = {v: s for v, s in state.items() if s["s"] != "none" or s["c"] >= cut}
    for k in live:
        soon.pop(k, None)
    (d / "state.json").write_text(json.dumps(state, sort_keys=True, indent=0), encoding="utf-8")
    (d / "history.json").write_text(json.dumps(hist, ensure_ascii=False, sort_keys=True, indent=0), encoding="utf-8")
    # Grand totals (never per church): everyone watching church live right now, and each day's viewership count,
    # the sum of every stream's peak viewers that day (Central time), for the US and for all churches.
    tot = load("totals.json", {"pts": [], "days": {}})
    us = sum(l["n"] or 0 for k, l in live.items() if k in US)
    al = sum(l["n"] or 0 for l in live.values())
    tot["pts"] = [p for p in tot["pts"] if p[0] >= (now - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")]
    tot["pts"].append([stamp, us, sum(1 for k in live if k in US), al, len(live)])
    from zoneinfo import ZoneInfo
    ct = ZoneInfo("America/Chicago")
    days = {}
    for v, h in hist.items():
        try:
            t0 = datetime.fromisoformat(h["s"].replace("Z", "+00:00"))
            if h.get("last") and datetime.fromisoformat(h["last"].replace("Z", "+00:00")) - t0 > timedelta(hours=10):
                continue  # an always-on loop seen before loops were skipped
            day = t0.astimezone(ct).date().isoformat()
        except ValueError:
            continue
        x = days.setdefault(day, {"us": 0, "us_n": 0, "all": 0, "all_n": 0})
        x["all"] += h["pk"]
        x["all_n"] += 1
        if h["k"] in US:
            x["us"] += h["pk"]
            x["us_n"] += 1
    for p in tot["pts"]:  # the most people watching at once that day
        day = datetime.fromisoformat(p[0].replace("Z", "+00:00")).astimezone(ct).date().isoformat()
        if day in days:
            days[day]["us_max"] = max(days[day].get("us_max", 0), p[1])
            days[day]["all_max"] = max(days[day].get("all_max", 0), p[3])
    tot["days"] = days
    (d / "totals.json").write_text(json.dumps(tot, separators=(",", ":")), encoding="utf-8")
    (d / "live.json").write_text(json.dumps({"asof": stamp, "live": live, "soon": soon, "tot": {"us": us, "us_n": sum(1 for k in live if k in US), "all": al, "all_n": len(live)}}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"church live: {len(ch)} churches looked at, {len(todo)} videos checked, {len(live)} live now, {len(soon)} starting within 24h")


if __name__ == "__main__":
    main()
