# Open-IMM

**Open-source Monte Carlo reconstruction of NASA's Integrated Medical Model (`IMM v4.1`) and 2023 `IMPACT` (`IMPACT-119`) calibrated for commercial spaceflight (LEO & Lunar / Moon Base missions).**

Open-IMM enables commercial spaceflight operators, medical planners, and aerospace researchers to customize crew medical baselines, quantify the marginal evacuation and crew-health impact of **18 commercial passenger comorbidities**, size and optimize mass/volume-constrained medical kits, and cross-check drug expiration against the **August 2023 ISS Formulary** (*Diaz et al., npj Microgravity 2024*).

---

## Quick Start for Reviewers (No GitHub Experience Needed)

- **Open the live web app instantly (no login or install):** **[https://dbuckland-git.github.io/open-imm/](https://dbuckland-git.github.io/open-imm/)**
- **Run the full Python backend in your browser (zero install):** Click the green **`<> Code`** button above → **`Codespaces`** → **`Create codespace on main`**, wait ~1–2 minutes for setup, and click **"Open in Browser"** when port `8000` starts.
- **Run offline locally in 10 seconds (no coding tools):** Open [`docs/index.html`](docs/index.html) → click the **Download raw file (`↓`)** button → double-click the downloaded file to open it in Chrome, Safari, Edge, or Firefox.
- **Full step-by-step instructions (Web, Mac, Windows, Docker):** See **[`HOW_TO_RUN.md`](HOW_TO_RUN.md)**.

---

## Verification & Validation (V&V) vs. NASA Published Results

All engine parameters (`Jeffreys 0.5` conjugate priors, `mixture` Resource Availability Factor with `line_fraction` essential-item aggregation, $O(M \log M)$ continuous functional-impairment sweep-line, Assumption #21 concurrent reuse, Assumption #22 therapeutic alternatives, and EVAC mission-termination cutoff) were calibrated and validated directly against 5 official NASA IMM Service Requests and studies:

| Validation Benchmark | Scenario / Cohort | NASA Published | Open-IMM Calibrated | Relative Diff / Parity |
| :--- | :--- | :---: | :---: | :--- |
| **Training IMM (`S-20180521-403`)** | 6-mo ISS 99 single-cond $P(>0)$ | Tables 7 & 9 | $r = 0.9789$ ($\rho = 0.9878$) | `82/99` within tolerance; Resource $r = 0.9854$ (`159` items) |
| **Training IMM (`S-20180521-403`)** | 12-mo ISS 99 single-cond $P(>0)$ | Tables 8 & 10 | $r = 0.9803$ ($\rho = 0.9879$) | `84/99` within tolerance; Resource $r = 0.9860$ (`157` items) |
| **Artemis IV 32-Day (`S-20221028-451`)** | Cislunar 4-crew, Fully Treated | TME `22.75` · CHI `96.94%` · EVAC `0.369%` | TME `22.73` · CHI `97.43%` · EVAC `0.406%` | `-0.09%` TME · `+0.51%` CHI · `+10.0%` EVAC |
| **ISS IMM PRA 2021 (`S-20200330-426`)** | 180-day 6-crew LEO, Fully Treated | EVAC `3.240%` · LOCL `0.490%` | EVAC `3.252%` · LOCL `0.454%` | **`+0.37%` EVAC (inside NASA 95% CI)** · `-7.35%` LOCL |
| **Orion Kit Validation (`S-20190904-417`)** | 21-day `46.63 lb / 29,755 cm³` Kit | EVAC `4.260%` · CHI `96.38%` · LOCL `0.060%` | EVAC `4.116%` · CHI `96.29%` · LOCL `0.058%` | **`-3.38%` EVAC · `-0.09 pp` CHI** · Top drivers match |
| **Orion Kit Contents (`S-20180815-406`)** | 21-day `20 lb / 13,721 cm³` Kit | CHI `97.20%` · EVAC `0.740%` | CHI `97.12%` · EVAC `1.038%` | `-0.08 pp` CHI (Shingles post-2020 RWS shift) |
| **Orion Optimization (`S-20190515-411`)** | 10.5-day `20 lb / 13,721 cm³` Kit | CHI `95.81%` · EVAC `0.400%` | CHI `95.89%` · EVAC `0.634%` | `+0.08 pp` CHI |
| **Stage B Ablation (`20k` × 14 runs)** | `baseline_jeffreys_mid_mix` vs `all_or_nothing` | Composite Err | `0.14896` vs `0.58144` | Decisively rules out binary all-or-nothing kit failure |

> Live V&V parity tables, visual comparison charts, and on-demand live NASA benchmark re-verification (`Artemis IV`, `ISS PRA 2021`, `Orion S-417`, `Orion S-406`) are exposed directly in Tab 4 (`V&V vs. NASA Results`) of the web app and `GET /api/validation` / `POST /api/validation/live-check`.

---

## Core Capabilities

- **Dual-Mode Toggleable Datasets**: Switch live between **`IMM-100` (v4.1)** (100 conditions + 199 canonical resources) and **`IMPACT-119` (2023/ICL 1.0)** (118 conditions across 18 HSTC functional impairment domains with `P(RTDC)`).
- **18-Factor Commercial Crew Comorbidity Checklist**: Adjust individual passenger risk factors (`age_50_59`, `age_60_69`, `elevated_cac_1_99`, `elevated_cac_100_plus`, `afib_history`, `hypertension_controlled`, `obesity_vte_risk`, `history_nephrolithiasis`, `bph_prostatitis_history`, `gerd_pud_history`, `asymptomatic_gallstones`, `prior_abdominal_surgery`, `osteopenia_low_bmd`, `migraine_history`, `anxiety_mood_history`, `asthma_reactive_airway`, `dental_crowns_restorations`, `contact_lens_wearer`) and run Common Random Numbers isolated marginal waterfall comparisons.
- **Medical Kit Demand Sizer & Constrained Mass/Volume Optimizer**: Size supply kits by `P90` / `P95` / `P99` demand quantiles or optimize medical manifests under explicit mass (kg/lb) and volume (L/cm³) caps via greedy marginal clinical utility with Monte Carlo Pareto verification and CSV export.
- **2023 ISS Formulary & Shelf-Life Integration**: All 111 pack entries (106 unique drug products across 5 color-coded ISS packs, including the **Vascular Contingency Pack**) and multi-registry expiration ranges from **Diaz et al. (2024)** (*npj Microgravity* 10:76, `doi:10.1038/s41526-024-00414-3`) to flag pre-launch + mission shelf-life risks on Commercial LEO and Lunar Base missions.

---

## Quickstart (Local or Docker)

> **Non-technical reviewers:** For point-and-click setup instructions (GitHub Codespaces, single-file `docs/index.html`, Docker Desktop, Mac, or Windows ZIP), see **[`HOW_TO_RUN.md`](HOW_TO_RUN.md)**.

### Local Python + Built Webapp
```bash
pip install -r requirements.txt
./run_webapp.sh      # Mac / Linux (or: run_webapp.bat on Windows)
# Open http://localhost:8000
```

### Docker
```bash
docker build -t open-imm .
docker run -p 8000:8000 open-imm
# Open http://localhost:8000
```

### Automated Verification
```bash
pytest -v
```

---

## Repository Structure

| Folder | Description |
| :--- | :--- |
| [`.devcontainer/`](.devcontainer/) | GitHub Codespaces and VS Code dev container setup (`devcontainer.json`, `setup.sh`, `start.sh`). |
| [`api/`](api/) | FastAPI backend service and REST API endpoints (`main.py`, `schemas.py`). |
| [`data/`](data/) | Sanitized structured JSON datasets (`processed/`) and public-source notice (`raw/README.md`). |
| [`docs/`](docs/) | Standalone single-file browser workbench served via GitHub Pages (`index.html`). |
| [`frontend/`](frontend/) | React + TypeScript + Vite web interface (4 tabs + SVG charts). |
| [`imm_engine/`](imm_engine/) | Core vectorized Monte Carlo engine, comorbidity model, and medical kit optimizer. |
| [`reports/`](reports/) | Validation report, calibration outputs, and 30-scenario blind hold-out results. |
| [`scripts/`](scripts/) | Calibration, hold-out validation, dataset build, and standalone export scripts. |
| [`tests/`](tests/) | Automated `pytest` verification suite (`27` tests across 5 modules). |

---

## Sources & Non-Clinical Disclaimer

- **NASA Integrated Medical Model Overview**: [https://www.nasa.gov/nasa-integrated-medical-model-imm-overview/](https://www.nasa.gov/nasa-integrated-medical-model-imm-overview/)
- **NASA IMM Documentation Index (CliFF 100, CliFF 119 / 2023 & Service Requests)**: [https://www.nasa.gov/integrated-medical-model-documentation/](https://www.nasa.gov/integrated-medical-model-documentation/)
- **NASA NTRS Technical Reports**: IMM Overview ([20150002713](https://ntrs.nasa.gov/citations/20150002713)) & Exploration Medical Condition List Methodology ([TM-2019-220297 / 20190027540](https://ntrs.nasa.gov/citations/20190027540))
- **2023 ISS Formulary & Shelf-Life**: Diaz TE, Ives EC, Lazare DI, Buckland DM. *Expiration analysis of the International Space Station formulary for exploration mission planning.* npj Microgravity 10, 76 (2024). `doi:10.1038/s41526-024-00414-3` (PMCID: PMC11266549).

### Data Provenance & Public-Source Notice

Only sanitized, structured numerical parameters, distribution specifications, canonical resource mappings, and published literature citations are committed to this repository under `data/processed/`. Raw NASA PDF files, verbatim Clinical Finding Form (CliFF) narrative text, local working spreadsheets, and private file manifests are intentionally excluded (see [`data/raw/README.md`](data/raw/README.md) for official public NASA links). All simulation, API, optimization, test, and blind hold-out validation workflows operate directly on `data/processed/`.

*Disclaimer: Open-IMM is an independent open-science research and mission-architecture scoping reconstruction built from public NASA documentation. It is not NASA-certified and must not be used directly for clinical flight-surgeon screening or operational crew medical clearance.*

---

## License

Code and repository contents are licensed under the **Apache License, Version 2.0** (see [`LICENSE`](LICENSE)). Derived parameter bundles build upon public-domain NASA IMM documentation (17 U.S.C. § 105) and the 2023 ISS Formulary expiration dataset (*Diaz et al., npj Microgravity 2024*, `doi:10.1038/s41526-024-00414-3`), used under **CC-BY-4.0** attribution.
