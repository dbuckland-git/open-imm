#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [ ! -d "frontend/dist" ]; then
  echo "Building frontend production bundle..."
  (cd frontend && npm install && npm run build)
fi

echo "Starting Open-IMM on http://localhost:8000 ..."
exec uvicorn api.main:app --host 0.0.0.0 --port 8000
