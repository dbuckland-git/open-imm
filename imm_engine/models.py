"""Data structures and schemas for Open-IMM simulations."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Literal


@dataclass(frozen=True)
class IncidenceOverride:
    """Explicit incidence override for a single condition on a crewmember.

    Can supply a multiplicative relative-risk factor (applied to the baseline mean
    rate/proportion) OR a direct replacement distribution parameter set.
    """

    relative_risk: float | None = None
    override_type: Literal["rate", "proportion"] | None = None
    override_dist: Literal["fixed", "gamma", "beta", "lognormal"] | None = None
    mean: float | None = None
    sd: float | None = None
    events: float | None = None
    exposure: float | None = None  # person_years or persons_at_risk
    source_note: str = ""


@dataclass
class CrewMember:
    """Crewmember profile covering NASA 5 attributes + commercial comorbidity checklist."""

    id: str
    sex: Literal["male", "female"] = "male"
    cac: bool = False
    crowns: bool = False
    contacts: bool = False
    prior_abdominal_surgery: bool = False
    num_evas: int = 0
    comorbidities: list[str] = field(default_factory=list)
    condition_overrides: dict[str, IncidenceOverride] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MissionProfile:
    """Design Reference Mission (DRM) specification for Open-IMM."""

    name: str
    duration_days: float
    crew: list[CrewMember]
    orbit_regime: Literal["leo", "cislunar", "lunar_surface", "mars"] = "leo"
    treatment_mode: Literal["fully_treated", "medcap", "untreated", "custom_kit"] = "fully_treated"
    custom_kit: dict[str, float] | None = None
    excluded_condition_ids: set[str] = field(default_factory=set)
    dataset_mode: Literal["imm100", "impact119"] = "imm100"
    resupply_interval_days: float | None = None
    lunar_dust_mitigation: Literal["none", "standard_airlock", "suitport_enhanced"] = "standard_airlock"
    eva_dcs_risk_multiplier: float = 1.0

    @property
    def mission_hours(self) -> float:
        return self.duration_days * 24.0

    @property
    def crew_size(self) -> int:
        return len(self.crew)


@dataclass
class SimulationResult:
    """Complete Monte Carlo simulation output mirroring NASA IMM Service Requests."""

    mission_name: str
    dataset_mode: str
    treatment_mode: str
    n_trials: int
    converged: bool
    runtime_sec: float
    seed: int | None

    # Core mission metrics
    tme_mean: float
    tme_sd: float
    tme_ci95: tuple[float, float]
    chi_mean: float
    chi_sd: float
    chi_ci95: tuple[float, float]
    pevac: float
    pevac_ci95: tuple[float, float]
    plocl: float
    plocl_ci95: tuple[float, float]

    # IMPACT-119 specific outputs (None or populated depending on mode)
    prtdc: float | None = None
    prtdc_ci95: tuple[float, float] | None = None
    hstc_impairment: dict[str, float] = field(default_factory=dict)

    # Category subtotals (matching NASA PRA tables)
    environmental_subtotals: dict[str, float] = field(default_factory=dict)
    non_environmental_subtotals: dict[str, float] = field(default_factory=dict)

    # Detailed breakdowns
    per_condition_stats: dict[str, dict[str, Any]] = field(default_factory=dict)
    per_resource_stats: dict[str, dict[str, Any]] = field(default_factory=dict)
    resupply_summary: dict[str, Any] | None = None
    config_snapshot: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
