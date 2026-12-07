#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-5050}"

if [[ ! -d .venv ]]; then
  echo "Virtualenv missing. Running setup.sh first..."
  ./setup.sh
fi

# shellcheck disable=SC1091
source .venv/bin/activate

# Free the port if a previous demo server is still bound
if command -v lsof >/dev/null 2>&1; then
  PIDS=$(lsof -ti tcp:"$PORT" -sTCP:LISTEN 2>/dev/null || true)
  if [[ -n "${PIDS}" ]]; then
    echo "Stopping previous process on port $PORT: $PIDS"
    # shellcheck disable=SC2086
    kill $PIDS 2>/dev/null || true
    sleep 0.4
  fi
fi

# Ensure catalog exists
python - <<'PY'
from akari.puzzles import generate_catalog, list_puzzles
if len(list_puzzles()) < 30:
    generate_catalog()
PY

echo "Akari CSP Lab: http://127.0.0.1:${PORT}"
echo "Press Ctrl+C to stop."
export AKARI_PORT="$PORT"
python app/server.py
