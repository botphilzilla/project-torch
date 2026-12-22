"""Pack the small per-artist files for the deploy and count what is left. Cloudflare Pages takes 20,000 files on the free plan.

  site/disco/<key>.json (about 4,900 files) -> site/d/dk/<0-511>.json   {key: discography}
  site/xr/<key>.json    (about 1,400 files) -> site/d/xk/<0-127>.json   {key: extra releases}

The page asks for the pack first (loadDisco and loadXR in site/index.html) and falls back to the single file, so a local copy
works either way. The single files are the source kept in the repo, so they are only taken out of site/ with --deploy, which
the workflows pass after everything is saved. Run it last: other scripts read the single files.
A GitHub warning shows from 18,000 files; at 20,000 the run stops, because Cloudflare would refuse the deploy.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
WARN, LIMIT = 18000, 20000


def fnv(s):  # same as fnv() in site/index.html
    h = 0x811C9DC5
    for b in s.encode():
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def pack(src, out, n):
    files = sorted((SITE / src).glob("*.json"))
    if not files:
        return
    packs = defaultdict(dict)
    for f in files:
        packs[fnv(f.stem) % n][f.stem] = json.loads(f.read_text(encoding="utf-8"))
    (SITE / out).mkdir(parents=True, exist_ok=True)
    for i in range(n):  # every pack exists, so a miss is an empty answer and not a missing file
        (SITE / out / f"{i}.json").write_text(json.dumps(packs.get(i, {}), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if "--deploy" in sys.argv:
        for f in files:
            f.unlink()
    print(f"{src}: {len(files)} files -> {n} packs")


pack("disco", "d/dk", 512)
pack("xr", "d/xk", 128)
count = sum(1 for f in SITE.rglob("*") if f.is_file() and ".git" not in f.parts)
print(f"{count:,} files to deploy (Cloudflare Pages allows {LIMIT:,})")
if count >= LIMIT:
    sys.exit(f"::error::{count:,} files: over the Cloudflare Pages limit of {LIMIT:,}. Pack another folder in scripts/shard.py.")
if count >= WARN:
    print(f"::warning::{count:,} files: close to the Cloudflare Pages limit of {LIMIT:,}. Pack another folder in scripts/shard.py soon.")
