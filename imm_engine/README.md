# Open-IMM Core Simulation Engine

Vectorized Python Monte Carlo engine reconstructing NASA's **Integrated Medical Model (`IMM v4.1`)** and **`IMPACT-119` (`2023/ICL 1.0`)**, with commercial comorbidity modeling, periodic resupply, lunar EVA extensions, and medical kit optimization.

## Modules

- [`simulator.py`](simulator.py) — Dataset loader, resource alias normalizer, vectorized trial simulation (`IMM-100` & `IMPACT-119`), exact $O(M \log M)$ continuous functional-impairment sweep-line, Assumption #21 concurrent reuse, Assumption #22 therapeutic alternatives, and EVAC/RTDC cutoff handling.
- [`distributions.py`](distributions.py) — Jeffreys/conjugate Bayesian incidence priors, Beta-PERT sampling, and Gamma/Beta/Log-Normal/Fixed distribution samplers.
- [`comorbidity.py`](comorbidity.py) — Non-stacking 18-factor commercial passenger comorbidity engine and Common Random Numbers (CRN) marginal waterfall analysis.
- [`optimizer.py`](optimizer.py) — Mission & kit presets, kit evaluation metrics, Diaz et al. (2024) shelf-life audit, CSV manifest parser, quantile demand sizer (`P90`/`P95`/`P99`), and mass/volume-constrained greedy Pareto optimizer.
- [`models.py`](models.py) — Dataclasses for `CrewMember`, `IncidenceOverride`, `MissionProfile`, and simulation outputs.
- [`config.py`](config.py) — Calibrated `EngineCalibrationConfig` defaults matching the Stage B ablation sweep.
