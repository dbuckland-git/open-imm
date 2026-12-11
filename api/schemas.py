"""Pydantic request/response schemas for Open-IMM FastAPI service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class IncidenceOverrideSchema(BaseModel):
    relative_risk: float | None = Field(default=None, gt=0.0, le=1000.0)
    override_type: Literal["rate", "proportion"] | None = None
    override_dist: Literal["fixed", "gamma", "beta", "lognormal"] | None = None
    mean: float | None = Field(default=None, ge=0.0)
    sd: float | None = Field(default=None, ge=0.0)
    events: float | None = Field(default=None, ge=0.0)
    exposure: float | None = Field(default=None, gt=0.0)
    source_note: str = ""


class CrewMemberSchema(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    sex: Literal["male", "female"] = "male"
    cac: bool = False
    crowns: bool = False
    contacts: bool = False
    prior_abdominal_surgery: bool = False
    num_evas: int = Field(default=0, ge=0, le=200)
    comorbidities: list[str] = Field(default_factory=list)
    condition_overrides: dict[str, IncidenceOverrideSchema] = Field(default_factory=dict)


class MissionRequest(BaseModel):
    name: str = "Commercial LEO Mission"
    duration_days: float = Field(default=14.0, ge=1.0, le=1500.0)
    crew: list[CrewMemberSchema] = Field(min_length=1, max_length=24)
    orbit_regime: Literal["leo", "cislunar", "lunar_surface", "mars"] = "leo"
    treatment_mode: Literal["fully_treated", "medcap", "untreated", "custom_kit"] = "medcap"
    custom_kit: dict[str, float] | None = None
    excluded_condition_ids: list[str] = Field(default_factory=list)
    dataset_mode: Literal["imm100", "impact119"] = "imm100"
    resupply_interval_days: float | None = Field(default=None, ge=7.0, le=730.0)
    lunar_dust_mitigation: Literal["none", "standard_airlock", "suitport_enhanced"] = "standard_airlock"
    eva_dcs_risk_multiplier: float = Field(default=1.0, ge=0.05, le=10.0)


class SimulateRequest(BaseModel):
    mission: MissionRequest
    n_trials: int = Field(default=3000, ge=100, le=50000)
    compare_to_nasa_baseline: bool = True
    lead_time_months: float = Field(default=6.0, ge=0.0, le=36.0)
    mass_vol_overrides: dict[str, dict[str, float]] | None = None
    seed: int | None = 42


class ComorbidityMarginalRequest(BaseModel):
    mission: MissionRequest
    comorbidity_ids: list[str] | None = None
    apply_to_crew_ids: list[str] | None = None
    n_trials: int = Field(default=2500, ge=100, le=30000)
    seed: int | None = 42


class KitSizeRequest(BaseModel):
    mission: MissionRequest
    service_level: Literal["p50", "p90", "p95", "p99", "max"] = "p95"
    baseline_kit: dict[str, float] | None = None
    n_trials: int = Field(default=3000, ge=200, le=30000)
    lead_time_months: float = Field(default=6.0, ge=0.0, le=36.0)
    mass_vol_overrides: dict[str, dict[str, float]] | None = None
    seed: int | None = 42


class KitOptimizeRequest(BaseModel):
    mission: MissionRequest
    max_mass_g: float = Field(gt=0.0, le=500000.0)
    max_volume_cm3: float = Field(gt=0.0, le=1000000.0)
    objective: Literal["balanced", "min_evac", "min_locl", "max_chi"] = "balanced"
    locked_kit: dict[str, float] | None = None
    mass_vol_overrides: dict[str, dict[str, float]] | None = None
    n_trials_surrogate: int = Field(default=2500, ge=200, le=20000)
    n_trials_verify: int = Field(default=2000, ge=200, le=20000)
    n_pareto_points: int = Field(default=7, ge=3, le=15)
    lead_time_months: float = Field(default=6.0, ge=0.0, le=36.0)
    seed: int | None = 42


class KitMetricsRequest(BaseModel):
    kit: dict[str, float]
    duration_days: float = Field(default=14.0, ge=1.0, le=1500.0)
    lead_time_months: float = Field(default=6.0, ge=0.0, le=36.0)
    resupply_interval_days: float | None = Field(default=None, ge=7.0, le=730.0)
    mass_vol_overrides: dict[str, dict[str, float]] | None = None


class KitCsvParseRequest(BaseModel):
    csv_text: str = Field(min_length=1, max_length=1000000)
    duration_days: float = Field(default=14.0, ge=1.0, le=1500.0)
    lead_time_months: float = Field(default=6.0, ge=0.0, le=36.0)
    resupply_interval_days: float | None = Field(default=None, ge=7.0, le=730.0)


class KitExportRequest(KitMetricsRequest):
    kit_name: str = "Open-IMM Medical Kit Manifest"


class LiveValidationRequest(BaseModel):
    benchmark_id: Literal["artemis_iv_ft", "artemis_iv_mc", "iss_pra_2021_ft", "orion_s417", "orion_s406_13721cc"]
    n_trials: int = Field(default=2500, ge=500, le=20000)
    seed: int | None = 42
