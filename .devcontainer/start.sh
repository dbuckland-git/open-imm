#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export PATH="$HOME/.local/bin:/usr/local/share/nvm/current/bin:$PATH"

if ! python3 -c "import fastapi, uvicorn, numpy, scipy" >/dev/null 2>&1 || [ ! -f "frontend/dist/index.html" ]; then
  echo "Dependencies or frontend build missing; running setup..."
  bash "$ROOT_DIR/.devcontainer/setup.sh"
fi

if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2).read()" >/dev/null 2>&1; then
  echo "Open-IMM Web App is already running at http://localhost:8000"
  exit 0
fi

echo "Starting Open-IMM Web App at http://localhost:8000 ..."
exec python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000
