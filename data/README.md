# Open-IMM Datasets

Sanitized, structured numerical parameters and published benchmark definitions powering all simulations, optimization, API endpoints, and automated tests.

## Structure

### `processed/` *(Committed Public Datasets)*

- `conditions_imm100.json` — `IMM v4.1` baseline (`100` conditions: 99 public Legacy CliFFs + reconstructed `dental_filling_loss`).
- `conditions_impact119.json` — `IMPACT-119` (`2023/ICL 1.0`, `118` conditions, `18` HSTC domains, and 199-resource crosswalk).
- `resources_catalog.json` — `199` deduplicated canonical medical resources with mass/volume estimates and Diaz et al. (2024) formulary metadata.
- `comorbidities.json` — `18` commercial passenger comorbidity/demographic factors linked to `IMM-100` and `IMPACT-119` conditions.
- `formulary_2023_diaz.json` — August 2023 ISS formulary entries and shelf-life ranges (*Diaz et al., npj Microgravity 2024*).
- `nasa_benchmarks.json` — Published NASA targets from the 5 calibration Service Request suites (`S-403`, `S-451`, `S-426`, `S-417`/`S-406`/`S-411`, and MedRisk).
- `nasa_holdout_benchmarks.json` — `30` unseen NASA scenarios across 5 Service Requests (`S-447`, `S-412`, `S-408`, `S-395`, `S-387`) for blind hold-out validation.
- `extraction_audit.json` — Schema counts, crosswalk totals, and discrepancy resolutions.

### `raw/` *(Excluded from Git)*

Raw downloaded NASA PDFs and local working files are intentionally excluded. See [`raw/README.md`](raw/README.md) for official public NASA portal links and literature citations.
