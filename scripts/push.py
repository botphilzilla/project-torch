"""Browser alerts with OneSignal web push (Philip, Dec 21). Skips until the GitHub secrets
ONESIGNAL_APP_ID and ONESIGNAL_REST_KEY exist (free OneSignal account; web push has no user cap).

  - Thursday chart drop: on the weekly chart run (Thursday 9 PM Central), everyone subscribed gets
    "The new TORCH Hot 100 is up: <No. 1 song> by <artist> is No. 1".
  - New song from an artist you follow: songs uploaded since the last run (site/data.json "fresh"), sent only to
    subscribers tagged a_<artist key> (the site adds the tag when they follow). At most 25 artists a run,
    one alert per song ever (data/push_sent.json).
"""
import json
import os
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
APP, KEY = os.environ.get("ONESIGNAL_APP_ID", ""), os.environ.get("ONESIGNAL_REST_KEY", "")
SITE = "https://torchcharts.com/"


def send(body):
    req = urllib.request.Request("https://api.onesignal.com/notifications", data=json.dumps({"app_id": APP, **body}).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Key " + KEY})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=30).read())
    except Exception as e:
        print("  push failed:", str(e)[:150])
        return None


def main():
    if not APP or not KEY:
        print("  no ONESIGNAL_APP_ID / ONESIGNAL_REST_KEY yet; no alerts sent")
        return
    data = json.loads((ROOT / "site/data.json").read_text(encoding="utf-8"))
    sp = ROOT / "data/push_sent.json"
    sent = json.loads(sp.read_text()) if sp.exists() else {}
    now = datetime.now(ZoneInfo("America/Chicago"))
    if "--chart" in sys.argv or (now.weekday() == 3 and now.hour >= 20):
        wk = data.get("asof", "")
        if sent.get("chart") != wk:
            top = (data.get("songs", {}).get("All") or [{}])[0]
            if top:
                send({"included_segments": ["Total Subscriptions"], "headings": {"en": "The new TORCH Hot 100 is up 🔥"},
                      "contents": {"en": f"No. 1 this week: {top.get('t', '')[:80]} by {top.get('a', '')}"}, "url": SITE + "#songs"})
                sent["chart"] = wk
    n = 0
    for x in data.get("fresh") or []:
        if n >= 25 or x.get("d", 99) > 2 or x["id"] in sent.get("songs", {}):
            continue
        r = send({"filters": [{"field": "tag", "key": "a_" + x["k"][:60], "relation": "=", "value": "1"}],
                  "headings": {"en": f"New from {x['a']}"}, "contents": {"en": x["t"][:120]},
                  "url": SITE + f"#song-{x['k']}.{x['id']}"})
        if r is not None:
            sent.setdefault("songs", {})[x["id"]] = now.date().isoformat()
            n += 1
    sent["songs"] = dict(sorted(sent.get("songs", {}).items(), key=lambda kv: kv[1])[-3000:])
    sp.write_text(json.dumps(sent, separators=(",", ":")), encoding="utf-8")
    print(f"  push: {n} new-song alerts sent")


if __name__ == "__main__":
    main()
