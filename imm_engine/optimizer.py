"""Phase 3 Medical Kit Sizer, Mass/Volume Constrained Greedy Optimizer, and Commercial Presets."""

from __future__ import annotations

import csv
import io
import math
import re
import time
from dataclasses import replace
from typing import Any, Callable, Literal

from imm_engine.config import EngineCalibrationConfig
from imm_engine.models import CrewMember, MissionProfile, SimulationResult
from imm_engine.simulator import load_dataset, normalize_kit_dict, run_simulation

GRAMS_PER_LB = 453.59237
AVG_DAYS_PER_MONTH = 30.4375

OBJECTIVE_WEIGHTS: dict[str, tuple[float, float, float]] = {
    # (w_evac, w_locl, w_chi_pct)
    "balanced": (120.0, 450.0, 1.0),
    "min_evac": (500.0, 150.0, 0.2),
    "min_locl": (50.0, 2000.0, 0.1),
    "max_chi": (25.0, 80.0, 5.0),
}


def get_mission_presets() -> list[dict[str, Any]]:
    """Return built-in Commercial LEO and Lunar / Moon Base Design Reference Missions."""
    return [
        {
            "preset_id": "commercial_leo_14d",
            "name": "Commercial LEO Capsule (14-Day)",
            "subtitle": "Crew Dragon / Starliner-class 4-crew (2M/2F) with typical mixed commercial passengers",
            "duration_days": 14.0,
            "orbit_regime": "leo",
            "treatment_mode": "medcap",
            "suggested_mass_kg": 6.0,
            "suggested_volume_l": 9.5,
            "crew": [
                {"id": "CDR-1", "sex": "male", "num_evas": 0, "comorbidities": []},
                {
                    "id": "PAX-2",
                    "sex": "male",
                    "crowns": True,
                    "num_evas": 0,
                    "comorbidities": ["age_60_69", "hypertension_controlled", "dental_crowns_restorations"],
                },
                {
                    "id": "PAX-3",
                    "sex": "female",
                    "num_evas": 0,
                    "comorbidities": ["age_50_59", "history_nephrolithiasis", "gerd_pud_history"],
                },
                {
                    "id": "PAX-4",
                    "sex": "female",
                    "contacts": True,
                    "prior_abdominal_surgery": True,
                    "num_evas": 0,
                    "comorbidities": ["age_50_59", "migraine_history", "prior_abdominal_surgery", "contact_lens_wearer"],
                },
            ],
        },
        {
            "preset_id": "commercial_station_30d",
            "name": "Commercial LEO Station (30-Day)",
            "subtitle": "Haven / Starlab / Axiom-class 4-crew orbital research mission (2 EVAs/crew)",
            "duration_days": 30.0,
            "orbit_regime": "leo",
            "treatment_mode": "medcap",
            "suggested_mass_kg": 12.0,
            "suggested_volume_l": 18.0,
            "crew": [
                {"id": "CDR-1", "sex": "male", "num_evas": 2, "comorbidities": []},
                {"id": "PLT-2", "sex": "female", "crowns": True, "num_evas": 2, "comorbidities": ["dental_crowns_restorations"]},
                {"id": "PAX-3", "sex": "male", "num_evas": 0, "comorbidities": ["age_50_59", "elevated_cac_1_99"]},
                {"id": "PAX-4", "sex": "female", "contacts": True, "num_evas": 0, "comorbidities": ["migraine_history", "contact_lens_wearer"]},
            ],
        },
        {
            "preset_id": "lunar_base_30d",
            "name": "Lunar Surface Base (30-Day)",
            "subtitle": "Commercial / Artemis surface habitation DRM (4-crew 2M/2F, 8 Surface EVAs)",
            "duration_days": 30.0,
            "orbit_regime": "lunar_surface",
            "treatment_mode": "medcap",
            "suggested_mass_kg": 15.0,
            "suggested_volume_l": 22.0,
            "crew": [
                {"id": "Crew-1", "sex": "male", "crowns": True, "num_evas": 2, "comorbidities": ["dental_crowns_restorations"]},
                {"id": "Crew-2", "sex": "female", "contacts": True, "num_evas": 2, "comorbidities": ["contact_lens_wearer"]},
                {"id": "Crew-3", "sex": "male", "num_evas": 2, "comorbidities": []},
                {"id": "Crew-4", "sex": "female", "num_evas": 2, "comorbidities": []},
            ],
        },
        {
            "preset_id": "artemis_iv_32d",
            "name": "Artemis IV Cislunar DRM (32-Day)",
            "subtitle": "NASA S-20221028-451 validation benchmark (4-crew 2M/2F, 4 Cislunar EVAs)",
            "duration_days": 32.0,
            "orbit_regime": "cislunar",
            "treatment_mode": "fully_treated",
            "suggested_mass_kg": 9.07,
            "suggested_volume_l": 13.72,
            "crew": [
                {"id": "Crew-1", "sex": "male", "crowns": True, "num_evas": 1, "comorbidities": []},
                {"id": "Crew-2", "sex": "male", "crowns": True, "num_evas": 1, "comorbidities": []},
                {"id": "Crew-3", "sex": "female", "crowns": True, "num_evas": 1, "comorbidities": []},
                {"id": "Crew-4", "sex": "female", "crowns": True, "num_evas": 1, "comorbidities": []},
            ],
        },
        {
            "preset_id": "lunar_base_90d",
            "name": "Extended Lunar Base (90-Day)",
            "subtitle": "Sustained Lunar South Pole outpost (4-crew 2M/2F, 16 Surface EVAs, long shelf-life sensitivity)",
            "duration_days": 90.0,
            "orbit_regime": "lunar_surface",
            "treatment_mode": "medcap",
            "suggested_mass_kg": 21.15,
            "suggested_volume_l": 29.75,
            "crew": [
                {"id": "Crew-1", "sex": "male", "crowns": True, "num_evas": 4, "comorbidities": ["dental_crowns_restorations"]},
                {"id": "Crew-2", "sex": "female", "contacts": True, "num_evas": 4, "comorbidities": ["contact_lens_wearer"]},
                {"id": "Crew-3", "sex": "male", "num_evas": 4, "comorbidities": ["age_50_59"]},
                {"id": "Crew-4", "sex": "female", "num_evas": 4, "comorbidities": []},
            ],
        },
        {
            "preset_id": "iss_pra_180d",
            "name": "ISS 6-Month Expedition (180-Day)",
            "subtitle": "NASA ISS IMM PRA 2021 (S-20200330-426) 6-crew LEO benchmark",
            "duration_days": 180.0,
            "orbit_regime": "leo",
            "treatment_mode": "fully_treated",
            "suggested_mass_kg": 50.4,
            "suggested_volume_l": 95.1,
            "crew": [
                {"id": "Crew-1", "sex": "female", "crowns": True, "cac": False, "contacts": False, "prior_abdominal_surgery": False, "num_evas": 2, "comorbidities": []},
                {"id": "Crew-2", "sex": "male", "crowns": True, "cac": False, "contacts": False, "prior_abdominal_surgery": False, "num_evas": 2, "comorbidities": []},
                {"id": "Crew-3", "sex": "male", "crowns": True, "cac": False, "contacts": False, "prior_abdominal_surgery": False, "num_evas": 0, "comorbidities": []},
                {"id": "Crew-4", "sex": "female", "crowns": True, "cac": False, "contacts": True, "prior_abdominal_surgery": False, "num_evas": 0, "comorbidities": []},
                {"id": "Crew-5", "sex": "male", "crowns": True, "cac": False, "contacts": False, "prior_abdominal_surgery": False, "num_evas": 0, "comorbidities": []},
                {"id": "Crew-6", "sex": "female", "crowns": True, "cac": False, "contacts": False, "prior_abdominal_surgery": False, "num_evas": 0, "comorbidities": []},
            ],
        },
        {
            "preset_id": "commercial_leo_station_180d_resupplied",
            "name": "Commercial LEO Station (180d · 60d Resupply)",
            "subtitle": "Axiom / Orbital Reef-class 4-crew 180-day station rotation with Cygnus/Dragon 60-day cargo resupply",
            "duration_days": 180.0,
            "orbit_regime": "leo",
            "treatment_mode": "medcap",
            "resupply_interval_days": 60.0,
            "lunar_dust_mitigation": "standard_airlock",
            "eva_dcs_risk_multiplier": 1.0,
            "suggested_mass_kg": 14.0,
            "suggested_volume_l": 22.0,
            "crew": [
                {"id": "CDR-1", "sex": "male", "num_evas": 2, "comorbidities": []},
                {"id": "PLT-2", "sex": "female", "crowns": True, "num_evas": 2, "comorbidities": ["dental_crowns_restorations"]},
                {"id": "PAX-3", "sex": "male", "num_evas": 2, "comorbidities": ["age_50_59", "elevated_cac_1_99"]},
                {"id": "PAX-4", "sex": "female", "contacts": True, "num_evas": 2, "comorbidities": ["migraine_history", "contact_lens_wearer"]},
            ],
        },
        {
            "preset_id": "lunar_south_pole_base_180d",
            "name": "Lunar South Pole Base (180d · 90d Resupply)",
            "subtitle": "Sustained Artemis-class 4-crew surface outpost (96 Surface EVAs, Suitport dust mitigation, 8.2 psi suit/hab, 90d cargo resupply)",
            "duration_days": 180.0,
            "orbit_regime": "lunar_surface",
            "treatment_mode": "medcap",
            "resupply_interval_days": 90.0,
            "lunar_dust_mitigation": "suitport_enhanced",
            "eva_dcs_risk_multiplier": 0.25,
            "suggested_mass_kg": 22.0,
            "suggested_volume_l": 32.0,
            "crew": [
                {"id": "CDR-1", "sex": "male", "crowns": True, "num_evas": 24, "comorbidities": ["dental_crowns_restorations"]},
                {"id": "PLT-2", "sex": "female", "contacts": True, "num_evas": 24, "comorbidities": ["contact_lens_wearer"]},
                {"id": "GEO-3", "sex": "male", "num_evas": 24, "comorbidities": ["age_50_59"]},
                {"id": "MED-4", "sex": "female", "num_evas": 24, "comorbidities": []},
            ],
        },
    ]


