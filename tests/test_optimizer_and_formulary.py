"""Automated Phase 3 tests: Diaz 2024 2023 Formulary, calibrated mass/volume catalog,
demand-driven kit sizer, and Mass/Volume constrained greedy optimizer.
"""

from __future__ import annotations

import json
from pathlib import Path

from imm_engine import (
    CrewMember,
    EngineCalibrationConfig,
    MissionProfile,
    evaluate_kit_metrics,
    get_mission_presets,
    get_preset_kits,
    load_dataset,
    optimize_kit_greedy,
    size_kit_by_demand,
)

BENCH_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "nasa_benchmarks.json"


def test_diaz_2023_formulary_completeness() -> None:
    f23 = load_dataset("formulary_2023")
    meta = f23["metadata"]
    assert meta["total_pack_entries"] == 111
    assert meta["excluded_diluents"] == 2
    assert meta["excluded_cross_pack_duplicates"] == 3
    assert meta["unique_drug_products"] == 106
    assert meta["with_public_expiry_data"] == 91
    assert meta["without_public_expiry_data"] == 15
    assert meta["max_shelf_life_le_36_months"] == 54
    assert meta["max_shelf_life_le_24_months"] == 14
    assert len(meta["pack_entry_counts"]) == 5
    assert meta["pack_entry_counts"]["Vascular Contingency Pack"] == 11

    res_ids = set(load_dataset("resources")["resources"].keys())
    for e in f23["entries"]:
        smin = e["shelf_life_min_months"]
        smax = e["shelf_life_max_months"]
        if smin is not None and smax is not None:
            assert 0 < smin <= smax <= 60
        if e["imm100_resource_id"] is not None:
            assert e["imm100_resource_id"] in res_ids


def test_enriched_resources_mass_volume_calibration() -> None:
    bundle = load_dataset("resources")
    res = bundle["resources"]
    assert len(res) == 199
    for rid, meta in res.items():
        assert meta["unit_mass_g"] > 0.0, rid
        assert meta["unit_volume_cm3"] > 0.0, rid
        assert meta["category"], rid
        assert "formulary_2023" in meta, rid

    cal = bundle["metadata"]["mass_volume_calibration"]
    s406 = cal["orion_s406_20lb_13721cc"]
    assert 7000.0 <= s406["net_contents_mass_g"] <= 9071.8
    assert s406["net_contents_volume_cm3"] <= 13721.0


def test_shelf_life_audit_lunar_lead_time() -> None:
    kits = get_preset_kits()
    medcap = kits["iss_2020_medcap"]["quantities"]
    # 90d Lunar Base (~3.0 mo) + 18 mo lead time = ~21 mo -> flags 18m shelf life items
    audit_90 = evaluate_kit_metrics(medcap, duration_days=90.0, lead_time_months=18.0)["shelf_life_audit"]
    assert audit_90["counts"]["expired_max"] >= 1
    assert audit_90["counts"]["caution_min"] >= 1

    # Shorter 14d LEO + 3 mo lead time (~3.5 mo) -> zero expired items
    audit_14 = evaluate_kit_metrics(medcap, duration_days=14.0, lead_time_months=3.0)["shelf_life_audit"]
    assert audit_14["counts"]["expired_max"] == 0


def test_demand_sizer_monotonicity_and_comorbidities() -> None:
    p0 = get_mission_presets()[0]
    crew_clean = [CrewMember(id=c["id"], sex=c["sex"]) for c in p0["crew"]]
    m_clean = MissionProfile("LEO Clean", 14.0, crew_clean, "leo", "medcap")
    cfg = EngineCalibrationConfig(random_seed=42, use_adaptive_convergence=False, bootstrap_resamples=50)

    s90 = size_kit_by_demand(m_clean, service_level="p90", n_trials=1200, config=cfg)
    s95 = size_kit_by_demand(m_clean, service_level="p95", n_trials=1200, config=cfg)
    s99 = size_kit_by_demand(m_clean, service_level="p99", n_trials=1200, config=cfg)
    assert s90["kit_metrics"]["total_mass_g"] <= s95["kit_metrics"]["total_mass_g"] <= s99["kit_metrics"]["total_mass_g"]

    # Comorbidities drive increased expected demand and targeted therapy quantities (AFib -> Lopressor, Migraine -> Tylenol, GERD -> Prilosec)
    crew_comm = [
        CrewMember(id=c["id"], sex=c["sex"], comorbidities=["afib_history", "history_nephrolithiasis", "migraine_history", "gerd_pud_history"])
        for c in p0["crew"]
    ]
    m_comm = MissionProfile("LEO Commercial", 14.0, crew_comm, "leo", "medcap")
    s_comm = size_kit_by_demand(m_comm, service_level="p95", n_trials=1200, config=cfg)
    assert sum(it["mean_qty"] for it in s_comm["items"]) > sum(it["mean_qty"] for it in s95["items"])
    assert s_comm["sized_kit"].get("lopressor_metoprolol_50_mg", 0) > s95["sized_kit"].get("lopressor_metoprolol_50_mg", 0)
    comm_means = {it["resource_id"]: it["mean_qty"] for it in s_comm["items"]}
    base_means = {it["resource_id"]: it["mean_qty"] for it in s95["items"]}
    assert comm_means.get("tylenol_acetaminophen_325_mg", 0.0) > base_means.get("tylenol_acetaminophen_325_mg", 0.0)
    assert comm_means.get("prilosec_20mg", 0.0) > base_means.get("prilosec_20mg", 0.0)


def test_greedy_optimizer_constraints_and_orion_benchmark() -> None:
    bm = json.loads(BENCH_PATH.read_text())["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]
    orion_crew = [CrewMember(**c) for c in bm["crew"]]
    m_orion = MissionProfile(
        "Orion 20lb Opt Test",
        duration_days=bm["duration_days"],
        crew=orion_crew,
        orbit_regime="cislunar",
        excluded_condition_ids=set(bm["excluded_conditions"]),
    )
    cfg = EngineCalibrationConfig(random_seed=42, use_adaptive_convergence=False, bootstrap_resamples=50)
    res = optimize_kit_greedy(
        m_orion,
        max_mass_g=9071.8,
        max_volume_cm3=13721.0,
        objective="balanced",
        n_trials_surrogate=1200,
        n_trials_verify=1200,
        n_pareto_points=5,
        config=cfg,
    )
    assert res["kit_metrics"]["total_mass_g"] <= 9071.8 + 1e-6
    assert res["kit_metrics"]["total_volume_cm3"] <= 13721.0 + 1e-6
    assert len(res["pareto_frontier"]) >= 3
    assert res["verified_outcome"]["pevac"] < 0.025
    assert res["verified_outcome"]["pevac"] < res["empty_outcome"]["pevac"]
    assert res["verified_outcome"]["chi_mean"] > res["empty_outcome"]["chi_mean"]
    assert res["runtime_sec"] < 20.0
