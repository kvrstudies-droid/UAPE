#!/usr/bin/env bash
# scripts/run_studio.sh — one command -> the Operator Studio in a browser.
#   scripts/run_studio.sh                 # http://localhost:8080
#   scripts/run_studio.sh --port 9000     # flags are forwarded to studio_app.py
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ -f "$REPO/.cache/studio-env.sh" ] && . "$REPO/.cache/studio-env.sh"
PY="$REPO/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "venv missing — run scripts/bootstrap_studio.sh first" >&2
  exit 1
fi
cd "$REPO"
exec "$PY" studio_app.py --show "$@"
