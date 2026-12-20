# Open-IMM Frontend

React + TypeScript + Vite web interface for **Open-IMM** (Monte Carlo reconstruction of NASA's `IMM v4.1` and `IMPACT-119` calibrated for commercial spaceflight).

## Local Development

```bash
npm ci
npm run dev
```

The Vite dev server proxies `/api/*` requests to the FastAPI backend at `http://127.0.0.1:8000` (configured in [`vite.config.ts`](vite.config.ts)).

## Production Build

```bash
npm run build
```

This outputs static assets to `frontend/dist/`, which the FastAPI backend serves automatically from `/` when launched via `./run_webapp.sh`, `run_webapp.bat`, Docker, or GitHub Codespaces.

## Documentation

- Project overview, V&V summary, and provenance: [`../README.md`](../README.md)
- Non-technical setup guide (Web, Mac, Windows, Docker): [`../HOW_TO_RUN.md`](../HOW_TO_RUN.md)
