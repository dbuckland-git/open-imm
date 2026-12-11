"""Phase 2 simulation invariants and mathematical property tests for Open-IMM."""

from __future__ import annotations

import random

from imm_engine import (
    CrewMember,
    EngineCalibrationConfig,
    IncidenceOverride,
    MissionProfile,
    load_dataset,
    run_simulation,
)
from imm_engine.comorbidity import run_comorbidity_marginal_analysis
from imm_engine.simulator import _compute_crew_qtl


def _brute_qtl(intervals: list[tuple[float, float, float]], mission_hours: float) -> float:
    pts_set = {0.0, mission_hours}
    clamped = []
    for a, b, f in intervals:
        if f <= 0.0:
            continue
        ca = max(0.0, a)
        cb = min(mission_hours, b)
        if cb > ca + 1e-9:
            clamped.append((ca, cb, min(1.0, f)))
            pts_set.add(ca)
            pts_set.add(cb)
    pts = sorted(pts_set)
    qtl = 0.0
    for i in range(len(pts) - 1):
        t0, t1 = pts[i], pts[i + 1]
        if t1 - t0 <= 1e-9:
            continue
        mid = 0.5 * (t0 + t1)
        surv = 1.0
        for ca, cb, f in clamped:
            if ca <= mid <= cb:
                surv *= 1.0 - f
        qtl += (t1 - t0) * (1.0 - surv)
    return qtl


def test_deterministic_seeding() -> None:
    crew = [CrewMember(id="C1", sex="male", crowns=True, num_evas=2), CrewMember(id="C2", sex="female", contacts=True)]
    m = MissionProfile(name="DetCheck", duration_days=30.0, crew=crew, orbit_regime="leo", treatment_mode="medcap")
    cfg = EngineCalibrationConfig(random_seed=777, bootstrap_resamples=100)
    r1 = run_simulation(m, n_trials=500, config=cfg)
    r2 = run_simulation(m, n_trials=500, config=cfg)
    assert r1.tme_mean == r2.tme_mean
    assert r1.chi_mean == r2.chi_mean
    assert r1.pevac == r2.pevac
    assert r1.plocl == r2.plocl


def test_analytical_overlapping_qtl() -> None:
    # Non-overlapping
    assert abs(_compute_crew_qtl([(0.0, 10.0, 0.2), (10.0, 20.0, 0.5)], 100.0) - (2.0 + 5.0)) < 1e-12

    # Overlapping product rule: f_total = 1 - (1 - 0.25)*(1 - 0.40) = 0.55 over [10, 20]
    ivs = [(0.0, 20.0, 0.25), (10.0, 30.0, 0.40)]
    expected = 10.0 * 0.25 + 10.0 * (1.0 - 0.75 * 0.60) + 10.0 * 0.40
    assert abs(_compute_crew_qtl(ivs, 100.0) - expected) < 1e-12

    # Unit FI (1.0) dominates overlap & clamping respects [0, L]
    ivs_unit = [(-5.0, 15.0, 0.5), (5.0, 25.0, 1.0), (20.0, 50.0, 0.3)]
    assert abs(_compute_crew_qtl(ivs_unit, 30.0) - (5.0 * 0.5 + 20.0 * 1.0 + 5.0 * 0.3)) < 1e-12

    # Randomized equivalence vs brute-force sweep
    rng = random.Random(99)
    for _ in range(100):
        L = rng.uniform(50.0, 1000.0)
        rand_ivs = []
        for _ in range(rng.randint(1, 50)):
            a = rng.uniform(-10.0, L + 5.0)
            b = a + rng.uniform(0.05, 300.0)
            f = 1.0 if rng.random() < 0.15 else rng.uniform(0.0, 1.0)
            rand_ivs.append((a, b, f))
        assert abs(_compute_crew_qtl(rand_ivs, L) - _brute_qtl(rand_ivs, L)) < 1e-11


def test_chi_bounds_and_zero_event_mission() -> None:
    crew = [CrewMember(id="C1", sex="male")]
    all_cids = {c["condition_id"] for c in load_dataset("imm100")["conditions"]}
    m_empty = MissionProfile(
        name="ZeroEvents",
        duration_days=14.0,
        crew=crew,
        orbit_regime="leo",
        treatment_mode="fully_treated",
        excluded_condition_ids=all_cids,
    )
    r0 = run_simulation(m_empty, n_trials=200, config=EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0))
    assert r0.tme_mean == 0.0
    assert r0.chi_mean == 100.0
    assert r0.pevac == 0.0
    assert r0.plocl == 0.0

    m_norm = MissionProfile(name="Bounds", duration_days=180.0, crew=crew, orbit_regime="mars", treatment_mode="untreated")
    rn = run_simulation(m_norm, n_trials=300, config=EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0))
    assert 0.0 <= rn.chi_ci95[0] <= rn.chi_mean <= rn.chi_ci95[1] <= 100.0


