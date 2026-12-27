"""Keeps the church LIVE check going through service times (Philip, Dec 27).

GitHub skips most "every 15 minutes" timer runs: on Sunday Dec 27 only 2 of about 70 started, both before 7 AM Pacific,
so no LIVE badge showed all morning. One run now stays on during the service windows below: it checks every 15
minutes, saves each result to the "live" branch, and hands over to a new run before GitHub's 6-hour limit.
A run that starts before the Sunday window waits for it. Outside the windows it checks once and ends, as before.
Usage: python scripts/church_live_loop.py live   (YOUTUBE_API_KEY, GITHUB_TOKEN, GITHUB_REPOSITORY)
"""
import json, os, shutil, subprocess, sys, time, urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from church_live import QUIET_TZ, SUNDAY_START

# Pacific weekday (Monday = 0) -> start and end hour
WINDOWS = {6: (SUNDAY_START, 22), 2: (14, 20), 5: (12, 17)}
STEP = 15 * 60
MAX_RUN = 5.4 * 3600  # GitHub stops a job at 6 hours


def in_window(t):
    w = WINDOWS.get(t.weekday())
    return bool(w) and w[0] <= t.hour < w[1]


def wait_for_window(t, left):
    """Seconds until today's window opens, or 0 when it is open, over, or too far off for this run."""
    w = WINDOWS.get(t.weekday())
    if not w or t.hour >= w[0]:
        return 0
    s = (t.replace(hour=w[0], minute=0, second=0, microsecond=0) - t).total_seconds()
    return s if s < left else 0


def save(d):
    shutil.rmtree(d / ".git", ignore_errors=True)  # one commit, history not kept
    url = f"https://x-access-token:{os.environ['GITHUB_TOKEN']}@github.com/{os.environ['GITHUB_REPOSITORY']}.git"
    for c in (["init", "-q", "-b", "live"], ["config", "user.name", "torch-bot"],
              ["config", "user.email", "torch-bot@users.noreply.github.com"], ["add", "-A"],
              ["commit", "-qm", f"Church live {datetime.utcnow():%Y-%m-%dT%H:%M:%SZ}"]):
        subprocess.run(["git", *c], cwd=d, check=True)
    for n in range(3):
        if subprocess.run(["git", "push", "-q", "-f", url, "live"], cwd=d).returncode == 0:
            return True
        time.sleep(5 * (n + 1))
    return False


def check(d):
    ok = subprocess.run([sys.executable, str(Path(__file__).with_name("church_live.py")), str(d)]).returncode == 0
    return save(d) and ok


def hand_over():
    """Start the next run (it waits until this one ends: the workflow allows one at a time)."""
    r = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/church-live.yml/dispatches",
        data=json.dumps({"ref": "main"}).encode(), method="POST",
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Accept": "application/vnd.github+json"})
    urllib.request.urlopen(r, timeout=30).close()
    print("church live: handed over to the next run")


def main():
    d, t0, ok = Path(sys.argv[1]), time.time(), True
    now = lambda: datetime.now(ZoneInfo(QUIET_TZ))  # noqa: E731
    left = lambda: MAX_RUN - (time.time() - t0)  # noqa: E731
    ok = check(d)
    s = wait_for_window(now(), left())
    if s:
        print(f"church live: waiting {s / 60:.0f} minutes for service times", flush=True)
        time.sleep(s + 5)
        ok = check(d)
    while in_window(now()):
        if left() < STEP:
            hand_over()
            break
        time.sleep(STEP)
        ok = check(d)
        sys.stdout.flush()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
