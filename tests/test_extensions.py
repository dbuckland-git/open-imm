"""Automated verification suite for Technical Extensions 1, 2, and 3."""

from __future__ import annotations

import json
import math

from imm_engine import (
    CrewMember,
    IncidenceOverride,
    MissionProfile,
    evaluate_kit_metrics,
    get_mission_presets,
    load_dataset,
    optimize_kit_greedy,
    parse_custom_kit_csv,
    run_simulation,
    size_kit_by_demand,
)
from tests.test_api import _call_asgi


def test_impact119_resource_crosswalk_integrity() -> None:
    res_catalog = load_dataset("resources")["resources"]
    assert len(res_catalog) == 199

    imp = load_dataset("impact119")
    conditions = imp["conditions"]
    assert len(conditions) == 118

    valid_provenances = {
        "imm100_exact",
        "imm100_crosswalk",
        "imm100_merged_crosswalk",
        "curated_2023_clinical",
    }
    total_links = 0
    for c in conditions:
        assert "imm100_crosswalk" in c
        assert c.get("resource_mapping_provenance") in valid_provenances, f"Missing/invalid provenance on {c['condition_id']}"
        links = c.get("resources", [])
        assert len(links) > 0, f"Empty resources list on {c['condition_id']}"
        for r in links:
            assert r["resource_id"] in res_catalog, f"Unknown resource {r['resource_id']} in {c['condition_id']}"
            assert float(r["req_bc"]) >= 0.0 and float(r["req_wc"]) >= 0.0
            total_links += 1

    assert total_links >= 1500


def test_impact119_medcap_sizing_and_optimization() -> None:
    crew = [
        CrewMember(id="CDR", sex="male", num_evas=4),
        CrewMember(id="FE1", sex="female", num_evas=4, contacts=True),
        CrewMember(id="PAX1", sex="male", num_evas=2, crowns=True),
        CrewMember(id="PAX2", sex="female", num_evas=2),
    ]
    m_medcap = MissionProfile(
        name="IMPACT MedCap Check",
        duration_days=90,
        dataset_mode="impact119",
        orbit_regime="lunar_surface",
        treatment_mode="medcap",
        crew=crew,
    )
    m_empty = MissionProfile(
        name="IMPACT Empty Kit Check",
        duration_days=90,
        dataset_mode="impact119",
        orbit_regime="lunar_surface",
        treatment_mode="custom_kit",
        custom_kit={},
        crew=crew,
    )
    m_ft = MissionProfile(
        name="IMPACT FT Check",
        duration_days=90,
        dataset_mode="impact119",
        orbit_regime="lunar_surface",
        treatment_mode="fully_treated",
        crew=crew,
    )

    r_med = run_simulation(m_medcap, n_trials=600)
    r_emp = run_simulation(m_empty, n_trials=600)
    r_ft = run_simulation(m_ft, n_trials=600)

    assert len(r_med.per_resource_stats) > 10
    assert r_med.prtdc is not None and math.isfinite(r_med.prtdc)
    assert len(r_med.hstc_impairment) == 18
    assert r_emp.chi_mean <= r_ft.chi_mean + 1e-6
    assert r_emp.prtdc is not None and r_ft.prtdc is not None
    assert r_emp.prtdc >= r_ft.prtdc - 1e-6

    sized = size_kit_by_demand(m_ft, service_level="p95", n_trials=500, lead_time_months=6.0)
    assert sized["dataset_mode"] == "impact119"
    assert len(sized["sized_kit"]) > 10
    assert sized["verified_outcome"]["prtdc"] is not None

    opt = optimize_kit_greedy(
        m_ft,
        max_mass_g=5000.0,
        max_volume_cm3=8000.0,
        objective="balanced",
        n_trials_surrogate=400,
        n_trials_verify=400,
        n_pareto_points=3,
    )
    assert opt["dataset_mode"] == "impact119"
    assert 0.0 < opt["kit_metrics"]["total_mass_g"] <= 5000.0
    assert opt["kit_metrics"]["total_volume_cm3"] <= 8000.0
    assert len(opt["optimized_kit"]) >= 3
    assert opt["verified_outcome"]["prtdc"] is not None


