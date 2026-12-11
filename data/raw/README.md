# Raw Source Corpus Notice

Raw downloaded NASA PDFs (~147 MB) and local working files are intentionally excluded from this Git repository.

All runtime functionality—including the Monte Carlo simulator (`imm_engine/`), FastAPI backend (`api/`), React web application (`frontend/`), automated test suite (`tests/`), calibration scripts (`scripts/calibrate_and_validate.py`), and blind hold-out validation (`scripts/run_holdout_validation.py`)—operates exclusively on the sanitized structured JSON datasets in [`data/processed/`](../data/processed/) and requires **no files in `data/raw/`**.

## Official Public Sources

Every underlying document can be obtained directly from NASA's public portals and peer-reviewed literature:

- **NASA IMM Program Overview**: [https://www.nasa.gov/nasa-integrated-medical-model-imm-overview/](https://www.nasa.gov/nasa-integrated-medical-model-imm-overview/)
- **NASA IMM Documentation Index (CliFF 100, CliFF 119 / 2023 & Service Requests)**: [https://www.nasa.gov/integrated-medical-model-documentation/](https://www.nasa.gov/integrated-medical-model-documentation/)
- **Low Earth Orbit IMM Runs**: [https://www.nasa.gov/low-earth-orbit-imm-runs/](https://www.nasa.gov/low-earth-orbit-imm-runs/)
- **Lunar Orbit and Surface IMM Runs**: [https://www.nasa.gov/lunar-orbit-and-surface-imm-runs/](https://www.nasa.gov/lunar-orbit-and-surface-imm-runs/)
- **NASA NTRS Technical Reports**:
  - *Integrated Medical Model Overview* (`20150002713`): [https://ntrs.nasa.gov/citations/20150002713](https://ntrs.nasa.gov/citations/20150002713)
  - *Development of an Accepted Medical Condition List for Exploration Medical Capability Scoping* (`TM-2019-220297` / `20190027540`): [https://ntrs.nasa.gov/citations/20190027540](https://ntrs.nasa.gov/citations/20190027540)
- **2023 ISS Formulary & Shelf-Life Analysis**:
  - Diaz TE, Ives EC, Lazare DI, Buckland DM. *Expiration analysis of the International Space Station formulary for exploration mission planning.* *npj Microgravity* 10, 76 (2024). `doi:10.1038/s41526-024-00414-3` (PMCID: PMC11266549).