def get_preset_kits() -> dict[str, dict[str, Any]]:
    """Return built-in standard and exploration medical kits mapped to canonical resource IDs."""
    res_cat = load_dataset("resources")["resources"]
    bm = load_dataset("benchmarks")["orion_medkit_benchmarks"]

    iss_2020 = {rid: float(meta["iss_qty_available"]) for rid, meta in res_cat.items() if float(meta["iss_qty_available"]) > 0}
    orion_20lb = normalize_kit_dict(bm["S-20180815-406_orion_21day"]["kit_20lb_13721cc"], res_cat)
    orion_46lb = normalize_kit_dict(bm["S-20190904-417_orion_kit_validation"]["kit_46_63lb_29755cc"], res_cat)

    # 2023 ISS Modern MedCap: starts from ISS 2020 hardware/meds aligned with Diaz et al. (2024)
    # Note: retired meds not used in essential treatment or superseded still remain in catalog; here we mirror
    # operational ISS stocking aligned to 2023 Diaz formulary while retaining essential IMM clinical coverage.
    iss_2023_modern = dict(iss_2020)

    # Commercial LEO compact capsule kit (~5-6 kg starter baseline)
    compact_items = {
        "afrin_oxymetazoline_0_05_15ml_bottle": 2.0,
        "albuterol_inhaler_proventil_90_mcg_6_7_gm": 1.0,
        "ativan_lorazepam_1_mg_tablet": 15.0,
        "aspirin_325mg_tab": 20.0,
        "bacitracin_500_units_gm_28_gm_tube": 1.0,
        "bactrim_ds_sulfamethoxazole_trimethoprim_800_mg_160_mg_tablet": 28.0,
        "bandaid_strip": 15.0,
        "benadryl_25_mg_capsule": 20.0,
        "blood_oximeter": 1.0,
        "blood_pressure_monitor": 1.0,
        "blood_pressure_cuff_regular_large": 1.0,
        "burn_bandage": 4.0,
        "bzk_wipes": 30.0,
        "cleocin_clindamycin_300mg": 21.0,
        "cotton_swabs": 10.0,
        "cyclopentolate_1_15ml_bottle": 1.0,
        "dermabond_applicator_0_5ml": 2.0,
        "dextromethorphan_robitussin_15mg_capsule": 16.0,
        "dulcolax_bisacodyl_tablet_5mg": 16.0,
        "epipen_1_1000": 2.0,
        "ertapenem_1gm": 4.0,
        "erythromycin_ointment_0_5_3_5_gm_tube": 1.0,
        "eye_wash_goggles_tubing": 1.0,
        "eyewash_waste_water_bag": 3.0,
        "fluorescein_1mg_strips_2_strips": 4.0,
        "gauze_pads_4x4": 20.0,
        "imodium_loperamide_hcl_2_mg_tablet": 24.0,
        "iv_administration_set": 2.0,
        "iv_catheter_18g_20g_or_22g": 4.0,
        "iv_fluid_1l_1000ml": 1.0,
        "lidocaine_jelly_2_30ml_tube": 1.0,
        "lidocaine_xylocaine_plain_1_10ml_multi_dose_vial": 2.0,
        "lopressor_metoprolol_50_mg": 30.0,
        "medical_tape": 2.0,
        "motrin_ibuprofen_400mg": 60.0,
        "moxifloxacin_avelox_0_5_3ml_bottle": 1.0,
        "mupirocin_bactroban_2_22_gm_tube": 1.0,
        "nasal_packing_posterior_nasal_packing": 2.0,
        "needle_23g": 6.0,
        "nitrile_gloves_large_medium_and_small_pair": 10.0,
        "nitroglycerin_tablet_0_4mg": 10.0,
        "nonstick_bandage_telfa_pads": 10.0,
        "otoscope_head_handle_and_usb_cable": 1.0,
        "pack_of_12_ecg_electrodes": 2.0,
        "pepto_bismol_262mg_chewable_tabs": 24.0,
        "phenergan_promethazine_tablet_25_mg": 12.0,
        "prednisone_20_mg": 20.0,
        "prilosec_20mg": 28.0,
        "promethazine_phenergan_25mg_ml_1_ml_injectable": 8.0,
        "refresh_artificial_tears_carboxymethylcellulose_0_5_0_4ml_bottle": 20.0,
        "sam_splint_leg_arm_splint": 1.0,
        "space_station_eye_wash": 1.0,
        "stethoscope": 1.0,
        "sudafed_12_hour_pseudoephedrine_120_mg": 16.0,
        "syringe_10cc": 4.0,
        "syringe_3cc": 6.0,
        "tamsulosin_flomax_0_4mg_tablet": 14.0,
        "temporary_tooth_filling": 2.0,
        "thermometer": 1.0,
        "toradol_ketorolac_30mg_ml_2ml_single_dose_vial": 4.0,
        "tourniquet": 1.0,
        "tylenol_acetaminophen_325_mg": 60.0,
        "urine_catheter_short": 4.0,
        "urine_chemstrips": 6.0,
        "valacyclovir_1_gm_tablet": 21.0,
        "vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg": 16.0,
        "zantac_ranitidine_150_mg": 14.0,
        "zithromax_azithromycin_250_mg": 12.0,
        "zofran_ondansetron_8_mg_tablet": 16.0,
        "zolpidem_ambien_5mg_tablet": 30.0,
    }

    return {
        "iss_2020_medcap": {
            "kit_id": "iss_2020_medcap",
            "name": "ISS Full MedCap (IMM Baseline)",
            "description": "Complete 199-resource ISS baseline quantities from public NASA IMM legacy CliFF resource tables.",
            "quantities": iss_2020,
        },
        "iss_2023_modern": {
            "kit_id": "iss_2023_modern",
            "name": "ISS 2023 Formulary Aligned (Diaz et al. 2024)",
            "description": "ISS MedCap baseline cross-referenced with August 2023 formulary shelf-life & H2 updates.",
            "quantities": iss_2023_modern,
        },
        "orion_20lb_13721cc": {
            "kit_id": "orion_20lb_13721cc",
            "name": "Orion Exploration Kit (20 lb / 13,721 cm3, S-406)",
            "description": "NASA S-20180815-406 IMM-optimized 20 lb cislunar medical kit.",
            "quantities": orion_20lb,
        },
        "orion_46lb_29755cc": {
            "kit_id": "orion_46lb_29755cc",
            "name": "Orion Requestor Kit (46.6 lb / 29,755 cm3, S-417)",
            "description": "NASA S-20190904-417 clinician-translated Orion exploration kit manifest.",
            "quantities": orion_46lb,
        },
        "commercial_leo_compact": {
            "kit_id": "commercial_leo_compact",
            "name": "Commercial LEO Compact Starter (~4.6 kg)",
            "description": "Curated lightweight commercial capsule kit covering high-frequency LEO & urgent events.",
            "quantities": compact_items,
        },
        "empty": {
            "kit_id": "empty",
            "name": "Empty Kit (Untreated / Zero Supplies)",
            "description": "No onboard medical supplies.",
            "quantities": {},
        },
    }


