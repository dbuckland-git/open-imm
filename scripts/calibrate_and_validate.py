#!/usr/bin/env python3
"""Stage A, B, and C Calibration and Validation Suite for Open-IMM.

Executes:
  - Stage A: Single-condition P(>0) comparison vs NASA Training IMM S-20180521-403 Tables 7 & 8 (6-mo & 12-mo ISS).
  - Stage B: 20,000-trial convention calibration sweep across prior offsets, CP2 duration mode, RAF mode/aggregation,
             EVAC/LOCL exclusivity/onset timing, duplicate suppression, and alternative resources.
  - Stage C: 50,000-trial (25,000-trial on 365d-1195d multi-year MedRisk) full validation across all 5 NASA
             benchmark suites, dual-mode IMPACT-119 (32-day & 180-day HSTC 18-domain outputs), and 14-day
             4-crew commercial LEO comorbidity marginal-risk checklist.

Saves structured machine-readable results to reports/validation_results.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import math
import re
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from imm_engine import CrewMember, EngineCalibrationConfig, MissionProfile, SimulationResult, load_dataset, run_simulation
from imm_engine.comorbidity import run_comorbidity_marginal_analysis

BENCH_PATH = ROOT / "data/processed/nasa_benchmarks.json"
OUT_PATH = ROOT / "reports/validation_results.json"


def _load_benchmarks() -> dict[str, Any]:
    return json.loads(BENCH_PATH.read_text())


def _norm_cond_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def _orion_overrides(bm_orion: dict[str, Any]) -> dict[str, dict[str, Any]]:
    ov = {k: dict(v) for k, v in bm_orion.get("node3_fire_rates", {}).items()}
    if bm_orion.get("depression_bc_only"):
        ov["depression"] = {"bc_only": True}
    return ov


def audit_orion_kit_mapping(kit_dict: dict[str, float]) -> dict[str, Any]:
    """Audit how many Orion custom_kit items resolve into canonical resources_catalog IDs."""
    res_cat = load_dataset("resources")["resources"]
    alias_to_rid: dict[str, str] = {}
    for rid, rmeta in res_cat.items():
        alias_to_rid[rid] = rid
        alias_to_rid[rmeta["canonical_name"].lower()] = rid
        alias_to_rid[rmeta["norm_key"]] = rid
        for a in rmeta.get("raw_aliases", []):
            alias_to_rid[a.strip().lower()] = rid
            alias_to_rid[a.replace("\n", " ").strip().rstrip(".").lower()] = rid

    extra_aliases = {
        "surgi-lube": "lidocaine_jelly_2_30ml_tube",
        "needle (25g)": "needle_25g",
        "needle [25g]": "needle_25g",
        "needle [23g]": "needle_23g",
        "temporary tooth filling (cavit-g)": "temporary_tooth_filling",
        "foam electrodes": "pack_of_12_ecg_electrodes",
        "afrin (oxymetaxoline) 0.05% 15ml bottle": "afrin_oxymetazoline_0_05_15ml_bottle",
        "ambien 10mg tablet": "zolpidem_ambien_5mg_tablet",
        "tamsulosin 0.4 mg tablet": "tamsulosin_flomax_0_4mg_tablet",
        "vicodin hp (hydrocodone/acetaminophen hp) 10 mg/660 mg": "vicodin_hp_hydrocodone_acetaminophen_hp_10_mg_660_mg",
        "cyclopentolate 2% 15ml bottle": "cyclopentolate_1_15ml_bottle",
        "dental elevator - 301 (1)": "dental_elevator_301_i",
        "dental amalgam file": "dental_carver_file_g",
        "mirror": "dental_mirror_h",
        "disposable otoscope specula": "disposable_otoscope_specula_regular_small",
        "epipens 1:1000": "epipen_1_1000",
        "ethinyl estradiol/norgestrel 0.05 mg/0.5 mg": "norethindrone_and_ethinyl_estradiol_orthonovum",
        "fluorescein 1mg strips": "fluorescein_1mg_strips_2_strips",
        "lidocaine w/ epinephrine (xylocaine) 2%, 2-ml units 1:100,000 epi, 20 ml. multi dose vials": "lidocaine_w_epinephrine_xylocaine_2_2_ml_units_1_100_000_epi_20_ml_multi_dose_vials",
        "lidocaine w/ epinephrine (xylocaine) 2%, 2-ml units 1100,000 :epi, 20 ml. multi dose vials": "lidocaine_w_epinephrine_xylocaine_2_2_ml_units_1_100_000_epi_20_ml_multi_dose_vials",
        "sam splint-leg/arm splint": "sam_splint_leg_arm_splint",
        "blood pressure cuff - large": "blood_pressure_cuff_regular_large",
        "bougie et tube introducer": "endotracheal_stylet",
        "ilma cue card": "sga_cue_card",
        "ilma endotracheal tube 7.0/7.5 & endotracheal tube 7.0/8.0": "endotracheal_tube_7_0_8_0",
        "promethazine injectable (phenergan) 50mg/ml single dose vial": "promethazine_phenergan_25mg_ml_1_ml_injectable",
        "nasal airway 6mm": "nasal_airway_6mm_7mm",
        "nasal airway 7mm": "nasal_airway_6mm_7mm",
    }
    for k, v in extra_aliases.items():
        if v in res_cat:
            alias_to_rid.setdefault(k, v)

    # Check which canonical resources are actually essential to any IMM-100 condition
    imm100 = load_dataset("imm100")["conditions"]
    essential_rids = {r["resource_id"] for c in imm100 for r in c["resources"] if r["essential"]}

    matched = 0
    unmapped_nonzero: list[tuple[str, float]] = []
    unmapped_zero: list[str] = []
    special_pooled = {
        "iv catheter (18g)", "iv catheter (20g)", "iv catheter (22g)",
        "otoscope head", "otoscope handle", "otoscope usb cable",
    }
    for raw_k, qty in kit_dict.items():
        kl = " ".join(raw_k.replace("\n", " ").strip().rstrip(".").lower().split())
        if kl in alias_to_rid or kl in special_pooled or ("ecg" in kl and "blood pressure" in kl):
            matched += 1
        elif float(qty) > 0.0:
            unmapped_nonzero.append((raw_k, float(qty)))
        else:
            unmapped_zero.append(raw_k)

    return {
        "total_kit_entries": len(kit_dict),
        "matched_entries": matched,
        "unmapped_nonzero_count": len(unmapped_nonzero),
        "unmapped_nonzero_items": unmapped_nonzero,
        "unmapped_zero_count": len(unmapped_zero),
        "imm100_essential_resource_total": len(essential_rids),
    }


def _run_sim_task(args: tuple[MissionProfile, int, EngineCalibrationConfig, dict[str, Any] | None, bool]) -> dict[str, Any]:
    mission, n_trials, cfg, ov, track_res = args
    r = run_simulation(mission, n_trials=n_trials, config=cfg, condition_param_overrides=ov, track_resource_quantiles=track_res)
    return {
        "name": r.mission_name,
        "dataset_mode": r.dataset_mode,
        "treatment_mode": r.treatment_mode,
        "n_trials": r.n_trials,
        "runtime_sec": r.runtime_sec,
        "tme_mean": r.tme_mean,
        "tme_sd": r.tme_sd,
        "tme_ci95": list(r.tme_ci95),
        "chi_mean": r.chi_mean,
        "chi_sd": r.chi_sd,
        "chi_ci95": list(r.chi_ci95),
        "pevac": r.pevac,
        "pevac_ci95": list(r.pevac_ci95),
        "plocl": r.plocl,
        "plocl_ci95": list(r.plocl_ci95),
        "prtdc": r.prtdc,
        "prtdc_ci95": list(r.prtdc_ci95) if r.prtdc_ci95 else None,
        "hstc_impairment": r.hstc_impairment,
        "environmental_subtotals": r.environmental_subtotals,
        "non_environmental_subtotals": r.non_environmental_subtotals,
        "per_condition_stats": r.per_condition_stats,
        "per_resource_stats": r.per_resource_stats if track_res else {},
    }


# ---------------------------------------------------------------------------
# Stage A: S-403 Single-Condition Audit
# ---------------------------------------------------------------------------

RWS_POST_2017_NOTES: dict[str, str] = {
    "skin_abrasion": "2017 Lockdown 26 -> 2018-2020 iMED RWS update (+29 inflight events, altered prior)",
    "space_motion_sickness_space_adaptation": "iMED RWS SMS update (~0.730 -> 0.7126 proportion)",
    "visual_impairment_and_or_increased_intracranial_pressure_viipspace_adaptation": "2019-2020 SANS/VIIP clinical timeline & WC EVAC revision (Appendix C 03/2020)",
    "eye_chemical_burn": "02/2020 anti-fog surfactant hazard removed from ISS exposure rate",
    "skin_rash": "In-flight dermatologist/flight surgeon RWS event count update 2017->2020",
    "nose_bleed_space_adaptation": "In-flight epistasis RWS posterior update 2017->2020",
    "paresthesias_secondary_to_extravehicular_activity": "2018-2020 EVA suit paresthesia empirical count update",
    "herpes_zoster_reactivation_shingles": "Updated terrestrial reactivation cohort rate in 2019-2020 iMED",
    "dental_filling_loss": "Omitted from 2020 public Legacy CliFF PDFs; reconstructed from Ranking/S-403 (0.005113/PY)",
}


def run_stage_a(bm: dict[str, Any], n_trials: int = 20000) -> dict[str, Any]:
    print(f"[Stage A] Running S-403 6-mo & 12-mo ISS audits at {n_trials} trials...", flush=True)
    imm100 = load_dataset("imm100")["conditions"]
    by_norm: dict[str, str] = {}
    for c in imm100:
        by_norm[_norm_cond_key(c["title"])] = c["condition_id"]
        by_norm[_norm_cond_key(c["condition_id"])] = c["condition_id"]

    s403 = bm["training_imm_S403"]
    cfg = EngineCalibrationConfig(random_seed=42, bootstrap_resamples=0)
    tasks = []
    for key in ("drm1_iss_6mo", "drm2_iss_12mo"):
        d = s403[key]
        crew = [CrewMember(**c) for c in d["crew"]]
        m = MissionProfile(name=f"S403-{key}", duration_days=d["duration_days"], crew=crew, orbit_regime="leo", treatment_mode="fully_treated")
        tasks.append((m, n_trials, cfg, None, True))

    with cf.ProcessPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(_run_sim_task, tasks))

    out: dict[str, Any] = {}
    for key, sim in zip(("drm1_iss_6mo", "drm2_iss_12mo"), results):
        nasa_p = s403[key]["condition_prob_gt_0"]
        pairs: list[dict[str, Any]] = []
        sim_vals = []
        nasa_vals = []
        within_tol = 0
        for raw_name, nmeta in nasa_p.items():
            cid = by_norm[_norm_cond_key(raw_name)]
            sp = sim["per_condition_stats"][cid]["p_ge_1"]
            np_val = float(nmeta["p_gt_0"])
            diff = sp - np_val
            rel = abs(diff) / max(np_val, 1e-6)
            ok = (abs(diff) <= 0.005) or (rel <= 0.20)
            if ok:
                within_tol += 1
            sim_vals.append(sp)
            nasa_vals.append(np_val)
            pairs.append({
                "condition_id": cid,
                "nasa_name": raw_name,
                "nasa_p_gt_0": np_val,
                "sim_p_gt_0": round(sp, 6),
                "abs_diff": round(diff, 6),
                "rel_diff_pct": round(100.0 * diff / max(np_val, 1e-6), 2),
                "within_20pct_or_005": ok,
                "rws_note": RWS_POST_2017_NOTES.get(cid, ""),
            })

        arr_s = np.array(sim_vals)
        arr_n = np.array(nasa_vals)
        pearson_r = float(stats.pearsonr(arr_n, arr_s).statistic)
        spearman_r = float(stats.spearmanr(arr_n, arr_s).statistic)
        mae = float(np.mean(np.abs(arr_s - arr_n)))
        rmse = float(np.sqrt(np.mean((arr_s - arr_n) ** 2)))
        pairs_sorted_diff = sorted(pairs, key=lambda x: -abs(x["abs_diff"]))

        # Also check resource mean quantities vs Table 9/10
        res_nasa = s403[key]["resource_mean_qty"]
        res_by_norm = {
            _norm_cond_key(v["canonical_name"]): v for v in sim["per_resource_stats"].values()
        }
        res_pairs = []
        for rn, rqty in res_nasa.items():
            rm = res_by_norm.get(_norm_cond_key(rn))
            if rm is not None and float(rqty) > 0:
                res_pairs.append((float(rqty), rm["mean_uses"], rn))
        res_r = float(stats.pearsonr([x[0] for x in res_pairs], [x[1] for x in res_pairs]).statistic) if len(res_pairs) > 5 else None

        out[key] = {
            "n_trials": n_trials,
            "runtime_sec": round(sim["runtime_sec"], 2),
            "conditions_compared": len(pairs),
            "pearson_r": round(pearson_r, 6),
            "spearman_rho": round(spearman_r, 6),
            "mae": round(mae, 6),
            "rmse": round(rmse, 6),
            "within_20pct_or_005_count": within_tol,
            "within_20pct_or_005_pct": round(100.0 * within_tol / len(pairs), 2),
            "resource_mean_qty_matched": len(res_pairs),
            "resource_pearson_r": round(res_r, 6) if res_r is not None else None,
            "top_15_discrepancies": pairs_sorted_diff[:15],
        }
        print(
            f"  {key}: r={pearson_r:.5f}, rho={spearman_r:.5f}, MAE={mae:.5f}, "
            f"within_tol={within_tol}/{len(pairs)}, res_r={res_r:.4f}"
        )
    return out


# ---------------------------------------------------------------------------
# Stage B: Convention Calibration Sweep
# ---------------------------------------------------------------------------

def _score_candidate(res_map: dict[str, dict[str, Any]], bm: dict[str, Any]) -> tuple[float, dict[str, float]]:
    """Compute composite normalized error across core short/medium benchmarks."""
    errs: dict[str, float] = {}
    a4 = bm["artemis_iv_32day"]
    for label, key_bm in (("a4_ft", "Fully Treated"), ("a4_mc", "MedCap")):
        sim = res_map[label]
        t_tme = a4["tme"][key_bm]["mean"]
        t_chi = a4["chi"][key_bm]["mean"]
        t_ev = a4["evac_locl"][key_bm]["pevac"]
        t_lo = a4["evac_locl"][key_bm]["plocl"]
        # Use Health Loss Index (100 - CHI) so CHI differences reflect true time lost sensitivity
        hli_t = 100.0 - t_chi
        hli_s = 100.0 - sim["chi_mean"]
        e_tme = abs(sim["tme_mean"] - t_tme) / t_tme
        e_hli = abs(hli_s - hli_t) / max(hli_t, 0.5)
        e_ev = abs(sim["pevac"] - t_ev) / t_ev
        e_lo = abs(sim["plocl"] - t_lo) / max(t_lo, 0.0005)
        errs[label] = 0.25 * e_tme + 0.25 * e_hli + 0.35 * e_ev + 0.15 * e_lo

    # ISS 2021 S-426 FT (All, Env, Inj, Med EVAC + All LOCL)
    iss_bm = bm["iss_imm_pra_2021"]["S-20200330-426"]["outcomes"]
    s_iss = res_map["iss_ft"]
    e_all_ev = abs(s_iss["pevac"] - iss_bm["All Conditions"]["pevac"]) / iss_bm["All Conditions"]["pevac"]
    e_all_lo = abs(s_iss["plocl"] - iss_bm["All Conditions"]["plocl"]) / iss_bm["All Conditions"]["plocl"]
    e_env_ev = abs(s_iss["environmental_subtotals"]["pevac"] - iss_bm["Environmental"]["pevac"]) / iss_bm["Environmental"]["pevac"]
    e_inj_ev = abs(s_iss["non_environmental_subtotals"]["injury_pevac"] - iss_bm["Injury/Trauma"]["pevac"]) / iss_bm["Injury/Trauma"]["pevac"]
    e_med_ev = abs(s_iss["non_environmental_subtotals"]["medical_pevac"] - iss_bm["Medical"]["pevac"]) / iss_bm["Medical"]["pevac"]
    errs["iss_ft"] = 0.35 * e_all_ev + 0.20 * e_all_lo + 0.15 * e_env_ev + 0.15 * e_inj_ev + 0.15 * e_med_ev

    # Orion S-417 46.63 lb & S-406 inf_vol
    o417_bm = bm["orion_medkit_benchmarks"]["S-20190904-417_orion_kit_validation"]["outcomes"]["46_63lb_29755cc"]
    s_o417 = res_map["orion_417"]
    errs["orion_417"] = (
        0.20 * abs(s_o417["tme_mean"] - o417_bm["tme"]["mean"]) / o417_bm["tme"]["mean"]
        + 0.25 * abs((100.0 - s_o417["chi_mean"]) - (100.0 - o417_bm["chi"]["mean"])) / (100.0 - o417_bm["chi"]["mean"])
        + 0.40 * abs(s_o417["pevac"] - o417_bm["pevac"]) / o417_bm["pevac"]
        + 0.15 * abs(s_o417["plocl"] - o417_bm["plocl"]) / max(o417_bm["plocl"], 0.0005)
    )

    o406_bm = bm["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]["outcomes"]["20lb_inf_vol"]
    s_o406 = res_map["orion_406_inf"]
    errs["orion_406_inf"] = (
        0.20 * abs(s_o406["tme_mean"] - o406_bm["tme"]["mean"]) / o406_bm["tme"]["mean"]
        + 0.25 * abs((100.0 - s_o406["chi_mean"]) - (100.0 - o406_bm["chi"]["mean"])) / (100.0 - o406_bm["chi"]["mean"])
        + 0.40 * abs(s_o406["pevac"] - o406_bm["pevac"]) / o406_bm["pevac"]
        + 0.15 * abs(s_o406["plocl"] - o406_bm["plocl"]) / max(o406_bm["plocl"], 0.0005)
    )

    composite = float(sum(errs.values()) / len(errs))
    return composite, errs


def run_stage_b(
    bm: dict[str, Any],
    n_trials: int = 20000,
    results_store: dict[str, Any] | None = None,
    part: str = "all",
) -> tuple[dict[str, Any], EngineCalibrationConfig]:
    print(f"[Stage B ({part})] Running convention calibration sweep at {n_trials} trials...", flush=True)
    a4 = bm["artemis_iv_32day"]
    crew_a4 = [CrewMember(**c) for c in a4["crew"]]
    iss = bm["iss_imm_pra_2021"]["S-20200330-426"]
    crew_iss = [CrewMember(**c) for c in iss["crew"]]
    o417 = bm["orion_medkit_benchmarks"]["S-20190904-417_orion_kit_validation"]
    o406 = bm["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]
    crew_or = [CrewMember(**c) for c in o417["crew"]]
    ov_or = _orion_overrides(o417)
    excl_or = set(o417["excluded_conditions"])

    base_missions = {
        "a4_ft": (MissionProfile("A4-FT", 32, crew_a4, "cislunar", "fully_treated"), None),
        "a4_mc": (MissionProfile("A4-MC", 32, crew_a4, "cislunar", "medcap"), None),
        "iss_ft": (MissionProfile("ISS-FT", 180, crew_iss, "leo", "fully_treated"), None),
        "orion_417": (MissionProfile("O417", 21, crew_or, "cislunar", "custom_kit", o417["kit_46_63lb_29755cc"], excl_or), ov_or),
        "orion_406_inf": (MissionProfile("O406i", 21, crew_or, "cislunar", "custom_kit", o406["kit_20lb_inf_vol"], excl_or), ov_or),
    }

    base_cfg = EngineCalibrationConfig(bootstrap_resamples=0, random_seed=42)
    # (label, patch_dict, ft_independent_only_changes_kit_behavior)
    candidates: list[tuple[str, dict[str, Any], bool]] = [
        ("baseline_jeffreys_mid_mix", {}, False),
        ("prior_mle_0_0", {"gamma_prior_alpha_offset": 0.0, "beta_prior_offset": 0.0}, False),
        ("prior_uniform_1_0", {"gamma_prior_alpha_offset": 1.0, "beta_prior_offset": 1.0}, False),
        ("cp2_dur_ml", {"cp2_duration_mode": "ml"}, False),
        ("raf_all_or_nothing", {"raf_mode": "all_or_nothing"}, True),
        ("raf_linear_bounds", {"raf_mode": "linear_bounds"}, True),
        ("raf_agg_min_ratio", {"raf_essential_aggregation": "min_ratio"}, True),
        ("raf_agg_mean_ratio", {"raf_essential_aggregation": "mean_ratio"}, True),
        ("evac_locl_subsets", {"evac_locl_exclusivity": "locl_subsets_evac"}, False),
        ("evac_locl_mutex", {"evac_locl_exclusivity": "mutually_exclusive"}, False),
        ("onset_end_cp1", {"evac_onset_timing": "end_cp1"}, False),
        ("onset_start", {"evac_onset_timing": "onset"}, False),
        ("no_dup_suppression", {"enable_duplicate_suppression": False}, False),
        ("no_alt_resources", {"enable_alternative_resources": False}, True),
    ]

    store = results_store if results_store is not None else {}
    sb_dict = store.setdefault("stage_b_calibration_sweep", {"n_trials_per_benchmark": n_trials, "sweep_results": []})
    existing_by_name = {r["candidate"]: r for r in sb_dict.get("sweep_results", []) if r.get("candidate") != "combined_axis_winner"}
    sweep_rows: list[dict[str, Any]] = list(existing_by_name.values())

    # Cache FT/ISS baseline outputs cleanly when baseline has run or re-compute once per invocation
    cached_ft_base: dict[str, dict[str, Any]] = {}
    if any(k[2] for k in candidates) and "baseline_jeffreys_mid_mix" in existing_by_name and part == "B2":
        # Re-run only the 2 fast FT baseline benchmarks (~25s) so kit-only candidates have exact FT metrics
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            outs_ft = list(ex.map(_run_sim_task, [
                (base_missions["a4_ft"][0], n_trials, base_cfg, None, False),
                (base_missions["iss_ft"][0], n_trials, base_cfg, None, False),
            ]))
        cached_ft_base = {"a4_ft": outs_ft[0], "iss_ft": outs_ft[1]}

    target_candidates = candidates[:9] if part == "B1" else (candidates[9:] if part == "B2" else candidates)
    for label, patch, kit_only in target_candidates:
        if label in existing_by_name:
            print(f"  {label:26s} | cached score={existing_by_name[label]['composite_score']:.4f}", flush=True)
            continue
        t0 = time.perf_counter()
        cfg = replace(base_cfg, **patch)
        needed_keys = ("a4_mc", "orion_417", "orion_406_inf") if (kit_only and cached_ft_base) else tuple(base_missions.keys())
        task_list = [
            (base_missions[k][0], n_trials, cfg, base_missions[k][1], False)
            for k in needed_keys
        ]
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            outs = list(ex.map(_run_sim_task, task_list))
        res_map = dict(zip(needed_keys, outs))
        if kit_only and cached_ft_base:
            res_map["a4_ft"] = cached_ft_base["a4_ft"]
            res_map["iss_ft"] = cached_ft_base["iss_ft"]
        if label == "baseline_jeffreys_mid_mix":
            cached_ft_base = {"a4_ft": res_map["a4_ft"], "iss_ft": res_map["iss_ft"]}

        comp_score, sub_errs = _score_candidate(res_map, bm)
        row = {
            "candidate": label,
            "patch": patch,
            "composite_score": round(comp_score, 5),
            "sub_scores": {k: round(v, 5) for k, v in sub_errs.items()},
            "metrics": {
                k: {
                    "tme": round(v["tme_mean"], 2),
                    "chi": round(v["chi_mean"], 2),
                    "pevac": round(v["pevac"], 5),
                    "plocl": round(v["plocl"], 5),
                }
                for k, v in res_map.items()
            },
            "wall_sec": round(time.perf_counter() - t0, 2),
        }
        sweep_rows.append(row)
        sb_dict["sweep_results"] = sweep_rows
        OUT_PATH.write_text(json.dumps(store, indent=2))
        print(
            f"  {label:26s} | score={comp_score:.4f} | A4_FT={res_map['a4_ft']['pevac']:.5f} "
            f"A4_MC={res_map['a4_mc']['pevac']:.5f} ISS={res_map['iss_ft']['pevac']:.5f} "
            f"O417={res_map['orion_417']['pevac']:.4f} O406={res_map['orion_406_inf']['pevac']:.4f} ({row['wall_sec']}s)",
            flush=True,
        )

    if part == "B1":
        sb_dict["sweep_results"] = sweep_rows
        OUT_PATH.write_text(json.dumps(store, indent=2))
        return sb_dict, EngineCalibrationConfig()

    # Combine best setting from each independent axis into a refined finalist & verify alongside MedRisk 180d + 730d
    row_by_name = {r["candidate"]: r for r in sweep_rows}
    base_score = row_by_name["baseline_jeffreys_mid_mix"]["composite_score"]
    best_patch: dict[str, Any] = {}

    axes = [
        ("prior", ("prior_mle_0_0", "prior_uniform_1_0")),
        ("cp2", ("cp2_dur_ml",)),
        ("raf_mode", ("raf_all_or_nothing", "raf_linear_bounds")),
        ("raf_agg", ("raf_agg_min_ratio", "raf_agg_mean_ratio")),
        ("evac_excl", ("evac_locl_subsets", "evac_locl_mutex")),
        ("onset", ("onset_end_cp1", "onset_start")),
        ("dup", ("no_dup_suppression",)),
        ("alt", ("no_alt_resources",)),
    ]
    for _ax, group in axes:
        avail = [row_by_name[g] for g in group if g in row_by_name]
        if not avail:
            continue
        winner = min(avail, key=lambda x: x["composite_score"])
        if winner["composite_score"] < base_score - 1e-4:
            best_patch.update(winner["patch"])

    if best_patch:
        t0 = time.perf_counter()
        cfg_comb = replace(base_cfg, **best_patch)
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            outs = list(ex.map(_run_sim_task, [
                (base_missions[k][0], n_trials, cfg_comb, base_missions[k][1], False)
                for k in base_missions
            ]))
        res_map = dict(zip(base_missions.keys(), outs))
        comp_score, sub_errs = _score_candidate(res_map, bm)
        comb_row = {
            "candidate": "combined_axis_winner",
            "patch": best_patch,
            "composite_score": round(comp_score, 5),
            "sub_scores": {k: round(v, 5) for k, v in sub_errs.items()},
            "metrics": {
                k: {
                    "tme": round(v["tme_mean"], 2),
                    "chi": round(v["chi_mean"], 2),
                    "pevac": round(v["pevac"], 5),
                    "plocl": round(v["plocl"], 5),
                }
                for k, v in res_map.items()
            },
            "wall_sec": round(time.perf_counter() - t0, 2),
        }
        sweep_rows.append(comb_row)
        print(
            f"  combined_axis_winner       | score={comp_score:.4f} | patch={best_patch} ({comb_row['wall_sec']}s)",
            flush=True,
        )

    best_row = min(sweep_rows, key=lambda x: x["composite_score"])
    winning_cfg = EngineCalibrationConfig(**best_row["patch"])

    # Verify winner vs baseline on MedRisk 180d (20k) and MedRisk 730d (10k) across Treated/MedCap/Untreated
    mr_checks = {}
    d180 = bm["medical_risk_mission_duration"]["drms"]["180 day 6 crew DRM"]
    d730 = bm["medical_risk_mission_duration"]["drms"]["730 day 4 crew DRM"]
    crew180 = [CrewMember(**c) for c in d180["crew"]]
    crew730 = [CrewMember(**c) for c in d730["crew"]]
    cfg_sets = [("baseline", base_cfg)]
    if best_row["patch"]:
        cfg_sets.append(("calibrated_winner", replace(winning_cfg, bootstrap_resamples=0, random_seed=42)))
    for cname, cfg_test in cfg_sets:
        mr_tasks = []
        labels = []
        for dname, drm, cw, nt in (("180d", d180, crew180, n_trials), ("730d", d730, crew730, min(10000, n_trials))):
            for tmode in ("fully_treated", "medcap", "untreated"):
                mr_tasks.append((MissionProfile(f"{dname}-{tmode}", drm["duration_days"], cw, drm["orbit_regime"], tmode), nt, cfg_test, None, False))
                labels.append(f"{dname}_{tmode}")
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            outs = list(ex.map(_run_sim_task, mr_tasks))
        mr_checks[cname] = {
            lb: {"tme": round(o["tme_mean"], 2), "chi": round(o["chi_mean"], 2), "pevac": round(o["pevac"], 4), "plocl": round(o["plocl"], 4)}
            for lb, o in zip(labels, outs)
        }
    if "calibrated_winner" not in mr_checks:
        mr_checks["calibrated_winner"] = mr_checks["baseline"]

    sb_out = {
        "n_trials_per_benchmark": n_trials,
        "sweep_results": sweep_rows,
        "best_candidate": best_row["candidate"],
        "best_patch": best_row["patch"],
        "winning_config": winning_cfg.to_dict(),
        "medrisk_180d_730d_check": mr_checks,
    }
    store["stage_b_calibration_sweep"] = sb_out
    OUT_PATH.write_text(json.dumps(store, indent=2))
    return sb_out, winning_cfg


# ---------------------------------------------------------------------------
# Stage C: 50,000-Trial Full Benchmark + Dual-Mode IMPACT-119 + Comorbidities
# ---------------------------------------------------------------------------

def _pct_diff(sim: float, ref: float) -> float:
    return round(100.0 * (sim - ref) / ref, 2) if ref != 0 else 0.0


def run_stage_c(
    bm: dict[str, Any],
    cfg: EngineCalibrationConfig,
    n_short: int = 50000,
    n_long: int = 15000,
    results_store: dict[str, Any] | None = None,
    sections: set[str] | None = None,
) -> dict[str, Any]:
    all_secs = {"artemis", "iss", "orion", "medrisk_short", "medrisk_long", "impact119", "comorbidities"}
    active_secs = all_secs if not sections else (sections & all_secs)
    print(f"[Stage C] Running validation sections={sorted(active_secs)} (n_short={n_short}, n_long={n_long})...", flush=True)
    cfg = replace(cfg, random_seed=42, bootstrap_resamples=1000)

    store = results_store if results_store is not None else {}
    out: dict[str, Any] = store.setdefault("stage_c_validation", {})
    out["config_used"] = cfg.to_dict()

    def _save() -> None:
        store["stage_c_validation"] = out
        OUT_PATH.write_text(json.dumps(store, indent=2))

    a4 = bm["artemis_iv_32day"]
    crew_a4 = [CrewMember(**c) for c in a4["crew"]]
    iss = bm["iss_imm_pra_2021"]["S-20200330-426"]
    crew_iss = [CrewMember(**c) for c in iss["crew"]]

    # 1. Artemis IV 32-day (FT, MedCap w/ quantiles, Untreated)
    if "artemis" in active_secs:
        a4_tasks = [
            (MissionProfile("ArtemisIV-FT", 32, crew_a4, "cislunar", "fully_treated"), n_short, cfg, None, False),
            (MissionProfile("ArtemisIV-MC", 32, crew_a4, "cislunar", "medcap"), n_short, cfg, None, True),
            (MissionProfile("ArtemisIV-UT", 32, crew_a4, "cislunar", "untreated"), n_short, cfg, None, False),
        ]
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            a4_res = list(ex.map(_run_sim_task, a4_tasks))
        a4_out = {}
        for lb, bm_key, r in zip(("fully_treated", "medcap", "untreated"), ("Fully Treated", "MedCap", None), a4_res):
            rec = {
                "n_trials": r["n_trials"],
                "runtime_sec": round(r["runtime_sec"], 2),
                "sim": {
                    "tme": {"mean": round(r["tme_mean"], 2), "ci95": [round(x, 2) for x in r["tme_ci95"]]},
                    "chi": {"mean": round(r["chi_mean"], 2), "ci95": [round(x, 2) for x in r["chi_ci95"]]},
                    "pevac": round(r["pevac"], 5),
                    "evac_ci95": [round(x, 5) for x in r["pevac_ci95"]],
                    "plocl": round(r["plocl"], 5),
                    "locl_ci95": [round(x, 5) for x in r["plocl_ci95"]],
                    "environmental_subtotals": {k: round(v, 5) for k, v in r["environmental_subtotals"].items()},
                    "non_environmental_subtotals": {k: round(v, 5) for k, v in r["non_environmental_subtotals"].items()},
                },
            }
            if bm_key:
                rec["nasa"] = {
                    "tme": a4["tme"][bm_key],
                    "chi": a4["chi"][bm_key],
                    "evac_locl": a4["evac_locl"][bm_key],
                }
            if lb == "medcap" and r["per_resource_stats"]:
                depl = sorted(
                    [(v["depletion_prob"], k, v["canonical_name"], v["kit_start_qty"], round(v["mean_qty"], 3), v["p95"], v["p99"])
                     for k, v in r["per_resource_stats"].items() if v["depletion_prob"] > 0],
                    reverse=True,
                )[:12]
                rec["top_depleting_resources"] = depl
            a4_out[lb] = rec
            print(f"  Artemis IV {lb:13s}: TME={r['tme_mean']:.2f} CHI={r['chi_mean']:.2f}% EVAC={r['pevac']:.5f} LOCL={r['plocl']:.5f} ({r['runtime_sec']:.1f}s)", flush=True)
        out["artemis_iv_32day"] = a4_out
        _save()

    # 2. ISS IMM PRA 2021 (S-20200330-426 FT + MedCap)
    if "iss" in active_secs:
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            iss_res = list(ex.map(_run_sim_task, [
                (MissionProfile("ISS-426-FT", 180, crew_iss, "leo", "fully_treated"), n_short, cfg, None, True),
                (MissionProfile("ISS-426-MC", 180, crew_iss, "leo", "medcap"), n_short, cfg, None, False),
            ]))
        r_ft, r_mc = iss_res
        top_evac_ft = sorted(
            [(round(v["evac_prob_contribution"], 5), k, v["title"], round(v["evac_prob_contribution"] / max(r_ft["pevac"], 1e-9), 4))
             for k, v in r_ft["per_condition_stats"].items() if v["evac_prob_contribution"] > 0],
            reverse=True,
        )[:12]
        top_locl_ft = sorted(
            [(round(v["locl_prob_contribution"], 5), k, v["title"])
             for k, v in r_ft["per_condition_stats"].items() if v["locl_prob_contribution"] > 0],
            reverse=True,
        )[:10]
        out["iss_imm_pra_2021"] = {
            "n_trials": n_short,
            "nasa_S426_outcomes": iss["outcomes"],
            "nasa_emergent_drivers_75pct": iss.get("emergent_drivers_75pct", []),
            "fully_treated": {
                "runtime_sec": round(r_ft["runtime_sec"], 2),
                "tme_mean": round(r_ft["tme_mean"], 2),
                "chi_mean": round(r_ft["chi_mean"], 2),
                "pevac": round(r_ft["pevac"], 5),
                "evac_ci95": [round(x, 5) for x in r_ft["pevac_ci95"]],
                "plocl": round(r_ft["plocl"], 5),
                "locl_ci95": [round(x, 5) for x in r_ft["plocl_ci95"]],
                "environmental_subtotals": {k: round(v, 5) for k, v in r_ft["environmental_subtotals"].items()},
                "non_environmental_subtotals": {k: round(v, 5) for k, v in r_ft["non_environmental_subtotals"].items()},
                "top_evac_drivers": top_evac_ft,
                "top_locl_drivers": top_locl_ft,
            },
            "medcap": {
                "runtime_sec": round(r_mc["runtime_sec"], 2),
                "tme_mean": round(r_mc["tme_mean"], 2),
                "chi_mean": round(r_mc["chi_mean"], 2),
                "pevac": round(r_mc["pevac"], 5),
                "plocl": round(r_mc["plocl"], 5),
            },
        }
        print(f"  ISS 2021 FT: EVAC={r_ft['pevac']:.5f} (NASA {iss['outcomes']['All Conditions']['pevac']}) LOCL={r_ft['plocl']:.5f} (NASA {iss['outcomes']['All Conditions']['plocl']})", flush=True)
        _save()

    # 3. Orion Medical Kit Benchmarks (S-20180815-406, S-20190904-417, S-20190515-411)
    if "orion" in active_secs:
        o406 = bm["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]
        o417 = bm["orion_medkit_benchmarks"]["S-20190904-417_orion_kit_validation"]
        o411 = bm["orion_medkit_benchmarks"]["S-20190515-411_orion_10_5day"]
        crew21 = [CrewMember(**c) for c in o417["crew"]]
        crew105 = [CrewMember(**c) for c in o411["crew"]]
        ov21 = _orion_overrides(o417)
        excl21 = set(o417["excluded_conditions"])

        kit_audits = {
            "S406_20lb_inf_vol": audit_orion_kit_mapping(o406["kit_20lb_inf_vol"]),
            "S406_20lb_13721cc": audit_orion_kit_mapping(o406["kit_20lb_13721cc"]),
            "S417_46_63lb_29755cc": audit_orion_kit_mapping(o417["kit_46_63lb_29755cc"]),
            "S411_10_5d_20lb": audit_orion_kit_mapping(o411["kit_20lb_13721cc"]),
        }

        orion_specs = [
            ("S406_20lb_inf_vol", MissionProfile("O406-inf", 21, crew21, "cislunar", "custom_kit", o406["kit_20lb_inf_vol"], excl21), ov21, o406["outcomes"]["20lb_inf_vol"]),
            ("S406_20lb_13721cc", MissionProfile("O406-vol", 21, crew21, "cislunar", "custom_kit", o406["kit_20lb_13721cc"], excl21), ov21, o406["outcomes"]["20lb_13721cc"]),
            ("S417_46_63lb_29755cc", MissionProfile("O417-46lb", 21, crew21, "cislunar", "custom_kit", o417["kit_46_63lb_29755cc"], excl21), ov21, o417["outcomes"]["46_63lb_29755cc"]),
            ("S411_10_5d_20lb", MissionProfile("O411-10.5d", 10.5, crew105, "cislunar", "custom_kit", o411["kit_20lb_13721cc"], set()), None, o411["outcomes"]),
        ]
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            orion_res = list(ex.map(_run_sim_task, [(m, n_short, cfg, ov, True) for _, m, ov, _ in orion_specs]))

        orion_out = {"kit_mapping_audits": kit_audits, "runs": {}}
        for (lb, _, _, nasa_o), r in zip(orion_specs, orion_res):
            top_ev = sorted([(round(v["evac_prob_contribution"], 5), k, v["title"]) for k, v in r["per_condition_stats"].items() if v["evac_prob_contribution"] > 0], reverse=True)[:10]
            orion_out["runs"][lb] = {
                "n_trials": n_short,
                "runtime_sec": round(r["runtime_sec"], 2),
                "sim": {
                    "tme": round(r["tme_mean"], 2),
                    "chi": round(r["chi_mean"], 2),
                    "pevac": round(r["pevac"], 5),
                    "evac_ci95": [round(x, 5) for x in r["pevac_ci95"]],
                    "plocl": round(r["plocl"], 5),
                    "locl_ci95": [round(x, 5) for x in r["plocl_ci95"]],
                    "top_evac_drivers": top_ev,
                },
                "nasa": nasa_o,
            }
            print(f"  Orion {lb:20s}: EVAC={r['pevac']:.4f} (NASA {nasa_o['pevac']}) CHI={r['chi_mean']:.2f}% (NASA {nasa_o['chi']['mean']}) TME={r['tme_mean']:.2f} (NASA {nasa_o['tme']['mean']})", flush=True)
        out["orion_medkit_benchmarks"] = orion_out
        _save()

    # 4. Medical Risk Based on Mission Duration (all 7 DRMs x Treated, MedCap, Untreated)
    if "medrisk_short" in active_secs or "medrisk_long" in active_secs:
        drms = bm["medical_risk_mission_duration"]["drms"]
        mr_order: list[tuple[str, int]] = []
        if "medrisk_short" in active_secs:
            mr_order.extend([
                ("14 day 7 crew DRM", n_short),
                ("21 day 4 crew DRM", n_short),
                ("42 day 4 crew DRM", n_short),
                ("180 day 6 crew DRM", n_short),
            ])
        if "medrisk_long" in active_secs:
            mr_order.extend([
                ("365 day 4 crew DRM", n_long),
                ("730 day 4 crew DRM", n_long),
                ("1195 day 4 crew DRM", n_long),
            ])
        mr_tasks = []
        mr_meta = []
        for dname, nt in mr_order:
            d = drms[dname]
            cw = [CrewMember(**c) for c in d["crew"]]
            for tmode, bm_key in (("fully_treated", "Treated"), ("medcap", "MedCap"), ("untreated", "Untreated")):
                mr_tasks.append((MissionProfile(f"MR-{dname}-{tmode}", d["duration_days"], cw, d["orbit_regime"], tmode), nt, cfg, None, False))
                mr_meta.append((dname, tmode, bm_key, nt))

        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            mr_res = list(ex.map(_run_sim_task, mr_tasks))

        mr_out: dict[str, Any] = dict(out.get("medical_risk_mission_duration", {}))
        for (dname, tmode, bm_key, nt), r in zip(mr_meta, mr_res):
            drm_rec = mr_out.setdefault(dname, {"duration_days": drms[dname]["duration_days"], "orbit_regime": drms[dname]["orbit_regime"], "n_trials": nt, "scenarios": {}})
            drm_rec["n_trials"] = nt
            drm_rec["scenarios"][bm_key] = {
                "sim": {
                    "tme": round(r["tme_mean"], 2),
                    "chi": round(r["chi_mean"], 2),
                    "pevac": round(r["pevac"], 5),
                    "plocl": round(r["plocl"], 5),
                },
                "nasa": {
                    "tme": drms[dname]["tme"][bm_key]["mean"],
                    "chi": drms[dname]["chi"][bm_key]["mean"],
                    "pevac": drms[dname]["evac_locl"][bm_key]["pevac"],
                    "plocl": drms[dname]["evac_locl"][bm_key]["plocl"],
                },
                "runtime_sec": round(r["runtime_sec"], 2),
            }
            print(
                f"  MedRisk {dname:20s} [{bm_key:9s}]: TME={r['tme_mean']:.2f}({drms[dname]['tme'][bm_key]['mean']}) "
                f"CHI={r['chi_mean']:.2f}({drms[dname]['chi'][bm_key]['mean']}) "
                f"EVAC={r['pevac']:.4f}({drms[dname]['evac_locl'][bm_key]['pevac']}) ({r['runtime_sec']:.1f}s)",
                flush=True,
            )
        out["medical_risk_mission_duration"] = mr_out
        _save()

    # 5. Dual-Mode IMPACT-119 Validation (Artemis IV 32-day cislunar & ISS 180-day LEO)
    if "impact119" in active_secs:
        i119_tasks = [
            (MissionProfile("IMPACT119-ArtemisIV-FT", 32, crew_a4, "cislunar", "fully_treated", dataset_mode="impact119"), n_short, cfg, None, False),
            (MissionProfile("IMPACT119-ArtemisIV-UT", 32, crew_a4, "cislunar", "untreated", dataset_mode="impact119"), n_short, cfg, None, False),
            (MissionProfile("IMPACT119-ISS-FT", 180, crew_iss, "leo", "fully_treated", dataset_mode="impact119"), n_short, cfg, None, False),
            (MissionProfile("IMPACT119-ISS-UT", 180, crew_iss, "leo", "untreated", dataset_mode="impact119"), n_short, cfg, None, False),
        ]
        with cf.ProcessPoolExecutor(max_workers=2) as ex:
            i119_res = list(ex.map(_run_sim_task, i119_tasks))

        i119_out = {}
        for lb, r in zip(("artemis_iv_32d_ft", "artemis_iv_32d_ut", "iss_180d_ft", "iss_180d_ut"), i119_res):
            top_rtdc = sorted([(round(v["evac_prob_contribution"], 5), k, v["title"]) for k, v in r["per_condition_stats"].items() if v["evac_prob_contribution"] > 0], reverse=True)[:10]
            i119_out[lb] = {
                "n_trials": n_short,
                "runtime_sec": round(r["runtime_sec"], 2),
                "tme_mean": round(r["tme_mean"], 2),
                "tme_ci95": [round(x, 2) for x in r["tme_ci95"]],
                "chi_mean": round(r["chi_mean"], 2),
                "chi_ci95": [round(x, 2) for x in r["chi_ci95"]],
                "prtdc": round(r["prtdc"] or 0.0, 5),
                "prtdc_ci95": [round(x, 5) for x in (r["prtdc_ci95"] or [0.0, 0.0])],
                "plocl": round(r["plocl"], 5),
                "locl_ci95": [round(x, 5) for x in r["plocl_ci95"]],
                "hstc_domain_impairment_pct": {k: round(v, 5) for k, v in r["hstc_impairment"].items()},
                "top_rtdc_drivers": top_rtdc,
            }
            print(f"  IMPACT-119 {lb:18s}: TME={r['tme_mean']:.2f} CHI={r['chi_mean']:.2f}% RTDC={r['prtdc']:.5f} LOCL={r['plocl']:.5f}", flush=True)
        out["impact119_dual_mode"] = i119_out
        _save()

    # 6. Commercial Spaceflight Comorbidity Marginal Analysis (14-day 4-crew commercial LEO MedCap)
    if "comorbidities" in active_secs:
        comm_crew = [
            CrewMember(id="Comm-1", sex="male"),
            CrewMember(id="Comm-2", sex="male"),
            CrewMember(id="Comm-3", sex="female"),
            CrewMember(id="Comm-4", sex="female"),
        ]
        m_comm_100 = MissionProfile("Commercial-LEO-14d", 14.0, comm_crew, "leo", "medcap", dataset_mode="imm100")
        comm_100 = run_comorbidity_marginal_analysis(m_comm_100, n_trials=20000, config=replace(cfg, bootstrap_resamples=200))

        m_comm_119 = MissionProfile("Commercial-LEO-14d-IMPACT119", 14.0, comm_crew, "leo", "fully_treated", dataset_mode="impact119")
        comm_119 = run_comorbidity_marginal_analysis(
            m_comm_119,
            comorbidity_ids=["elevated_cac_100_plus", "afib_history", "history_nephrolithiasis", "age_60_69", "obesity_vte_risk"],
            n_trials=20000,
            config=replace(cfg, bootstrap_resamples=200),
        )
        # Realistic mixed 4-crew commercial spaceflight mission (Commander baseline + 3 diverse paying passengers)
        from imm_engine.comorbidity import _delta_summary
        mix_crew = [
            CrewMember(id="Comm-1", sex="male", comorbidities=[]),
            CrewMember(id="Comm-2", sex="male", comorbidities=["age_60_69", "hypertension_controlled", "dental_crowns_restorations"]),
            CrewMember(id="Comm-3", sex="female", comorbidities=["age_50_59", "history_nephrolithiasis", "gerd_pud_history"]),
            CrewMember(id="Comm-4", sex="female", comorbidities=["age_50_59", "migraine_history", "prior_abdominal_surgery", "contact_lens_wearer"]),
        ]
        cfg_comm = replace(cfg, bootstrap_resamples=200)
        base_r100 = run_simulation(m_comm_100, n_trials=20000, config=cfg_comm)
        mix_r100 = run_simulation(MissionProfile("Commercial-LEO-14d-Mixed", 14.0, mix_crew, "leo", "medcap", dataset_mode="imm100"), n_trials=20000, config=cfg_comm)
        mix_summary_100 = _delta_summary("realistic_mixed", "Realistic Mixed 4-Crew Commercial LEO", "Mixed", base_r100, mix_r100)
        mix_summary_100["pevac_ci95"] = list(mix_r100.pevac_ci95)
        mix_summary_100["plocl_ci95"] = list(mix_r100.plocl_ci95)

        base_r119 = run_simulation(m_comm_119, n_trials=20000, config=cfg_comm)
        mix_r119 = run_simulation(MissionProfile("Commercial-LEO-14d-Mixed-119", 14.0, mix_crew, "leo", "fully_treated", dataset_mode="impact119"), n_trials=20000, config=cfg_comm)
        mix_summary_119 = _delta_summary("realistic_mixed_119", "Realistic Mixed 4-Crew Commercial LEO (IMPACT-119)", "Mixed", base_r119, mix_r119)
        mix_summary_119["pevac_ci95"] = list(mix_r119.pevac_ci95)
        mix_summary_119["plocl_ci95"] = list(mix_r119.plocl_ci95)

        out["commercial_comorbidity_analysis"] = {
            "mission_spec": {"duration_days": 14, "crew_size": 4, "sex_mix": "2M/2F", "num_evas": 0, "orbit_regime": "leo", "treatment_mode": "medcap"},
            "imm100_full_18": comm_100,
            "impact119_selected_5_and_combined": comm_119,
            "realistic_mixed_commercial_crew": {
                "crew_assignments": [
                    {"id": m.id, "sex": m.sex, "comorbidities": m.comorbidities} for m in mix_crew
                ],
                "imm100": mix_summary_100,
                "impact119": mix_summary_119,
            },
        }
        print(
            f"  Commercial 14d LEO: NASA Base EVAC={comm_100['baseline']['pevac']:.5f}, "
            f"Mixed EVAC={mix_summary_100['pevac']:.5f} (x{mix_summary_100['evac_multiplier']:.2f}), "
            f"Combined EVAC={comm_100['combined_commercial_profile']['pevac']:.5f} "
            f"(x{comm_100['combined_commercial_profile']['evac_multiplier']:.2f})",
            flush=True,
        )
        _save()
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Open-IMM Phase 2 Calibration & Validation")
    parser.add_argument("--stage", choices=["A", "B", "B1", "B2", "AB", "C", "all"], default="all")
    parser.add_argument("--trials-a", type=int, default=20000)
    parser.add_argument("--trials-b", type=int, default=20000)
    parser.add_argument("--trials-c-short", type=int, default=50000)
    parser.add_argument("--trials-c-long", type=int, default=15000)
    parser.add_argument("--sections", type=str, default="", help="Comma-separated Stage C sections")
    args = parser.parse_args()

    t_all = time.perf_counter()
    bm = _load_benchmarks()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    results = json.loads(OUT_PATH.read_text()) if OUT_PATH.exists() else {}

    cfg_for_c = EngineCalibrationConfig()
    if args.stage in {"A", "AB", "all"}:
        results["stage_a_s403_single_condition"] = run_stage_a(bm, n_trials=args.trials_a)
        OUT_PATH.write_text(json.dumps(results, indent=2))
    if args.stage in {"B", "B1", "B2", "AB", "all"}:
        part = "B1" if args.stage == "B1" else ("B2" if args.stage == "B2" else "all")
        stage_b_out, cfg_for_c = run_stage_b(bm, n_trials=args.trials_b, results_store=results, part=part)
        results["stage_b_calibration_sweep"] = stage_b_out
        OUT_PATH.write_text(json.dumps(results, indent=2))
    if args.stage in {"C", "all"}:
        if args.stage == "C":
            cfg_for_c = EngineCalibrationConfig()
        secs = {s.strip() for s in args.sections.split(",") if s.strip()} if args.sections else None
        results["stage_c_validation"] = run_stage_c(
            bm,
            cfg_for_c,
            n_short=args.trials_c_short,
            n_long=args.trials_c_long,
            results_store=results,
            sections=secs,
        )
        OUT_PATH.write_text(json.dumps(results, indent=2))

    print(f"Completed stage={args.stage} in {time.perf_counter() - t_all:.1f}s -> {OUT_PATH}", flush=True)


if __name__ == "__main__":
    main()
