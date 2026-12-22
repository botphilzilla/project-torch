#!/usr/bin/env bash
# One command to see TORCH V2 on this computer:  ./preview.sh   then open http://localhost:8000
# Builds the data the first time (a few minutes). ./preview.sh --rebuild builds it again. Never touches the live site.
set -e
cd "$(dirname "$0")"
[ -f site/d/core.json ] && [ "$1" != "--rebuild" ] || bash scripts/build_preview.sh
PORT=${PORT:-8000}
echo "TORCH V2 preview: http://localhost:$PORT  (Ctrl+C stops it)"
exec python3 -m http.server "$PORT" --bind 127.0.0.1 --directory site
