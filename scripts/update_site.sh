#!/usr/bin/env bash
set -euo pipefail

ROOT="/home/homeserver/.openclaw/workspace/sports-analyzer"
cd "$ROOT"

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

. .venv/bin/activate
pip install -r requirements.txt >/dev/null 2>&1 || true
python -m sports_analyzer site --days-ahead 7 --top 8