def _effective_unit_mass_vol(
    rid: str,
    res_cat: dict[str, Any],
    mass_vol_overrides: dict[str, dict[str, float]] | None = None,
) -> tuple[float, float]:
    rmeta = res_cat[rid]
    mass_g = float(rmeta.get("unit_mass_g", 10.0))
    vol_cm3 = float(rmeta.get("unit_volume_cm3", 20.0))
    if mass_vol_overrides and rid in mass_vol_overrides:
        ov = mass_vol_overrides[rid]
        if "unit_mass_g" in ov and ov["unit_mass_g"] is not None:
            mass_g = max(0.01, float(ov["unit_mass_g"]))
        if "unit_volume_cm3" in ov and ov["unit_volume_cm3"] is not None:
            vol_cm3 = max(0.01, float(ov["unit_volume_cm3"]))
    return mass_g, vol_cm3


def evaluate_kit_metrics(
    kit: dict[str, float],
    duration_days: float = 14.0,
    lead_time_months: float = 6.0,
    mass_vol_overrides: dict[str, dict[str, float]] | None = None,
    resupply_interval_days: float | None = None,
) -> dict[str, Any]:
    """Compute mass, volume, category breakdown, and Diaz et al. (2024) shelf-life audit."""
    res_cat = load_dataset("resources")["resources"]
    norm_kit = normalize_kit_dict(kit, res_cat)

    total_mass_g = 0.0
    total_vol_cm3 = 0.0
    total_units = 0.0
    item_count = 0
    cat_breakdown: dict[str, dict[str, float]] = {}

    unmitigated_required_months = duration_days / AVG_DAYS_PER_MONTH + lead_time_months
    if resupply_interval_days is not None and 0.0 < resupply_interval_days < duration_days:
        effective_days = float(resupply_interval_days)
        resupply_cycles = int(math.ceil(duration_days / float(resupply_interval_days)))
    else:
        effective_days = float(duration_days)
        resupply_cycles = 1
    required_months = effective_days / AVG_DAYS_PER_MONTH + lead_time_months
    exp_counts = {"expired_max": 0, "caution_min": 0, "no_public_expiry": 0, "ok": 0}
    unmitigated_expired_max = 0
    flagged_items: list[dict[str, Any]] = []

    for rid, qty in sorted(norm_kit.items()):
        if qty <= 0.0 or rid not in res_cat:
            continue
        rmeta = res_cat[rid]
        item_count += 1
        total_units += qty
        u_mass, u_vol = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
        m = u_mass * qty
        v = u_vol * qty
        total_mass_g += m
        total_vol_cm3 += v

        cat = rmeta.get("category", "consumable_supply")
        cb = cat_breakdown.setdefault(cat, {"items": 0, "units": 0.0, "mass_g": 0.0, "volume_cm3": 0.0})
        cb["items"] += 1
        cb["units"] += qty
        cb["mass_g"] += m
        cb["volume_cm3"] += v

        f23 = rmeta.get("formulary_2023", {})
        if f23.get("in_2023_iss"):
            s_min = f23.get("shelf_life_min_months")
            s_max = f23.get("shelf_life_max_months")
            if s_max is not None and s_max < unmitigated_required_months:
                unmitigated_expired_max += 1
            if s_max is None:
                status = "no_public_expiry"
            elif s_max < required_months:
                status = "expired_max"
            elif s_min is not None and s_min < required_months:
                status = "caution_min"
            else:
                status = "ok"
            exp_counts[status] += 1
            if status in {"expired_max", "caution_min", "no_public_expiry"}:
                flagged_items.append({
                    "resource_id": rid,
                    "canonical_name": rmeta["canonical_name"],
                    "qty": qty,
                    "status": status,
                    "shelf_life_min_months": s_min,
                    "shelf_life_max_months": s_max,
                    "required_months": round(required_months, 1),
                    "pack": f23.get("pack"),
                })

    return {
        "total_mass_g": round(total_mass_g, 2),
        "total_mass_kg": round(total_mass_g / 1000.0, 3),
        "total_mass_lb": round(total_mass_g / GRAMS_PER_LB, 2),
        "total_volume_cm3": round(total_vol_cm3, 1),
        "total_volume_l": round(total_vol_cm3 / 1000.0, 2),
        "item_count": item_count,
        "total_units": round(total_units, 1),
        "category_breakdown": {
            k: {
                "items": int(v["items"]),
                "units": round(v["units"], 1),
                "mass_g": round(v["mass_g"], 1),
                "volume_cm3": round(v["volume_cm3"], 1),
            }
            for k, v in sorted(cat_breakdown.items())
        },
        "shelf_life_audit": {
            "required_months": round(required_months, 1),
            "unmitigated_required_months": round(unmitigated_required_months, 1),
            "resupply_interval_days": resupply_interval_days,
            "resupply_cycles": resupply_cycles,
            "unmitigated_expired_max": unmitigated_expired_max,
            "mitigated_expiry_count": max(0, unmitigated_expired_max - exp_counts["expired_max"]),
            "mission_months": round(duration_days / AVG_DAYS_PER_MONTH, 2),
            "lead_time_months": round(lead_time_months, 1),
            "counts": exp_counts,
            "flagged_items": sorted(
                flagged_items,
                key=lambda x: (
                    0 if x["status"] == "expired_max" else (1 if x["status"] == "caution_min" else 2),
                    x["shelf_life_max_months"] or 999,
                    x["canonical_name"],
                ),
            ),
        },
    }