def test_raf_extremes_match_fully_treated_and_untreated() -> None:
    res_cat = load_dataset("resources")["resources"]
    abundant_kit = {rid: 1_000_000.0 for rid in res_cat}
    # Use conditions that each require essential resources in both BC and WC
    imm100 = load_dataset("imm100")["conditions"]
    essential_only_keep = {
        c["condition_id"]
        for c in imm100
        if any(r["essential"] and r["req_bc"] > 0 for r in c["resources"])
        and any(r["essential"] and r["req_wc"] > 0 for r in c["resources"])
    }
    excluded_no_ess = {c["condition_id"] for c in imm100} - essential_only_keep

    crew = [CrewMember(id="C1", sex="male"), CrewMember(id="C2", sex="female", crowns=True)]
    for raf_m in ("all_or_nothing", "linear_bounds", "mixture"):
        cfg = EngineCalibrationConfig(raf_mode=raf_m, random_seed=101, bootstrap_resamples=0)
        r_ft = run_simulation(
            MissionProfile("FT", 30.0, crew, "leo", "fully_treated"),
            n_trials=400,
            config=cfg,
            track_resource_quantiles=False,
        )
        r_ab = run_simulation(
            MissionProfile("AbundantKit", 30.0, crew, "leo", "custom_kit", custom_kit=abundant_kit),
            n_trials=400,
            config=cfg,
            track_resource_quantiles=False,
        )
        assert abs(r_ft.tme_mean - r_ab.tme_mean) < 1e-12
        assert abs(r_ft.chi_mean - r_ab.chi_mean) < 1e-12
        assert abs(r_ft.pevac - r_ab.pevac) < 1e-12
        assert abs(r_ft.plocl - r_ab.plocl) < 1e-12

        r_ut = run_simulation(
            MissionProfile("UT", 30.0, crew, "leo", "untreated", excluded_condition_ids=excluded_no_ess),
            n_trials=400,
            config=cfg,
            track_resource_quantiles=False,
        )
        r_empty = run_simulation(
            MissionProfile("EmptyKit", 30.0, crew, "leo", "custom_kit", custom_kit={}, excluded_condition_ids=excluded_no_ess),
            n_trials=400,
            config=cfg,
            track_resource_quantiles=False,
        )
        assert abs(r_ut.tme_mean - r_empty.tme_mean) < 1e-12
        assert abs(r_ut.chi_mean - r_empty.chi_mean) < 1e-12
        assert abs(r_ut.pevac - r_empty.pevac) < 1e-12
        assert abs(r_ut.plocl - r_empty.plocl) < 1e-12


def test_non_consumable_never_depletes() -> None:
    imm100 = load_dataset("imm100")["conditions"]
    res_cat = load_dataset("resources")["resources"]
    # Choose respiratory_infection which requires non-consumable blood_oximeter & stethoscope + consumables
    excl = {c["condition_id"] for c in imm100} - {"respiratory_infection"}
    kit = {
        "blood_oximeter": 1.0,
        "stethoscope": 1.0,
        "thermometer": 1.0,
        "benzonatate_tessalon_perles_100mg": 1000.0,
        "dextromethorphan_robitussin_15mg_capsule": 1000.0,
        "zithromax_azithromycin_250_mg": 1000.0,
    }
    crew = [
        CrewMember(
            id="C1",
            sex="male",
            condition_overrides={"respiratory_infection": IncidenceOverride(override_type="rate", override_dist="fixed", mean=50.0)},
        )
    ]
    r = run_simulation(
        MissionProfile("NonCons", 90.0, crew, "leo", "custom_kit", custom_kit=kit, excluded_condition_ids=excl),
        n_trials=200,
        config=EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0),
        track_resource_quantiles=True,
    )
    assert not res_cat["blood_oximeter"]["consumable"]
    box = r.per_resource_stats["blood_oximeter"]
    assert box["mean_uses"] > 5.0
    assert box["depletion_prob"] == 0.0
    assert box["max_qty"] == 1.0


