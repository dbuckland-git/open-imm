#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [ ! -f "frontend/dist/index.html" ]; then
  echo "Building frontend production bundle..."
  (cd frontend && (npm ci --no-audit --no-fund || npm install --no-audit --no-fund) && npm run build)
fi

PYTHON_BIN="$(command -v python3 || command -v python || true)"
if [ -z "$PYTHON_BIN" ]; then
  echo "ERROR: Python 3 not found on PATH." >&2
  exit 1
fi

echo "Starting Open-IMM on http://localhost:8000 ..."
exec "$PYTHON_BIN" -m uvicorn api.main:app --host 0.0.0.0 --port 8000