def _sim_summary_dict(r: SimulationResult) -> dict[str, Any]:
    return {
        "dataset_mode": r.dataset_mode,
        "tme_mean": r.tme_mean,
        "tme_ci95": list(r.tme_ci95),
        "chi_mean": r.chi_mean,
        "chi_ci95": list(r.chi_ci95),
        "pevac": r.pevac,
        "pevac_ci95": list(r.pevac_ci95),
        "prtdc": r.prtdc,
        "plocl": r.plocl,
        "plocl_ci95": list(r.plocl_ci95),
        "n_trials": r.n_trials,
        "runtime_sec": round(r.runtime_sec, 3),
    }


def size_kit_by_demand(
    mission: MissionProfile,
    service_level: Literal["p50", "p90", "p95", "p99", "max"] = "p95",
    baseline_kit: dict[str, float] | None = None,
    n_trials: int = 3000,
    lead_time_months: float = 6.0,
    mass_vol_overrides: dict[str, dict[str, float]] | None = None,
    config: EngineCalibrationConfig | None = None,
) -> dict[str, Any]:
    """Compute demand-quantile medical kit sizing for any crew/comorbidity profile."""
    t0 = time.perf_counter()
    cfg = config or EngineCalibrationConfig(use_adaptive_convergence=False, bootstrap_resamples=200)
    res_cat = load_dataset("resources")["resources"]

    ft_mission = replace(mission, name=f"{mission.name} [Sizer Demand]", treatment_mode="fully_treated", custom_kit=None)
    ft_res = run_simulation(ft_mission, n_trials=n_trials, config=cfg, track_resource_quantiles=True)

    q_key = "max_qty" if service_level == "max" else service_level
    sized_kit: dict[str, float] = {}
    items: list[dict[str, Any]] = []

    base_map = (
        normalize_kit_dict(baseline_kit, res_cat)
        if baseline_kit is not None
        else {rid: float(m["iss_qty_available"]) for rid, m in res_cat.items() if float(m["iss_qty_available"]) > 0}
    )

    ds_conds = load_dataset(mission.dataset_mode)["conditions"]
    excluded_ids = set(mission.excluded_condition_ids or set())
    min_course: dict[str, float] = {}
    for cond in ds_conds:
        if cond["condition_id"] in excluded_ids:
            continue
        for ritem in cond.get("resources", []):
            rid_r = ritem["resource_id"]
            pos_reqs = [float(x) for x in (ritem["req_bc"], ritem["req_wc"]) if x > 0]
            if pos_reqs:
                m_req = max(pos_reqs)
                if rid_r not in min_course or m_req > min_course[rid_r]:
                    min_course[rid_r] = m_req

    for rid, rstats in sorted(ft_res.per_resource_stats.items()):
        rmeta = res_cat[rid]
        max_q = float(rstats["max_qty"])
        if max_q <= 0.0:
            continue
        course_floor = float(min(max_q, math.ceil(min_course.get(rid, 1.0))))
        if not rmeta["consumable"]:
            rec_qty = float(max(1, math.ceil(max_q)))
        else:
            raw_target = float(rstats.get(q_key, 0.0))
            if raw_target > 0.0:
                rec_qty = float(max(1, math.ceil(raw_target), int(course_floor)))
            elif float(rstats["mean_qty"]) > 0.0:
                rec_qty = float(max(1, int(course_floor)))
            else:
                rec_qty = 0.0
        if rec_qty <= 0.0:
            continue
        sized_kit[rid] = rec_qty
        u_mass, u_vol = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
        b_qty = float(base_map.get(rid, 0.0))
        items.append({
            "resource_id": rid,
            "canonical_name": rmeta["canonical_name"],
            "category": rmeta.get("category", "consumable_supply"),
            "consumable": bool(rmeta["consumable"]),
            "recommended_qty": rec_qty,
            "baseline_qty": b_qty,
            "delta_vs_baseline": rec_qty - b_qty,
            "mean_qty": round(float(rstats["mean_qty"]), 4),
            "p90": float(rstats["p90"]),
            "p95": float(rstats["p95"]),
            "p99": float(rstats["p99"]),
            "max_qty": max_q,
            "total_mass_g": round(u_mass * rec_qty, 2),
            "total_volume_cm3": round(u_vol * rec_qty, 1),
            "formulary_2023": rmeta.get("formulary_2023", {}),
        })

    items.sort(key=lambda x: (-x["mean_qty"], -x["total_mass_g"], x["canonical_name"]))
    kit_metrics = evaluate_kit_metrics(
        sized_kit,
        duration_days=mission.duration_days,
        lead_time_months=lead_time_months,
        mass_vol_overrides=mass_vol_overrides,
        resupply_interval_days=mission.resupply_interval_days,
    )

    ver_mission = replace(mission, name=f"{mission.name} [Sized {service_level.upper()}]", treatment_mode="custom_kit", custom_kit=sized_kit)
    ver_res = run_simulation(ver_mission, n_trials=n_trials, config=cfg, track_resource_quantiles=True)

    baseline_diff = []
    all_rids = set(sized_kit.keys()) | set(base_map.keys())
    for rid in sorted(all_rids):
        sq = float(sized_kit.get(rid, 0.0))
        bq = float(base_map.get(rid, 0.0))
        if abs(sq - bq) > 1e-6:
            baseline_diff.append({
                "resource_id": rid,
                "canonical_name": res_cat[rid]["canonical_name"],
                "sized_qty": sq,
                "baseline_qty": bq,
                "delta": sq - bq,
            })
    baseline_diff.sort(key=lambda x: -abs(x["delta"]))

    mapping_note = (
        "IMPACT-119 Kit Sizer uses Open-IMM's 118-condition IMM-100 crosswalk + curated 2023 clinical & Diaz formulary links."
        if mission.dataset_mode == "impact119"
        else ""
    )

    return {
        "mission_name": mission.name,
        "dataset_mode": mission.dataset_mode,
        "resource_mapping_note": mapping_note,
        "service_level": service_level,
        "sized_kit": sized_kit,
        "kit_metrics": kit_metrics,
        "verified_outcome": _sim_summary_dict(ver_res),
        "fully_treated_outcome": _sim_summary_dict(ft_res),
        "items": items,
        "baseline_diff": baseline_diff[:40],
        "runtime_sec": round(time.perf_counter() - t0, 2),
    }


