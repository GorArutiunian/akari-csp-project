#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "Setting up virtualenv..."
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip >/dev/null
pip install -r requirements-dev.txt

echo "Checking puzzle set..."
python - <<'PY'
from akari.puzzles import generate_catalog, list_puzzles, load_all_puzzles
if len(list_puzzles()) < 30:
    generate_catalog()
print(f"Puzzles ready: {len(load_all_puzzles())}")
PY

echo "Running a quick check..."
python scripts/verify.py

echo
echo "Done. Start the app with: ./run_app.sh"
