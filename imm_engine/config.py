"""Calibration and structural assumption configuration for Open-IMM."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Literal


@dataclass(frozen=True)
class EngineCalibrationConfig:
    """Explicit parameterization of reverse-engineered NASA IMM simulation conventions.

    Confirmed as the winning Stage B calibrated defaults (20,000-trial sweep across
    14 structural variants, lowest composite normalized error 0.1490) matching
    ICES-2015-71, CliFF footnotes, Artemis IV, ISS PRA 2021, MedRisk, and Orion.
    """

    # Posterior conjugate prior offsets for in-flight/raw data
    # Jeffreys = 0.5, Uniform/Laplace = 1.0 (for Beta a+off, b+off; Gamma a+off), MLE = 0.0
    gamma_prior_alpha_offset: float = 0.5
    beta_prior_offset: float = 0.5

    # Clinical Phase II duration mode (CliFF footnote 2 states ML was not used in IMM v4.x)
    cp2_duration_mode: Literal["midpoint", "ml"] = "midpoint"

    # Resource Availability Factor (RAF) outcome interpolation when essential items missing
    # - all_or_nothing: Treated if RAF >= 1.0 else Untreated
    # - linear_bounds: bounds interpolated linearly between Treated (RAF=1) and Untreated (RAF=0)
    # - mixture: draw Bernoulli(RAF) to select Treated vs Untreated pathway
    raf_mode: Literal["all_or_nothing", "linear_bounds", "mixture"] = "mixture"

    # Aggregation across essential resource line items for a given condition/severity
    # - line_fraction: fraction of essential resource lines satisfied (>= required qty)
    # - min_ratio: min(avail / req) across essential resources
    # - mean_ratio: mean(min(1, avail / req)) across essential resources
    raf_essential_aggregation: Literal["line_fraction", "min_ratio", "mean_ratio"] = "line_fraction"

    # Acute Radiation Syndrome / SPE modeling
    # - fixed_rate: per-crewmember Poisson with CliFF Fixed Rate (0.05/yr)
    # - spe_poisson_conditional: mission SPE Poisson (3/53 yr^-1) + Bernoulli(0.05)/crewmember
    # - leo_excluded: disabled in LEO orbit_regime
    ars_spe_mode: Literal["fixed_rate", "spe_poisson_conditional", "leo_excluded"] = "spe_poisson_conditional"

    # Relationship between EVAC and LOCL outcome sampling within an event
    # - locl_subsets_evac: sample p_locl <= p_evac coupled (every LOCL also counts as EVAC or end state)
    # - independent: independent Uniform/Beta-PERT draws for EVAC and LOCL
    # - mutually_exclusive: LOCL supersedes EVAC in trial counting
    evac_locl_exclusivity: Literal["locl_subsets_evac", "independent", "mutually_exclusive"] = "independent"

    # Timing when EVAC or LOCL removes crewmember from mission and forces 100% FI
    # - end_cp2: at t0 + CP1 + CP2 (Clinical Phase III entry)
    # - end_cp1: at t0 + CP1
    # - onset: at t0
    evac_onset_timing: Literal["end_cp2", "end_cp1", "onset"] = "end_cp2"

    # Operational IMM v4.1 mechanics (Training IMM 25 assumptions)
    enable_alternative_resources: bool = True
    enable_concurrent_max_consumables: bool = True
    enable_mission_end_proration: bool = True
    enable_duplicate_suppression: bool = True
    include_dental_filling_loss_reconstructed: bool = True

    # Convergence & reproducibility
    use_adaptive_convergence: bool = False
    convergence_batch_size: int = 1000
    convergence_tol: float = 0.05
    convergence_min_trials: int = 5000
    convergence_max_trials: int = 100000
    bootstrap_resamples: int = 1000
    random_seed: int | None = 42

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
