"""Keep the repository small now that snapshots are taken every day.

Friday snapshots (the weekly chart) and the newest one stay whole. Every other day's snapshot is
cut down to a video id -> views map in data/daily/DATE.json.gz, which is all the daily and monthly
charts need, and maps older than 40 days are deleted.
Weekly (Friday) snapshots older than 36 months are deleted too: YouTube's derived-metrics policy lets us keep
view-count history for at most 36 calendar months.
"""
import gzip, json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
full = sorted((ROOT / "data/snapshots").glob("*.json"))
out = ROOT / "data/daily"
out.mkdir(exist_ok=True)
for p in full[:-1]:
    if date.fromisoformat(p.stem).weekday() == 4:
        continue
    s = json.loads(p.read_text(encoding="utf-8"))
    m = {v["id"]: v["v"] for vids in s["artists"].values() for v in vids}
    (out / f"{p.stem}.json.gz").write_bytes(gzip.compress(json.dumps(m, separators=(",", ":")).encode(), mtime=0))
    p.unlink()
    print("pruned", p.name)
latest = date.fromisoformat(full[-1].stem) if full else date.today()
for p in out.glob("*.json.gz"):
    if (latest - date.fromisoformat(p.name[:10])).days > 40:
        p.unlink()
cutoff = date(latest.year - 3, latest.month, min(latest.day, 28))
for p in sorted((ROOT / "data/snapshots").glob("*.json")):
    if date.fromisoformat(p.stem) < cutoff:
        p.unlink()
        print("removed (older than 36 months)", p.name)