def test_evac_cutoff_suppresses_later_events() -> None:
    imm100 = load_dataset("imm100")["conditions"]
    # Compare high-rate headache_late alone vs alongside early guaranteed LOCL/EVAC (anaphylaxis untreated + early rate)
    excl_no_ana = {c["condition_id"] for c in imm100} - {"headache_late"}
    excl_with_ana = {c["condition_id"] for c in imm100} - {"headache_late", "anaphylaxis"}

    crew_no = [CrewMember(id="C1", condition_overrides={"headache_late": IncidenceOverride(override_type="rate", override_dist="fixed", mean=30.0)})]
    crew_with = [CrewMember(
        id="C1",
        condition_overrides={
            "headache_late": IncidenceOverride(override_type="rate", override_dist="fixed", mean=30.0),
            "anaphylaxis": IncidenceOverride(override_type="rate", override_dist="fixed", mean=30.0),
        },
    )]
    cfg = EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0)
    r_no = run_simulation(
        MissionProfile("NoEvac", 60.0, crew_no, "leo", "untreated", excluded_condition_ids=excl_no_ana),
        n_trials=300,
        config=cfg,
        track_resource_quantiles=False,
    )
    r_with = run_simulation(
        MissionProfile("WithEvac", 60.0, crew_with, "leo", "untreated", excluded_condition_ids=excl_with_ana),
        n_trials=300,
        config=cfg,
        track_resource_quantiles=False,
    )
    assert r_with.per_condition_stats["headache_late"]["mean_occurrences"] < 0.5 * r_no.per_condition_stats["headache_late"]["mean_occurrences"]
    assert r_with.chi_mean < r_no.chi_mean - 30.0


def test_duplicate_suppression_reduces_overlapping_retriggers() -> None:
    imm100 = load_dataset("imm100")["conditions"]
    # herpes_zoster_reactivation_shingles has multi-day CP2 duration (e.g. >100 hrs)
    excl = {c["condition_id"] for c in imm100} - {"herpes_zoster_reactivation_shingles"}
    crew = [
        CrewMember(
            id="C1",
            condition_overrides={
                "herpes_zoster_reactivation_shingles": IncidenceOverride(override_type="rate", override_dist="fixed", mean=40.0)
            },
        )
    ]
    m = MissionProfile("DupSupp", 60.0, crew, "leo", "fully_treated", excluded_condition_ids=excl)
    r_on = run_simulation(m, n_trials=400, config=EngineCalibrationConfig(enable_duplicate_suppression=True, random_seed=42, bootstrap_resamples=0), track_resource_quantiles=False)
    r_off = run_simulation(m, n_trials=400, config=EngineCalibrationConfig(enable_duplicate_suppression=False, random_seed=42, bootstrap_resamples=0), track_resource_quantiles=False)
    assert r_on.tme_mean < r_off.tme_mean


def test_impact119_mode_outputs_valid_hstc_and_rtdc() -> None:
    crew = [CrewMember(id="C1", sex="male", num_evas=2), CrewMember(id="C2", sex="female", num_evas=2)]
    m = MissionProfile("IMP119", 32.0, crew, "cislunar", "fully_treated", dataset_mode="impact119")
    r = run_simulation(m, n_trials=400, config=EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0))
    assert r.dataset_mode == "impact119"
    assert r.prtdc is not None and 0.0 <= r.prtdc <= 1.0
    assert 0.0 <= r.plocl <= 1.0
    assert len(r.hstc_impairment) == 18
    assert all(0.0 <= val <= 100.0 for val in r.hstc_impairment.values())


def test_comorbidity_marginal_checklist_directional_increases() -> None:
    from imm_engine.simulator import _effective_crew_with_comorbidities

    # Verify direct clinical override (afib_history 0.15/PY) is NOT multiplied by age_60_69 (5x)
    stacked = CrewMember(id="S1", sex="male", comorbidities=["age_60_69", "afib_history"])
    eff_stacked = _effective_crew_with_comorbidities([stacked], load_dataset("comorbidities"), "imm100")[0]
    assert eff_stacked.condition_overrides["atrial_fibrillation_atrial_flutter"].mean == 0.15

    crew = [
        CrewMember(id="C1", sex="male"),
        CrewMember(id="C2", sex="male"),
        CrewMember(id="C3", sex="female"),
        CrewMember(id="C4", sex="female"),
    ]
    m = MissionProfile("CommTest", 180.0, crew, "leo", "medcap", dataset_mode="imm100")
    res = run_comorbidity_marginal_analysis(
        m,
        comorbidity_ids=["elevated_cac_100_plus", "history_nephrolithiasis", "afib_history"],
        n_trials=4000,
        config=EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0),
    )
    deltas = {d["comorbidity_id"]: d for d in res["isolated_comorbidity_deltas"]}
    assert deltas["elevated_cac_100_plus"]["delta_pevac"] > 0.0 or deltas["elevated_cac_100_plus"]["delta_plocl"] > 0.0
    assert deltas["history_nephrolithiasis"]["delta_pevac"] > 0.0
    assert deltas["afib_history"]["delta_pevac"] > 0.0
    comb = res["combined_commercial_profile"]
    assert comb["delta_pevac"] > 0.0
    assert comb["delta_chi"] < 0.0
