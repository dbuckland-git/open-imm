# Open-IMM FastAPI Backend

REST API backend serving the Open-IMM Monte Carlo simulator, comorbidity analysis, medical kit optimizer, 2023 ISS formulary lookup, NASA V&V benchmarks, and the built React frontend.

## Files

- [`main.py`](main.py) — FastAPI application exposing:
  - `GET /api/health` — Service health, available datasets, and frontend build status.
  - `GET /api/catalog` — Conditions (`IMM-100` & `IMPACT-119`), 199 canonical resources, 18 comorbidities, presets, and 2023 ISS formulary metadata.
  - `GET /api/validation` & `POST /api/validation/live-check` — Archived NASA calibration/hold-out parity results and on-demand benchmark re-verification.
  - `POST /api/simulate` — Mission Monte Carlo simulation endpoint (`imm100` or `impact119`).
  - `POST /api/comorbidities/marginal` — Common Random Numbers marginal waterfall analysis across commercial crew risk factors.
  - `POST /api/kit/metrics`, `/api/kit/parse-csv`, `/api/kit/size`, `/api/kit/optimize`, `/api/kit/export-csv` — Medical kit evaluation, CSV import/export, quantile demand sizing, and constrained Pareto optimization.
  - `/{full_path:path}` — Serves the built SPA from `frontend/dist/` when present.
- [`schemas.py`](schemas.py) — Pydantic request/response schemas for all API endpoints.
