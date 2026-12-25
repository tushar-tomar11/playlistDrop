#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -f .env ]]; then
  cp .env.example .env
fi
echo "API: http://127.0.0.1:8000/health/live  (single process — do not pass --workers)"
echo "UI:  npm --prefix frontend run dev  (127.0.0.1:3000)"
cd backend
if [[ -d .venv ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
