# Calibration, Validation & Build Scripts

Reproducible command-line scripts used to calibrate the engine, run blind hold-out validation, build curated datasets, and regenerate the standalone browser bundle. All scripts run directly from `data/processed/`.

## Files

- [`calibrate_and_validate.py`](calibrate_and_validate.py) — Runs Stage A single-condition parity (`S-403`), the 14-variant Stage B convention ablation sweep, and Stage C validation across all 5 NASA benchmark suites, writing `reports/validation_results.json`.
- [`run_holdout_validation.py`](run_holdout_validation.py) — Evaluates the frozen engine against the 30 unseen NASA scenarios in `data/processed/nasa_holdout_benchmarks.json`, writing `reports/holdout_validation_results.json`.
- [`build_comorbidities.py`](build_comorbidities.py) — Generates `data/processed/comorbidities.json` (18 commercial passenger risk factors linked to `IMM-100` and `IMPACT-119`).
- [`build_impact119_resource_crosswalk.py`](build_impact119_resource_crosswalk.py) — Maps the 118 `IMPACT-119` conditions onto the 199 canonical `IMM-100` / Diaz 2024 resources.
- [`enrich_resources_and_formulary.py`](enrich_resources_and_formulary.py) — Enriches `resources_catalog.json` with mass/volume estimates and builds `formulary_2023_diaz.json` from Diaz et al. (2024).
- [`export_standalone_data.py`](export_standalone_data.py) — Exports the compact dataset payload embedded in `docs/index.html`.