def _mid(pair: list[float] | tuple[float, float] | dict[str, float]) -> float:
    if isinstance(pair, dict):
        return 0.5 * (float(pair["min"]) + float(pair["max"]))
    return 0.5 * (float(pair[0]) + float(pair[1]))


def optimize_kit_greedy(
    mission: MissionProfile,
    max_mass_g: float,
    max_volume_cm3: float,
    objective: Literal["balanced", "min_evac", "min_locl", "max_chi"] = "balanced",
    locked_kit: dict[str, float] | None = None,
    mass_vol_overrides: dict[str, dict[str, float]] | None = None,
    n_trials_surrogate: int = 2500,
    n_trials_verify: int = 2000,
    n_pareto_points: int = 7,
    lead_time_months: float = 6.0,
    config: EngineCalibrationConfig | None = None,
    progress_callback: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Optimize medical kit under Mass & Volume limits using greedy marginal clinical utility + CRN MC verification."""
    if max_mass_g <= 0 or max_volume_cm3 <= 0:
        raise ValueError("max_mass_g and max_volume_cm3 must be positive.")

    t0 = time.perf_counter()
    cfg_base = config or EngineCalibrationConfig()
    cfg_crn = replace(cfg_base, use_adaptive_convergence=False, bootstrap_resamples=200)

    res_cat = load_dataset("resources")["resources"]
    ds_conds = load_dataset(mission.dataset_mode)["conditions"]

    # Validate locked_kit
    cur_kit: dict[str, float] = {}
    used_mass = 0.0
    used_vol = 0.0
    if locked_kit:
        cur_kit = normalize_kit_dict(locked_kit, res_cat)
        for rid, q in cur_kit.items():
            u_m, u_v = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
            used_mass += u_m * q
            used_vol += u_v * q
    if used_mass > max_mass_g + 1e-6 or used_vol > max_volume_cm3 + 1e-6:
        raise ValueError(
            f"Locked items ({used_mass:.1f} g, {used_vol:.1f} cm3) exceed budget ({max_mass_g:.1f} g, {max_volume_cm3:.1f} cm3)."
        )

    # Stage 1: Surrogate simulation under fully_treated to capture exact crew+comorbidity demand & incidence
    if progress_callback:
        progress_callback("Stage 1: Estimating crew demand under Fully Treated baseline...")
    ft_mission = replace(mission, name=f"{mission.name} [Opt FT]", treatment_mode="fully_treated", custom_kit=None)
    ft_res = run_simulation(ft_mission, n_trials=n_trials_surrogate, config=cfg_crn, track_resource_quantiles=True)

    # Stage 2: Precompute condition expected value V_c and resource links
    w_evac, w_locl, w_chi = OBJECTIVE_WEIGHTS.get(objective, OBJECTIVE_WEIGHTS["balanced"])
    total_crew_hours = max(mission.mission_hours * max(mission.crew_size, 1), 1.0)
    # Approximate remaining hours for unresolved CP3 impairment (~50% of mission left at median onset, capped tightly)
    approx_cp3_rem_hrs = min(mission.mission_hours * 0.45, 720.0)

    cond_by_id = {c["condition_id"]: c for c in ds_conds}
    # Link each essential resource to its condition marginal contribution lines
    # rid -> list[(cid, cond_value, req_qty, n_ess_in_side, is_consumable)]
    res_links: dict[str, list[tuple[str, float, float, int, bool]]] = {rid: [] for rid in res_cat}
    cond_meta_summary: dict[str, dict[str, Any]] = {}

    is_imm100 = mission.dataset_mode == "imm100"
    side_specs = (
        (("treated_bc", "untreated_bc", "req_bc"), ("treated_wc", "untreated_wc", "req_wc"))
        if is_imm100
        else (("tbc", "utbc", "req_bc"), ("twc", "utwc", "req_wc"))
    )

    for cid, cstats in ft_res.per_condition_stats.items():
        occ = float(cstats["mean_occurrences"])
        if occ <= 0.0:
            continue
        cond = cond_by_id.get(cid)
        if not cond or not cond.get("resources"):
            continue

        p_bc = _mid(cond["bc_prob_range"])
        p_wc = max(0.0, 1.0 - p_bc)
        sc = cond["scenarios"]

        for side_prob, (s_tr_k, s_ut_k, req_key) in zip((p_bc, p_wc), side_specs):
            if side_prob <= 0.0:
                continue
            s_tr = sc[s_tr_k]
            s_ut = sc[s_ut_k]
            ess_lines = [r for r in cond["resources"] if r["essential"] and r[req_key] > 0.0 and r["resource_id"] in res_cat]
            if not ess_lines:
                continue

            if is_imm100:
                d_evac = max(0.0, _mid(s_ut["cp3_evac"]) - _mid(s_tr["cp3_evac"]))
                d_locl = max(0.0, _mid(s_ut["cp3_locl"]) - _mid(s_tr["cp3_locl"]))
                qtl_tr = (
                    _mid(s_tr["cp1_fi"]) * _mid(s_tr["cp1_dur_hrs"])
                    + _mid(s_tr["cp2_fi"]) * _mid(s_tr["cp2_dur_hrs"])
                    + _mid(s_tr["cp3_fi"]) * approx_cp3_rem_hrs
                )
                qtl_ut = (
                    _mid(s_ut["cp1_fi"]) * _mid(s_ut["cp1_dur_hrs"])
                    + _mid(s_ut["cp2_fi"]) * _mid(s_ut["cp2_dur_hrs"])
                    + _mid(s_ut["cp3_fi"]) * approx_cp3_rem_hrs
                )
            else:
                d_evac = max(0.0, _mid(s_ut["cp3_rtdc"]) - _mid(s_tr["cp3_rtdc"]))
                d_locl = max(0.0, _mid(s_ut["cp3_locl"]) - _mid(s_tr["cp3_locl"]))
                cp2_tr_mid = 0.5 * (float(s_tr["cp2_dur_min_hrs"]) + float(s_tr["cp2_dur_max_hrs"]))
                cp2_ut_mid = 0.5 * (float(s_ut["cp2_dur_min_hrs"]) + float(s_ut["cp2_dur_max_hrs"]))
                qtl_tr = (
                    float(s_tr["cp1_ti"]) * float(s_tr["cp1_dur_hrs"])
                    + float(s_tr["cp2_ti"]) * cp2_tr_mid
                    + float(s_tr["cp3_ti"]) * approx_cp3_rem_hrs
                )
                qtl_ut = (
                    float(s_ut["cp1_ti"]) * float(s_ut["cp1_dur_hrs"])
                    + float(s_ut["cp2_ti"]) * cp2_ut_mid
                    + float(s_ut["cp3_ti"]) * approx_cp3_rem_hrs
                )
            d_chi_pct = 100.0 * max(0.0, qtl_ut - qtl_tr) / total_crew_hours
            side_val = occ * side_prob * (w_evac * d_evac + w_locl * d_locl + w_chi * d_chi_pct)
            if side_val <= 1e-9:
                continue

            cond_meta_summary[cid] = {
                "title": cond["title"],
                "occ": occ,
                "delta_evac_unit": d_evac,
            }
            n_ess = len(ess_lines)
            for ritem in ess_lines:
                rid = ritem["resource_id"]
                req_q = float(ritem[req_key])
                cons = bool(res_cat[rid]["consumable"])
                res_links[rid].append((cid, side_val, req_q, n_ess, cons))

    # Build piecewise coverage curve per resource based on surrogate empirical demand stats
    def _res_coverage(rid: str, qty: float) -> float:
        if qty <= 0.0:
            return 0.0
        rmeta = res_cat[rid]
        if not rmeta["consumable"]:
            # Non-consumables give full utility at qty >= 1 (unless single condition requires >1, rare)
            return 1.0
        rs = ft_res.per_resource_stats.get(rid)
        if not rs or rs["max_qty"] <= 0.0:
            return 1.0
        p50 = float(rs["p50"])
        p90 = float(rs["p90"])
        p95 = float(rs["p95"])
        p99 = float(rs["p99"])
        mx = max(float(rs["max_qty"]), 1.0)
        m_qty = float(rs["mean_qty"])
        # Estimate P(demand == 0) bounds cleanly from quantiles & mean
        anchors = [(0.0, 0.0)]
        if p50 > 0:
            anchors.append((p50, 0.50))
        if p90 > anchors[-1][0]:
            anchors.append((p90, 0.90))
        if p95 > anchors[-1][0]:
            anchors.append((p95, 0.95))
        if p99 > anchors[-1][0]:
            anchors.append((p99, 0.99))
        if mx > anchors[-1][0]:
            anchors.append((mx, 1.0))

        # Probability of zero demand means events requiring 1 unit cover all non-zero mass proportional to min(qty, need)
        # Blend continuous dose satisfaction rate min(qty / max(m_qty, 1), 1) with quantile hit curve
        q_hit = 1.0
        for i in range(1, len(anchors)):
            q_lo, p_lo = anchors[i - 1]
            q_hi, p_hi = anchors[i]
            if qty <= q_hi:
                frac = (qty - q_lo) / max(q_hi - q_lo, 1e-9)
                q_hit = p_lo + frac * (p_hi - p_lo)
                break
        # Also reward partial initial dosing smoothly so small kits pack diverse core regimens first
        dose_floor = min(1.0, qty / max(m_qty, 0.5)) * 0.35
        return min(1.0, max(q_hit, dose_floor))

    def _effective_coverage(rid: str, kit_state: dict[str, float]) -> float:
        q = float(kit_state.get(rid, 0.0))
        alts = res_cat[rid].get("alternative_resource_ids", [])
        alt_q = sum(float(kit_state.get(a, 0.0)) for a in alts)
        # Therapeutic alternatives cover unmet need at slightly discounted credit (0.85x) so primary is preferred if identical cost
        return min(1.0, _res_coverage(rid, q + 0.85 * alt_q))

    def _kit_utility(kit_state: dict[str, float]) -> float:
        total = 0.0
        cov_cache: dict[str, float] = {}
        for rid, links in res_links.items():
            if not links:
                continue
            cov = cov_cache.get(rid)
            if cov is None:
                cov = _effective_coverage(rid, kit_state)
                cov_cache[rid] = cov
            if cov <= 0.0:
                continue
            for _cid, side_val, _req_q, n_ess, _cons in links:
                total += (side_val / n_ess) * cov
        return total

    # Build candidate target levels for each essential resource
    candidate_levels: dict[str, list[float]] = {}
    for rid, links in res_links.items():
        if not links:
            continue
        rmeta = res_cat[rid]
        if not rmeta["consumable"]:
            candidate_levels[rid] = [1.0]
            continue
        rs = ft_res.per_resource_stats.get(rid)
        raw_reqs = sorted({max(1.0, round(req, 2)) for _, _, req, _, _ in links if req > 0})
        first_dose = raw_reqs[0] if raw_reqs else 1.0
        iss_q = float(rmeta["iss_qty_available"])
        lvls = {first_dose}
        if len(raw_reqs) > 1:
            lvls.add(raw_reqs[min(1, len(raw_reqs) - 1)])
        if rs and rs["max_qty"] > 0:
            for k_q in ("p50", "p90", "p95", "p99", "max_qty"):
                val = float(rs[k_q])
                if val > 0:
                    lvls.add(float(math.ceil(val)))
            if rs["mean_qty"] > 0:
                lvls.add(float(math.ceil(rs["mean_qty"])))
        lvls.add(min(iss_q, max(first_dose, 1.0)))
        # Keep reasonable sorted ascending ladder <= iss_qty_available
        clean_lvls = sorted(q for q in lvls if 0 < q <= max(iss_q, float(rs["max_qty"]) if rs else iss_q))
        candidate_levels[rid] = clean_lvls

    # Pre-build resource -> affected resources (self + reverse alternatives) for incremental delta speed
    rev_alts: dict[str, set[str]] = {rid: {rid} for rid in res_cat}
    for rid, rmeta in res_cat.items():
        for a in rmeta.get("alternative_resource_ids", []):
            if a in rev_alts:
                rev_alts[a].add(rid)

    def _partial_utility(target_rids: set[str], kit_state: dict[str, float]) -> float:
        u = 0.0
        for r in target_rids:
            links = res_links.get(r)
            if not links:
                continue
            cov = _effective_coverage(r, kit_state)
            if cov <= 0.0:
                continue
            for _cid, side_val, _req_q, n_ess, _cons in links:
                u += (side_val / n_ess) * cov
        return u

    # Stage 3: Greedy marginal-utility per normalized constraint step
    if progress_callback:
        progress_callback("Stage 2: Running greedy Mass/Volume marginal-utility optimization...")

    selection_trace: list[dict[str, Any]] = []
    cur_util = _kit_utility(cur_kit)

    while True:
        rem_mass = max_mass_g - used_mass
        rem_vol = max_volume_cm3 - used_vol
        if rem_mass <= 0.5 or rem_vol <= 1.0:
            break

        best_score = -1.0
        best_move: tuple[str, float, float, float, float] | None = None

        for rid, lvls in candidate_levels.items():
            cur_q = float(cur_kit.get(rid, 0.0))
            u_m, u_v = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
            if u_m <= 0 or u_v <= 0:
                continue
            # Pick next target strictly above cur_q; also check fine step (+1 or smallest affordable step) near end of budget
            next_targets = [q for q in lvls if q > cur_q + 1e-6]
            if not next_targets:
                continue
            # Check primary next ladder step AND if unaffordable, smallest affordable increment (>=1) for consumables
            cands_q = [next_targets[0]]
            if res_cat[rid]["consumable"] and (next_targets[0] - cur_q) > 1.0:
                dq_next = next_targets[0] - cur_q
                if dq_next * u_m > rem_mass or dq_next * u_v > rem_vol:
                    max_fit = math.floor(min(rem_mass / u_m, rem_vol / u_v))
                    if max_fit >= 1:
                        cands_q.append(cur_q + float(max_fit))

            affected = rev_alts[rid]
            u_before = _partial_utility(affected, cur_kit)

            for tq in cands_q:
                dq = tq - cur_q
                dm = dq * u_m
                dv = dq * u_v
                if dm > rem_mass + 1e-6 or dv > rem_vol + 1e-6:
                    continue
                cur_kit[rid] = tq
                u_after = _partial_utility(affected, cur_kit)
                cur_kit[rid] = cur_q if cur_q > 0 else 0.0
                if cur_q <= 0:
                    cur_kit.pop(rid, None)

                du = u_after - u_before
                if du <= 1e-9:
                    continue
                cost_norm = max(dm / max_mass_g, dv / max_volume_cm3) + 0.15 * (dm / max_mass_g + dv / max_volume_cm3)
                score = du / max(cost_norm, 1e-9)
                if score > best_score:
                    best_score = score
                    best_move = (rid, tq, dm, dv, du)

        if best_move is None:
            break

        rid, tq, dm, dv, du = best_move
        cur_kit[rid] = tq
        used_mass += dm
        used_vol += dv
        cur_util += du
        selection_trace.append({
            "step": len(selection_trace) + 1,
            "resource_id": rid,
            "canonical_name": res_cat[rid]["canonical_name"],
            "new_qty": tq,
            "delta_mass_g": round(dm, 2),
            "cum_mass_g": round(used_mass, 2),
            "cum_volume_cm3": round(used_vol, 1),
            "delta_utility": round(du, 6),
            "cum_utility": round(cur_util, 6),
            "kit_snapshot": dict(cur_kit),
        })

    # Identify top omitted high-value items that either had zero room or only partial room
    omitted_cands: list[dict[str, Any]] = []
    for rid, lvls in candidate_levels.items():
        cur_q = float(cur_kit.get(rid, 0.0))
        top_q = lvls[-1]
        if cur_q >= top_q - 1e-6:
            continue
        next_q = next((q for q in lvls if q > cur_q + 1e-6), top_q)
        dq = next_q - cur_q
        u_m, u_v = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
        dm = dq * u_m
        dv = dq * u_v
        affected = rev_alts[rid]
        u_before = _partial_utility(affected, cur_kit)
        cur_kit[rid] = next_q
        u_after = _partial_utility(affected, cur_kit)
        if cur_q > 0:
            cur_kit[rid] = cur_q
        else:
            cur_kit.pop(rid, None)
        du = u_after - u_before
        if du > 1e-6:
            omitted_cands.append({
                "resource_id": rid,
                "canonical_name": res_cat[rid]["canonical_name"],
                "category": res_cat[rid].get("category", ""),
                "packed_qty": cur_q,
                "desired_qty": next_q,
                "additional_mass_g": round(dm, 1),
                "additional_volume_cm3": round(dv, 1),
                "marginal_utility": round(du, 4),
            })
    omitted_cands.sort(key=lambda x: (-x["marginal_utility"], x["additional_mass_g"]))

    # Stage 4: CRN Monte Carlo Verification & Mass vs Risk Pareto Frontier
    if progress_callback:
        progress_callback("Stage 3: Verifying Pareto frontier checkpoints via Monte Carlo (CRN)...")

    empty_m = replace(mission, name=f"{mission.name} [0% Kit]", treatment_mode="untreated", custom_kit=None)
    empty_res = run_simulation(empty_m, n_trials=n_trials_verify, config=cfg_crn, track_resource_quantiles=False)

    pareto_points: list[dict[str, Any]] = [
        {
            "step": 0,
            "label": "0% (Empty)",
            "mass_g": 0.0,
            "mass_kg": 0.0,
            "mass_lb": 0.0,
            "volume_cm3": 0.0,
            "tme_mean": empty_res.tme_mean,
            "chi_mean": empty_res.chi_mean,
            "pevac": empty_res.pevac,
            "pevac_ci95": list(empty_res.pevac_ci95),
            "plocl": empty_res.plocl,
            "last_added": None,
        }
    ]

    if selection_trace:
        n_steps = len(selection_trace)
        interior_n = max(1, n_pareto_points - 2)
        indices = sorted(
            {
                int(round(i * (n_steps - 1) / (interior_n + 1)))
                for i in range(1, interior_n + 1)
            }
            | {n_steps - 1}
        )
        # Ensure we evaluate evenly spaced checkpoints strictly <= max_mass_g
        for k_idx in indices:
            tr = selection_trace[k_idx]
            is_final = (k_idx == n_steps - 1)
            cp_m = replace(
                mission,
                name=f"{mission.name} [Pareto {tr['cum_mass_g']:.0f}g]",
                treatment_mode="custom_kit",
                custom_kit=tr["kit_snapshot"],
            )
            cp_res = run_simulation(cp_m, n_trials=n_trials_verify, config=cfg_crn, track_resource_quantiles=is_final)
            pareto_points.append({
                "step": tr["step"],
                "label": f"{tr['cum_mass_g']/1000.0:.2f} kg",
                "mass_g": tr["cum_mass_g"],
                "mass_kg": round(tr["cum_mass_g"] / 1000.0, 3),
                "mass_lb": round(tr["cum_mass_g"] / GRAMS_PER_LB, 2),
                "volume_cm3": tr["cum_volume_cm3"],
                "tme_mean": cp_res.tme_mean,
                "chi_mean": cp_res.chi_mean,
                "pevac": cp_res.pevac,
                "pevac_ci95": list(cp_res.pevac_ci95),
                "plocl": cp_res.plocl,
                "last_added": tr["canonical_name"],
            })
            if is_final:
                final_res = cp_res
    else:
        final_res = run_simulation(
            replace(mission, name=f"{mission.name} [Opt Final]", treatment_mode="custom_kit", custom_kit=cur_kit),
            n_trials=n_trials_verify,
            config=cfg_crn,
            track_resource_quantiles=True,
        )

    kit_metrics = evaluate_kit_metrics(
        cur_kit,
        duration_days=mission.duration_days,
        lead_time_months=lead_time_months,
        mass_vol_overrides=mass_vol_overrides,
        resupply_interval_days=mission.resupply_interval_days,
    )

    packed_items = []
    for rid, qty in sorted(cur_kit.items()):
        rmeta = res_cat[rid]
        u_m, u_v = _effective_unit_mass_vol(rid, res_cat, mass_vol_overrides)
        rstats = final_res.per_resource_stats.get(rid, {})
        packed_items.append({
            "resource_id": rid,
            "canonical_name": rmeta["canonical_name"],
            "category": rmeta.get("category", "consumable_supply"),
            "consumable": bool(rmeta["consumable"]),
            "qty": qty,
            "unit_mass_g": u_m,
            "unit_volume_cm3": u_v,
            "total_mass_g": round(u_m * qty, 2),
            "total_volume_cm3": round(u_v * qty, 1),
            "mean_uses": round(float(rstats.get("mean_uses", 0.0)), 4),
            "depletion_prob": round(float(rstats.get("depletion_prob", 0.0)), 4),
            "formulary_2023": rmeta.get("formulary_2023", {}),
        })
    packed_items.sort(key=lambda x: (-x["total_mass_g"], x["canonical_name"]))

    # Remove snapshots before returning JSON payload
    slim_trace = [
        {k: v for k, v in step.items() if k != "kit_snapshot"}
        for step in selection_trace
    ]
    mapping_note = (
        "IMPACT-119 Optimizer uses Open-IMM's 118-condition IMM-100 crosswalk + curated 2023 clinical & Diaz formulary links."
        if mission.dataset_mode == "impact119"
        else ""
    )

    return {
        "mission_name": mission.name,
        "dataset_mode": mission.dataset_mode,
        "resource_mapping_note": mapping_note,
        "objective": objective,
        "budget": {
            "max_mass_g": round(max_mass_g, 1),
            "max_mass_kg": round(max_mass_g / 1000.0, 3),
            "max_mass_lb": round(max_mass_g / GRAMS_PER_LB, 2),
            "max_volume_cm3": round(max_volume_cm3, 1),
            "mass_utilization_pct": round(100.0 * kit_metrics["total_mass_g"] / max_mass_g, 1),
            "volume_utilization_pct": round(100.0 * kit_metrics["total_volume_cm3"] / max_volume_cm3, 1),
        },
        "optimized_kit": cur_kit,
        "kit_metrics": kit_metrics,
        "verified_outcome": _sim_summary_dict(final_res),
        "empty_outcome": _sim_summary_dict(empty_res),
        "fully_treated_outcome": _sim_summary_dict(ft_res),
        "pareto_frontier": pareto_points,
        "packed_items": packed_items,
        "top_omitted_high_value": omitted_cands[:10],
        "selection_trace": slim_trace,
        "runtime_sec": round(time.perf_counter() - t0, 2),
    }


def parse_custom_kit_csv(
    csv_text: str,
    duration_days: float = 14.0,
    lead_time_months: float = 6.0,
    resupply_interval_days: float | None = None,
) -> dict[str, Any]:
    """Parse uploaded CSV kit manifest into canonical resource quantities, optional overrides, and unmatched warnings."""
    cleaned = csv_text.lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("Uploaded CSV text is empty.")

    res_cat = load_dataset("resources")["resources"]
    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise ValueError("CSV must contain a header row with item/resource_id and qty columns.")

    norm_cols = {col.strip().lower(): col for col in reader.fieldnames if col}
    id_col = next((norm_cols[k] for k in ("resource_id", "id", "rid") if k in norm_cols), None)
    name_col = next(
        (
            norm_cols[k]
            for k in (
                "canonical_name",
                "name",
                "item",
                "item_name",
                "resource",
                "resource_name",
                "medication",
                "medication_name",
            )
            if k in norm_cols
        ),
        None,
    )
    qty_col = next((norm_cols[k] for k in ("qty", "quantity", "count", "amount", "units") if k in norm_cols), None)
    mass_col = next((norm_cols[k] for k in ("unit_mass_g", "mass_g_per_unit", "unit_mass") if k in norm_cols), None)
    vol_col = next((norm_cols[k] for k in ("unit_volume_cm3", "unit_vol_cm3", "volume_cm3_per_unit", "unit_volume") if k in norm_cols), None)

    if (id_col is None and name_col is None) or qty_col is None:
        raise ValueError("CSV header must include an item column (resource_id, canonical_name, item, or name) and a qty column (qty, quantity, count).")

    norm_entries = [
        (rid, re.sub(r"[^a-z0-9]+", " ", f"{rid} {meta['canonical_name']}".lower()).strip())
        for rid, meta in res_cat.items()
    ]

    matched_kit: dict[str, float] = {}
    mass_vol_overrides: dict[str, dict[str, float]] = {}
    unmatched_rows: list[dict[str, Any]] = []

    for row_idx, row in enumerate(reader, start=2):
        raw_id = str(row.get(id_col, "") or "").strip() if id_col else ""
        raw_name = str(row.get(name_col, "") or "").strip() if name_col else ""
        raw_qty = str(row.get(qty_col, "") or "").strip()
        if not raw_id and not raw_name:
            continue
        try:
            qty_val = float(raw_qty) if raw_qty else 0.0
        except ValueError:
            unmatched_rows.append({"row": row_idx, "raw_name": raw_name or raw_id, "qty": 0.0, "reason": f"invalid_qty:{raw_qty}"})
            continue
        if qty_val <= 0.0:
            continue

        resolved: dict[str, float] = {}
        if raw_id:
            resolved = normalize_kit_dict({raw_id: qty_val}, res_cat)
        if not resolved and raw_name:
            resolved = normalize_kit_dict({raw_name: qty_val}, res_cat)
        if not resolved:
            cand = raw_name or raw_id
            nk = re.sub(r"[^a-z0-9]+", " ", cand.lower()).strip()
            if len(nk) >= 4:
                hits = [rid for rid, hay in norm_entries if nk in hay]
                if len(hits) == 1:
                    resolved = {hits[0]: qty_val}

        if not resolved:
            unmatched_rows.append({"row": row_idx, "raw_name": raw_name or raw_id, "qty": qty_val})
            continue

        u_m: float | None = None
        u_v: float | None = None
        if mass_col and str(row.get(mass_col, "") or "").strip():
            try:
                val_m = float(str(row[mass_col]).strip())
                if val_m > 0.0:
                    u_m = val_m
            except ValueError:
                pass
        if vol_col and str(row.get(vol_col, "") or "").strip():
            try:
                val_v = float(str(row[vol_col]).strip())
                if val_v > 0.0:
                    u_v = val_v
            except ValueError:
                pass

        for rid, q_mapped in resolved.items():
            matched_kit[rid] = matched_kit.get(rid, 0.0) + q_mapped
            if u_m is not None or u_v is not None:
                ov = mass_vol_overrides.setdefault(rid, {})
                if u_m is not None:
                    ov["unit_mass_g"] = u_m
                if u_v is not None:
                    ov["unit_volume_cm3"] = u_v

    kit_metrics = evaluate_kit_metrics(
        matched_kit,
        duration_days=duration_days,
        lead_time_months=lead_time_months,
        mass_vol_overrides=mass_vol_overrides or None,
        resupply_interval_days=resupply_interval_days,
    )
    return {
        "matched_kit": matched_kit,
        "matched_count": len(matched_kit),
        "mass_vol_overrides": mass_vol_overrides,
        "unmatched_rows": unmatched_rows,
        "kit_metrics": kit_metrics,
    }