def test_per_condition_overrides_and_csv_parser() -> None:
    # 1. Per-condition overrides (RR, direct rate, direct proportion, env-trigger fixed)
    m_imm_base = MissionProfile(
        name="IMM Base",
        duration_days=90,
        dataset_mode="imm100",
        treatment_mode="fully_treated",
        crew=[CrewMember(id="C1", sex="male")],
    )
    m_imm_ov = MissionProfile(
        name="IMM Overridden",
        duration_days=90,
        dataset_mode="imm100",
        treatment_mode="fully_treated",
        crew=[
            CrewMember(
                id="C1",
                sex="male",
                condition_overrides={
                    "headache_late": IncidenceOverride(relative_risk=4.0),
                    "space_motion_sickness_space_adaptation": IncidenceOverride(override_type="proportion", override_dist="fixed", mean=0.85),
                    "acute_radiation_syndrome": IncidenceOverride(override_type="rate", override_dist="fixed", mean=2.0),
                },
            )
        ],
    )
    r_base = run_simulation(m_imm_base, n_trials=600)
    r_ov = run_simulation(m_imm_ov, n_trials=600)
    assert r_ov.per_condition_stats["headache_late"]["mean_occurrences"] > r_base.per_condition_stats["headache_late"]["mean_occurrences"] * 2.0
    assert r_ov.per_condition_stats["space_motion_sickness_space_adaptation"]["p_ge_1"] > 0.70
    assert r_ov.per_condition_stats["acute_radiation_syndrome"]["mean_occurrences"] > 0.15

    # IMPACT-119 override parity
    m_imp_ov = MissionProfile(
        name="IMP Overridden",
        duration_days=60,
        dataset_mode="impact119",
        treatment_mode="fully_treated",
        crew=[
            CrewMember(
                id="C1",
                sex="female",
                condition_overrides={
                    "headache": IncidenceOverride(override_type="rate", override_dist="fixed", mean=4.0),
                },
            )
        ],
    )
    r_imp = run_simulation(m_imp_ov, n_trials=400)
    assert r_imp.per_condition_stats["headache"]["mean_occurrences"] > 0.35

    # 2. CSV Manifest Parser
    csv_payload = (
        "resource_id,canonical_name,qty,unit_mass_g,unit_volume_cm3\n"
        "abilify_aripiprazole_5_mg,Abilify (Aripiprazole) 5 mg,5,2.5,3.0\n"
        ",Motrin (Ibuprofen) 400mg,24,,\n"
        ",EpiPen,2,,\n"
        ",Nonexistent Alien Nanobot Kit,3,,\n"
    )
    parsed = parse_custom_kit_csv(csv_payload, duration_days=30, lead_time_months=6.0)
    assert parsed["matched_count"] == 3
    assert parsed["matched_kit"]["abilify_aripiprazole_5_mg"] == 5.0
    assert parsed["matched_kit"]["motrin_ibuprofen_400mg"] == 24.0
    assert parsed["matched_kit"]["epipen_1_1000"] == 2.0
    assert parsed["mass_vol_overrides"]["abilify_aripiprazole_5_mg"] == {"unit_mass_g": 2.5, "unit_volume_cm3": 3.0}
    assert len(parsed["unmatched_rows"]) == 1
    assert parsed["unmatched_rows"][0]["raw_name"] == "Nonexistent Alien Nanobot Kit"


