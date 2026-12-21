# Automated Test Suite

`pytest` verification suite covering dataset schemas, Monte Carlo mathematical invariants, medical kit optimization, extension modules, and FastAPI endpoints (`27` tests total).

## Test Modules

- [`test_extraction.py`](test_extraction.py) *(4 tests)* — Validates `IMM-100` (100 conditions), 199 canonical resources, `IMPACT-119` (118 conditions & crosswalk), 18 comorbidities, and 5 NASA benchmark suites.
- [`test_engine_invariants.py`](test_engine_invariants.py) *(9 tests)* — Deterministic seeding, exact $O(M \log M)$ QTL sweep-line agreement (`< 1e-11`), CHI bounds, RAF extremes matching FT/UT, non-consumables, EVAC cutoff, duplicate suppression, 18 HSTC domains, and comorbidity non-stacking.
- [`test_optimizer_and_formulary.py`](test_optimizer_and_formulary.py) *(5 tests)* — Diaz et al. (2024) formulary completeness, mass/volume calibration, lunar shelf-life audit, demand sizer monotonicity, and greedy optimizer constraints.
- [`test_extensions.py`](test_extensions.py) *(6 tests)* — `IMPACT-119` crosswalk integrity and MedCap optimization, per-condition overrides & CSV parser, periodic resupply, lunar EVA dust/DCS invariance, and extension API routes.
- [`test_api.py`](test_api.py) *(3 tests)* — FastAPI health, catalog, validation, simulation, comorbidity, kit sizing/optimization, and CSV endpoints.

## Run Tests

```bash
pytest -v
```
