# Dev Container & GitHub Codespaces Configuration

Containerized setup for launching the full **Open-IMM** workbench (Python 3.12 + Node.js 22) in GitHub Codespaces or VS Code Dev Containers with zero local installation.

## Files

- [`devcontainer.json`](devcontainer.json) — Defines the Python 3.12 base image with the Node.js 22 feature, waits for `setup.sh` to finish, runs `start.sh` on attach, and forwards port `8000` over HTTP (`notify`).
- [`setup.sh`](setup.sh) — Installs Python dependencies (`requirements.txt`) and builds the React production bundle (`frontend/dist/`).
- [`start.sh`](start.sh) — Self-healing, idempotent launcher that checks dependencies/build artifacts, skips restarting if `http://127.0.0.1:8000/api/health` is already healthy, and serves Open-IMM via `python3 -m uvicorn api.main:app --host 0.0.0.0 --port 8000`.