def test_periodic_resupply_depletion_and_expiry_mitigation() -> None:
    crew = [
        CrewMember(
            id="PAX1",
            sex="male",
            condition_overrides={
                "headache_late": IncidenceOverride(override_type="rate", override_dist="fixed", mean=8.0),
            },
        ),
        CrewMember(
            id="PAX2",
            sex="female",
            condition_overrides={
                "headache_late": IncidenceOverride(override_type="rate", override_dist="fixed", mean=8.0),
            },
        ),
    ]
    tight_kit = {"motrin_ibuprofen_400mg": 4.0, "tylenol_acetaminophen_325_mg": 4.0}
    m_no_rs = MissionProfile(
        name="No Resupply 180d",
        duration_days=180,
        dataset_mode="imm100",
        treatment_mode="custom_kit",
        custom_kit=tight_kit,
        resupply_interval_days=None,
        crew=crew,
    )
    m_with_rs = MissionProfile(
        name="Resupply 60d in 180d",
        duration_days=180,
        dataset_mode="imm100",
        treatment_mode="custom_kit",
        custom_kit=tight_kit,
        resupply_interval_days=60,
        crew=crew,
    )
    r_no = run_simulation(m_no_rs, n_trials=500)
    r_rs = run_simulation(m_with_rs, n_trials=500)

    assert r_no.resupply_summary is None
    assert r_rs.resupply_summary is not None
    assert r_rs.resupply_summary["resupply_cycles"] == 3
    assert r_rs.resupply_summary["restock_events"] == 2
    assert r_rs.resupply_summary["mean_total_restocked_mass_kg"] > 0.0
    assert r_rs.per_resource_stats["motrin_ibuprofen_400mg"]["depletion_prob"] < r_no.per_resource_stats["motrin_ibuprofen_400mg"]["depletion_prob"]

    # Expiry mitigation on shelf life (EpiPen 24 mo max shelf life)
    kit = {"epipen_1_1000": 2.0, "motrin_ibuprofen_400mg": 10.0}
    audit_unmit = evaluate_kit_metrics(kit, duration_days=720, lead_time_months=6.0, resupply_interval_days=None)
    audit_mit = evaluate_kit_metrics(kit, duration_days=720, lead_time_months=6.0, resupply_interval_days=60.0)
    assert audit_mit["shelf_life_audit"]["required_months"] < audit_unmit["shelf_life_audit"]["required_months"]
    assert audit_unmit["shelf_life_audit"]["counts"]["expired_max"] >= 1
    assert audit_mit["shelf_life_audit"]["counts"]["expired_max"] == 0
    assert audit_mit["shelf_life_audit"]["mitigated_expiry_count"] >= 1


def test_lunar_surface_eva_dust_dcs_and_imm100_invariance() -> None:
    presets = {p["preset_id"]: p for p in get_mission_presets()}
    assert "commercial_leo_station_180d_resupplied" in presets
    assert "lunar_south_pole_base_180d" in presets
    assert presets["commercial_leo_station_180d_resupplied"]["resupply_interval_days"] == 60.0
    assert presets["lunar_south_pole_base_180d"]["resupply_interval_days"] == 90.0
    assert presets["lunar_south_pole_base_180d"]["orbit_regime"] == "lunar_surface"

    lunar_crew = [CrewMember(id="C1", sex="male", num_evas=48), CrewMember(id="C2", sex="female", num_evas=48)]
    r_none = run_simulation(
        MissionProfile(
            name="Lunar Dust None",
            duration_days=180,
            dataset_mode="impact119",
            orbit_regime="lunar_surface",
            lunar_dust_mitigation="none",
            eva_dcs_risk_multiplier=1.5,
            treatment_mode="fully_treated",
            crew=lunar_crew,
        ),
        n_trials=800,
    )
    r_suitport = run_simulation(
        MissionProfile(
            name="Lunar Suitport",
            duration_days=180,
            dataset_mode="impact119",
            orbit_regime="lunar_surface",
            lunar_dust_mitigation="suitport_enhanced",
            eva_dcs_risk_multiplier=0.4,
            treatment_mode="fully_treated",
            crew=lunar_crew,
        ),
        n_trials=800,
    )
    assert (
        r_none.per_condition_stats["dust_exposure_lunar_eva_habitat"]["mean_occurrences"]
        > r_suitport.per_condition_stats["dust_exposure_lunar_eva_habitat"]["mean_occurrences"]
    )
    assert (
        r_none.per_condition_stats["eva_related_decompression_sickness"]["mean_occurrences"]
        > r_suitport.per_condition_stats["eva_related_decompression_sickness"]["mean_occurrences"]
    )

    # Strict IMM-100 baseline invariance with default new fields
    base_a = run_simulation(
        MissionProfile(
            name="IMM100 Inv A",
            duration_days=30,
            dataset_mode="imm100",
            orbit_regime="leo",
            treatment_mode="medcap",
            crew=[CrewMember(id="C1", sex="male"), CrewMember(id="C2", sex="female")],
        ),
        n_trials=500,
    )
    base_b = run_simulation(
        MissionProfile(
            name="IMM100 Inv B",
            duration_days=30,
            dataset_mode="imm100",
            orbit_regime="leo",
            treatment_mode="medcap",
            resupply_interval_days=None,
            lunar_dust_mitigation="standard_airlock",
            eva_dcs_risk_multiplier=1.0,
            crew=[CrewMember(id="C1", sex="male"), CrewMember(id="C2", sex="female")],
        ),
        n_trials=500,
    )
    assert base_a.tme_mean == base_b.tme_mean
    assert base_a.chi_mean == base_b.chi_mean
    assert base_a.pevac == base_b.pevac


