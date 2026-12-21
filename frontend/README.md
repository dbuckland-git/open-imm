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

## Key Modules

- [`src/App.tsx`](src/App.tsx) — Top-level application shell, dataset toggle (`IMM-100` / `IMPACT-119`), and 4-tab navigation.
- [`src/api.ts`](src/api.ts) & [`src/types.ts`](src/types.ts) — Typed FastAPI client and shared TypeScript interfaces.
- [`src/components/SimulatorTab.tsx`](src/components/SimulatorTab.tsx) — Mission configurator, condition overrides, lunar EVA dust/DCS controls, and simulation outputs.
- [`src/components/ComorbidityTab.tsx`](src/components/ComorbidityTab.tsx) — 18-factor commercial passenger comorbidity checklist and marginal waterfall view.
- [`src/components/KitOptimizerTab.tsx`](src/components/KitOptimizerTab.tsx) — Kit demand sizer, constrained Pareto optimizer, CSV import/export, and 2023 ISS formulary viewer.
- [`src/components/ValidationTab.tsx`](src/components/ValidationTab.tsx) — NASA calibration parity tables, 30-scenario blind hold-out validation charts, and live re-verifier.
- [`src/components/Charts.tsx`](src/components/Charts.tsx) — Reusable SVG data visualization components.

## Documentation

- Project overview, V&V summary, and provenance: [`../README.md`](../README.md)
- Non-technical setup guide (Web, Mac, Windows, Docker): [`../HOW_TO_RUN.md`](../HOW_TO_RUN.md)
