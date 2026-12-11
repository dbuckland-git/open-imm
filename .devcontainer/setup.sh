#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

export PATH="$HOME/.local/bin:/usr/local/share/nvm/current/bin:$PATH"

echo "Installing Python dependencies..."
python3 -m pip install --no-cache-dir -r requirements.txt

echo "Building frontend production bundle..."
(cd frontend && npm ci --no-audit --no-fund && npm run build)

if [ ! -f "frontend/dist/index.html" ]; then
  echo "ERROR: Frontend build failed — frontend/dist/index.html not found." >&2
  exit 1
fi

echo "Open-IMM Codespace setup complete."
