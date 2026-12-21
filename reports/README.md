# Validation Reports & Archived Results

Verification & Validation (V&V) documentation and structured parity results comparing **Open-IMM** against published NASA IMM Service Request outputs.

## Files

- [`phase1_2_validation_report.md`](phase1_2_validation_report.md) — Full technical report covering corpus extraction, Stage B convention ablation sweep (14 variants), Stage A/C parity across all 5 NASA calibration suites, dual-mode `IMPACT-119` HSTC outputs, 18-factor commercial comorbidity analysis, and the 30-scenario blind hold-out validation summary.
- [`validation_results.json`](validation_results.json) — Machine-readable Stage A, Stage B, and Stage C calibration & benchmark outputs served by `GET /api/validation`.
- [`holdout_validation_results.json`](holdout_validation_results.json) — Frozen-engine blind hold-out results across `30` unseen NASA scenarios (`S-447`, `S-412`, `S-408`, `S-395`, `S-387`).
