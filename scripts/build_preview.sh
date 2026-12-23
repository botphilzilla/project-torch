#!/usr/bin/env bash
# Build everything the V2 site needs into site/ from the data already saved in the repo. No API keys, no snapshots.
set -e
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3}
mkdir -p site/videos
git fetch -q --depth=1 origin videos && git archive FETCH_HEAD | tar -x -C site/videos || echo "no video lists, continuing"
$PY scripts/build.py && $PY scripts/build_media.py
for s in similar embed appears new_releases records totals home_digest seo; do $PY "scripts/$s.py" || echo "$s failed"; done
cp data/made_for_kids.json site/mfk.json  # Made for Kids videos: the site never embeds these
$PY scripts/v2_data.py && { $PY scripts/studio_data.py || echo "studio data skipped"; } && $PY scripts/first_paint.py
$PY scripts/shard.py "$@"