def test_extension_api_endpoints() -> None:
    st_cat, _, body_cat = _call_asgi("GET", "/api/catalog")
    assert st_cat == 200
    cat = json.loads(body_cat.decode("utf-8"))
    assert len(cat["mission_presets"]) >= 8
    assert "baseline_mean" in cat["conditions_imm100"][0]
    assert "resource_mapping_provenance" in cat["conditions_impact119"][0]

    st_csv, _, body_csv = _call_asgi(
        "POST",
        "/api/kit/parse-csv",
        json_body={
            "csv_text": "resource_id,qty\nmotrin_ibuprofen_400mg,10\nUnknownItem,2\n",
            "duration_days": 180,
            "lead_time_months": 6.0,
            "resupply_interval_days": 60.0,
        },
    )
    assert st_csv == 200
    parsed = json.loads(body_csv.decode("utf-8"))
    assert parsed["matched_count"] == 1
    assert parsed["matched_kit"]["motrin_ibuprofen_400mg"] == 10.0
    assert len(parsed["unmatched_rows"]) == 1

    st_opt, _, body_opt = _call_asgi(
        "POST",
        "/api/kit/optimize",
        json_body={
            "mission": {
                "name": "API IMPACT Opt",
                "duration_days": 60,
                "dataset_mode": "impact119",
                "orbit_regime": "lunar_surface",
                "treatment_mode": "medcap",
                "resupply_interval_days": 30,
                "lunar_dust_mitigation": "suitport_enhanced",
                "eva_dcs_risk_multiplier": 0.4,
                "crew": [{"id": "C1", "sex": "male", "num_evas": 12}],
            },
            "max_mass_g": 4500.0,
            "max_volume_cm3": 7000.0,
            "objective": "balanced",
            "n_trials_surrogate": 300,
            "n_trials_verify": 300,
            "n_pareto_points": 3,
        },
    )
    assert st_opt == 200
    opt = json.loads(body_opt.decode("utf-8"))
    assert opt["dataset_mode"] == "impact119"
    assert len(opt["optimized_kit"]) >= 1
    assert opt["verified_outcome"]["prtdc"] is not None

    st_sim, _, body_sim = _call_asgi(
        "POST",
        "/api/simulate",
        json_body={
            "mission": {
                "name": "API Lunar Resupply",
                "duration_days": 180,
                "dataset_mode": "impact119",
                "orbit_regime": "lunar_surface",
                "treatment_mode": "medcap",
                "resupply_interval_days": 90,
                "lunar_dust_mitigation": "suitport_enhanced",
                "eva_dcs_risk_multiplier": 0.4,
                "crew": [{"id": "C1", "sex": "female", "num_evas": 24}],
            },
            "n_trials": 350,
            "seed": 42,
        },
    )
    assert st_sim == 200
    sim = json.loads(body_sim.decode("utf-8"))
    assert sim["dataset_mode"] == "impact119"
    assert sim["resupply_summary"] is not None
    assert sim["resupply_summary"]["resupply_cycles"] == 2
    assert len(sim["top_resources"]) > 0
