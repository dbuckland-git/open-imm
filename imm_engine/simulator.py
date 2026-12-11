"""Reverse-engineered NASA IMM v4.1 & IMPACT-119 Monte Carlo Simulator."""

from __future__ import annotations

import json
import math
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from imm_engine.config import EngineCalibrationConfig
from imm_engine.distributions import (
    compute_bootstrap_ci95,
    compute_empirical_ci95,
    sample_beta_conjugate,
    sample_beta_pert,
    sample_gamma_conjugate,
    sample_lognormal_mean_sd,
)
from imm_engine.models import CrewMember, IncidenceOverride, MissionProfile, SimulationResult

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
HOURS_PER_YEAR = 8760.0  # 365 * 24 (matches Ranking PDF 6mo=4380h, 1yr=8760h)
SPE_RATE_PER_YEAR = 3.0 / 53.0  # 0.05660377 / yr (Kim 2009 / ARS CliFF)
SPE_CONDITIONAL_ARS_PROB = 0.05  # 5% probability given SPE

_DATASET_CACHE: dict[str, dict[str, Any]] = {}


def load_dataset(name: str) -> dict[str, Any]:
    """Load and cache processed JSON bundles ('imm100', 'impact119', 'resources', 'comorbidities', 'formulary_2023', 'benchmarks')."""
    if name in _DATASET_CACHE:
        return _DATASET_CACHE[name]
    file_map = {
        "imm100": PROCESSED_DIR / "conditions_imm100.json",
        "impact119": PROCESSED_DIR / "conditions_impact119.json",
        "resources": PROCESSED_DIR / "resources_catalog.json",
        "comorbidities": PROCESSED_DIR / "comorbidities.json",
        "formulary_2023": PROCESSED_DIR / "formulary_2023_diaz.json",
        "benchmarks": PROCESSED_DIR / "nasa_benchmarks.json",
    }
    if name not in file_map:
        raise ValueError(f"Unknown dataset name {name!r}; expected one of {list(file_map)}")
    data = json.loads(file_map[name].read_text())
    _DATASET_CACHE[name] = data
    return data


def normalize_kit_dict(raw_kit: dict[str, float], res_catalog: dict[str, Any] | None = None) -> dict[str, float]:
    """Normalize raw/Orion/custom kit item names into canonical resource_ids (preserving max quantities & pooled rules)."""
    cat = res_catalog if res_catalog is not None else load_dataset("resources")["resources"]
    alias_to_rid: dict[str, str] = {}
    for rid, rmeta in cat.items():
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
    for k_alias, v_rid in extra_aliases.items():
        if v_rid in cat:
            alias_to_rid.setdefault(k_alias, v_rid)

    out: dict[str, float] = {}
    iv_pooled_qty = 0.0
    otoscope_parts: dict[str, float] = {}

    for raw_k, qty in raw_kit.items():
        kl = raw_k.replace("\n", " ").strip().rstrip(".").lower()
        kl = " ".join(kl.split())
        q_f = float(qty)
        if kl in {"iv catheter (18g)", "iv catheter (20g)", "iv catheter (22g)"}:
            iv_pooled_qty += q_f
            continue
        if kl in {"otoscope head", "otoscope handle", "otoscope usb cable"}:
            otoscope_parts[kl] = q_f
            continue
        if kl == "promethazine injectable (phenergan) 50mg/ml single dose vial":
            q_f *= 2.0
        if "ecg" in kl and "blood pressure" in kl:
            if "blood_pressure_monitor" in cat and q_f > 0.0:
                out["blood_pressure_monitor"] = max(out.get("blood_pressure_monitor", 0.0), q_f)
            if "ecg_monitor_device_usb_charge_cable_lead_set_cable_cue_card" in cat and q_f > 0.0:
                r_ecg = "ecg_monitor_device_usb_charge_cable_lead_set_cable_cue_card"
                out[r_ecg] = max(out.get(r_ecg, 0.0), q_f)
            continue
        rid = alias_to_rid.get(kl)
        if rid is None or q_f <= 0.0:
            continue
        out[rid] = max(out.get(rid, 0.0), q_f)

    if "iv_catheter_18g_20g_or_22g" in cat and iv_pooled_qty > 0.0:
        out["iv_catheter_18g_20g_or_22g"] = max(out.get("iv_catheter_18g_20g_or_22g", 0.0), iv_pooled_qty)

    if "otoscope_head_handle_and_usb_cable" in cat and otoscope_parts:
        if "otoscope head" in otoscope_parts and "otoscope handle" in otoscope_parts:
            oto_qty = min(otoscope_parts.values())
            if oto_qty > 0.0:
                out["otoscope_head_handle_and_usb_cable"] = max(out.get("otoscope_head_handle_and_usb_cable", 0.0), oto_qty)

    return out


def _resolve_imm100_stratum(cond: dict[str, Any], crew: CrewMember) -> tuple[dict[str, Any] | None, float]:
    """Select active incidence stratum for IMM-100 condition and check attribute gating.

    Returns (stratum_dict_or_None, baseline_multiplier).
    """
    inc = cond["incidence"]
    req = inc.get("requires_attribute")
    if req:
        if "prior_abdominal_surgery" in req and crew.prior_abdominal_surgery != req["prior_abdominal_surgery"]:
            return None, 0.0
        if "crowns" in req and crew.crowns != req["crowns"]:
            return None, 0.0
        if "sex" in req and crew.sex != req["sex"]:
            return None, 0.0
        if req.get("num_evas_gt_0") and crew.num_evas <= 0:
            return None, 0.0

    strata = inc["strata"]
    # Check specific attribute selectors present on this condition
    sex_key = f"sex:{crew.sex}"
    if sex_key in strata:
        return strata[sex_key], 1.0
    cac_key = f"cac:{str(crew.cac).lower()}"
    if cac_key in strata:
        return strata[cac_key], 1.0
    contacts_key = f"contacts:{str(crew.contacts).lower()}"
    if contacts_key in strata:
        return strata[contacts_key], 1.0
    if crew.crowns and "crowns:true" in strata:
        return strata["crowns:true"], 1.0
    if crew.num_evas > 0 and "eva:true" in strata:
        return strata["eva:true"], 1.0
    if "default" in strata:
        return strata["default"], 1.0

    # If condition only has sex/cac/crowns strata that don't match crew (e.g. female-only vs male crew)
    return None, 0.0


def _resolve_impact119_blocks(
    cond: dict[str, Any], crew: CrewMember
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Resolve crew-matching block and optional vehicle environmental trigger block for IMPACT-119.

    Returns (primary_block, vehicle_env_block_or_None).
    """
    blocks = cond["incidence"]["blocks"]
    # Check 2-block vehicle hazard + crew conditional pattern
    env_block = next((b for b in blocks if b["incidence_type"] == "Environmental"), None)
    if env_block is not None:
        crew_block = next((b for b in blocks if b is not env_block), blocks[0])
        return crew_block, env_block

    # Filter matching strata
    for b in blocks:
        if b["sex"] != "any" and b["sex"] != crew.sex:
            continue
        if b["contacts"] != "any" and (b["contacts"] == "yes") != crew.contacts:
            continue
        if b["crowns"] != "any" and (b["crowns"] == "yes") != crew.crowns:
            continue
        return b, None
    return None, None


def _sample_param_vector_imm100(
    rng: np.random.Generator,
    inc: dict[str, Any],
    stratum: dict[str, Any],
    override: IncidenceOverride | None,
    n_trials: int,
    config: EngineCalibrationConfig,
) -> np.ndarray:
    """Vectorized draw of incidence rate (per PY) or proportion (per mission/EVA) of shape (n_trials,)."""
    if override and override.override_dist is not None:
        od = override.override_dist
        if od == "fixed":
            return np.full(n_trials, float(override.mean or 0.0), dtype=np.float64)
        if od == "lognormal":
            vals = sample_lognormal_mean_sd(rng, float(override.mean or 0.0), float(override.sd or 0.0), size=n_trials)
        elif od == "gamma":
            vals = sample_gamma_conjugate(rng, float(override.events or 0.0), float(override.exposure or 1.0), config.gamma_prior_alpha_offset, size=n_trials)
        elif od == "beta":
            vals = sample_beta_conjugate(rng, float(override.events or 0.0), float(override.exposure or 1.0), config.beta_prior_offset, size=n_trials)
        else:
            raise ValueError(f"Unknown override dist: {od}")
        if (override.override_type or inc["incidence_type"]) == "proportion":
            vals = np.clip(vals, 0.0, 1.0)
        return vals

    dist = inc["incidence_dist"]
    if dist == "fixed":
        vals = np.full(n_trials, float(stratum["fixed_value"]), dtype=np.float64)
    elif dist == "gamma":
        if "a_post" in stratum and "b_post" in stratum:
            vals = rng.gamma(shape=max(stratum["a_post"], 1e-12), scale=1.0 / max(stratum["b_post"], 1e-12), size=n_trials)
        else:
            vals = sample_gamma_conjugate(
                rng, stratum["events"], stratum["person_years"], config.gamma_prior_alpha_offset, size=n_trials
            )
    elif dist == "beta":
        if "a_post" in stratum and "b_post" in stratum:
            vals = rng.beta(max(stratum["a_post"], 1e-12), max(stratum["b_post"], 1e-12), size=n_trials)
        else:
            vals = sample_beta_conjugate(
                rng, stratum["events"], stratum["persons_at_risk"], config.beta_prior_offset, size=n_trials
            )
    elif dist == "lognormal":
        vals = sample_lognormal_mean_sd(rng, stratum["mean"], stratum["sd"], size=n_trials)
    else:
        raise ValueError(f"Unsupported IMM100 dist: {dist}")

    if override and override.relative_risk is not None:
        vals = vals * float(override.relative_risk)
    if inc["incidence_type"] == "proportion":
        vals = np.clip(vals, 0.0, 1.0)
    return vals


def _sample_param_vector_impact119(
    rng: np.random.Generator,
    block: dict[str, Any],
    override: IncidenceOverride | None,
    n_trials: int,
    config: EngineCalibrationConfig | None = None,
) -> np.ndarray:
    """Vectorized draw for an IMPACT-119 Incidence Details block (uses explicit fitted dist params)."""
    if override and override.override_dist is not None:
        od = override.override_dist
        alpha_off = config.gamma_prior_alpha_offset if config else 0.5
        beta_off = config.beta_prior_offset if config else 0.5
        if od == "fixed":
            vals = np.full(n_trials, float(override.mean or 0.0), dtype=np.float64)
        elif od == "lognormal":
            vals = sample_lognormal_mean_sd(rng, float(override.mean or 0.0), float(override.sd or 0.0), size=n_trials)
        elif od == "gamma":
            vals = sample_gamma_conjugate(rng, float(override.events or 0.0), float(override.exposure or 1.0), alpha_off, size=n_trials)
        elif od == "beta":
            vals = sample_beta_conjugate(rng, float(override.events or 0.0), float(override.exposure or 1.0), beta_off, size=n_trials)
        else:
            vals = np.full(n_trials, float(override.mean or 0.0), dtype=np.float64)
        eff_type = override.override_type or ("proportion" if block["occurrence_dist"] == "binomial" else "rate")
        if eff_type == "proportion":
            vals = np.clip(vals, 0.0, 1.0)
        return vals

    dist = block["incidence_dist"]
    dp = block["dist_params"]
    if dist == "gamma":
        shape = float(dp.get("shape", 1.0))
        rate = float(dp.get("rate", 1.0))
        vals = rng.gamma(shape=max(shape, 1e-12), scale=1.0 / max(rate, 1e-12), size=n_trials)
    elif dist == "beta":
        alpha = float(dp.get("alpha", 1.0))
        beta = float(dp.get("beta", 1.0))
        vals = rng.beta(max(alpha, 1e-12), max(beta, 1e-12), size=n_trials)
    elif dist == "log-normal":
        mean = float(dp.get("mean", block.get("mean") or 0.0))
        sd = float(dp.get("sd", block.get("sd") or 0.0))
        vals = sample_lognormal_mean_sd(rng, mean, sd, size=n_trials)
    elif dist == "fixed":
        val = dp.get("rate")
        if val is None:
            val = dp.get("prop.")
        if val is None:
            val = block.get("mean") or 0.0
        vals = np.full(n_trials, float(val), dtype=np.float64)
    else:
        raise ValueError(f"Unsupported 2023 dist: {dist}")

    if override and override.relative_risk is not None:
        vals = vals * float(override.relative_risk)
    if block["occurrence_dist"] == "binomial":
        vals = np.clip(vals, 0.0, 1.0)
    return vals


_LUNAR_DUST_NONE_MULT: dict[str, float] = {
    "dust_exposure_lunar_eva_habitat": 1.5,
    "eye_foreign_body": 1.5,
    "eye_irritation_corneal_abrasion_ulceration": 1.5,
    "eye_irritation_abrasion": 1.5,
    "respiratory_tract_infection_upper": 1.5,
    "respiratory_infection": 1.5,
    "allergic_reaction_mild_to_moderate": 1.5,
}

_LUNAR_DUST_SUITPORT_MULT: dict[str, float] = {
    "dust_exposure_lunar_eva_habitat": 0.35,
    "dust_exposure_lunar_surface_eva": 0.60,
    "eye_foreign_body": 0.75,
    "eye_irritation_corneal_abrasion_ulceration": 0.75,
    "eye_irritation_abrasion": 0.75,
}


def _apply_lunar_eva_multipliers(
    cid: str,
    dataset_mode: str,
    orbit_regime: str,
    lunar_dust_mitigation: str,
    eva_dcs_risk_multiplier: float,
) -> float:
    """Return baseline multiplier for EVA DCS suit profile and lunar regolith mitigation."""
    mult = 1.0
    if eva_dcs_risk_multiplier != 1.0 and cid in {
        "decompression_sickness_secondary_to_extravehicular_activity",
        "eva_related_decompression_sickness",
    }:
        mult *= float(eva_dcs_risk_multiplier)
    if orbit_regime == "lunar_surface" and lunar_dust_mitigation != "standard_airlock":
        if lunar_dust_mitigation == "none":
            mult *= _LUNAR_DUST_NONE_MULT.get(cid, 1.0)
        elif lunar_dust_mitigation == "suitport_enhanced":
            mult *= _LUNAR_DUST_SUITPORT_MULT.get(cid, 1.0)
    return mult


def _compute_crew_qtl(intervals: list[tuple[float, float, float]], mission_hours: float) -> float:
    """Compute exact Quality-Adjusted Time Lost over [0, L] using piecewise-constant FI product rule.

    f_total(t) = 1 - prod_k (1 - f_k(t)), evaluated in exact O(M log M) sweep-line time.
    """
    if not intervals:
        return 0.0
    evts: list[tuple[float, int, float]] = []
    for a, b, f in intervals:
        if f <= 0.0:
            continue
        ca = 0.0 if a < 0.0 else a
        cb = mission_hours if b > mission_hours else b
        if cb > ca + 1e-9:
            fc = 1.0 if f > 1.0 else f
            evts.append((ca, 1, fc))
            evts.append((cb, -1, fc))
    if not evts:
        return 0.0

    evts.sort(key=lambda x: (x[0], x[1]))
    t_prev = evts[0][0]
    zero_count = 0
    active_nonunit = 0
    log_surv = 0.0
    qtl = 0.0

    for t, delta, fc in evts:
        if t > t_prev + 1e-12:
            if zero_count > 0:
                qtl += t - t_prev
            elif active_nonunit > 0:
                qtl += (t - t_prev) * (1.0 - math.exp(log_surv))
            t_prev = t
        if fc >= 1.0 - 1e-12:
            zero_count += delta
        elif delta == 1:
            active_nonunit += 1
            log_surv += math.log1p(-fc)
        else:
            active_nonunit -= 1
            if active_nonunit <= 0:
                active_nonunit = 0
                log_surv = 0.0
            else:
                log_surv -= math.log1p(-fc)
                if log_surv > 0.0:
                    log_surv = 0.0
    return qtl


def _effective_crew_with_comorbidities(
    crew: list[CrewMember],
    comorb_db: dict[str, Any] | None,
    dataset_mode: str,
) -> list[CrewMember]:
    """Resolve crewmember comorbidities into effective NASA attribute flags + condition_overrides."""
    if comorb_db is None or not any(c.comorbidities for c in crew):
        return crew
    by_id = {item["id"]: item for item in comorb_db["comorbidities"]}
    out: list[CrewMember] = []
    for member in crew:
        if not member.comorbidities:
            out.append(member)
            continue
        cac = member.cac
        crowns = member.crowns
        contacts = member.contacts
        pas = member.prior_abdominal_surgery
        merged_ov: dict[str, IncidenceOverride] = dict(member.condition_overrides)

        # Accumulate RRs multiplicatively per condition and apply highest/latest direct override if present
        rr_accum: dict[str, float] = defaultdict(lambda: 1.0)
        direct_ov: dict[str, IncidenceOverride] = {}
        for cm_id in member.comorbidities:
            cm = by_id.get(cm_id)
            if cm is None:
                raise ValueError(f"Unknown comorbidity id: {cm_id!r}")
            flag = cm.get("nasa_attribute_flag")
            if flag == "cac":
                cac = True
            elif flag == "crowns":
                crowns = True
            elif flag == "contacts":
                contacts = True
            elif flag == "prior_abdominal_surgery":
                pas = True

            for eff in cm["effects"]:
                cid = eff["condition_id_imm100"] if dataset_mode == "imm100" else eff["condition_id_impact119"]
                if not cid:
                    continue
                atype = eff["adjustment_type"]
                if atype == "nasa_stratum":
                    # Handled via attribute flag (already set)
                    continue
                if atype == "relative_risk_multiplier":
                    rr_accum[cid] *= float(eff["value"])
                elif atype == "override_rate_per_py":
                    # Take max if multiple direct rate overrides target same condition
                    val = float(eff["value"])
                    prev = direct_ov.get(cid)
                    if prev is None or (prev.mean or 0.0) < val:
                        direct_ov[cid] = IncidenceOverride(
                            override_type="rate",
                            override_dist="fixed",
                            mean=val,
                            source_note=eff["citation"],
                        )
                elif atype == "override_proportion":
                    val = float(eff["value"])
                    prev = direct_ov.get(cid)
                    if prev is None or (prev.mean or 0.0) < val:
                        direct_ov[cid] = IncidenceOverride(
                            override_type="proportion",
                            override_dist="fixed",
                            mean=val,
                            source_note=eff["citation"],
                        )

        # Merge into condition_overrides (respecting explicit user condition_overrides above comorbidities)
        all_cids = set(rr_accum.keys()) | set(direct_ov.keys())
        for cid in all_cids:
            if cid in merged_ov:
                continue
            if cid in direct_ov:
                merged_ov[cid] = direct_ov[cid]
            else:
                # Realistic cap at 25x if user stacks many overlapping factors
                merged_ov[cid] = IncidenceOverride(relative_risk=min(rr_accum[cid], 25.0))

        out.append(
            CrewMember(
                id=member.id,
                sex=member.sex,
                cac=cac,
                crowns=crowns,
                contacts=contacts,
                prior_abdominal_surgery=pas,
                num_evas=member.num_evas,
                comorbidities=list(member.comorbidities),
                condition_overrides=merged_ov,
            )
        )
    return out


def _fast_pert(
    rng: np.random.Generator,
    lo: float,
    hi: float,
    mode: float | None = None,
    lambd: float = 4.0,
) -> float:
    span = hi - lo
    if span <= 1e-15:
        return lo
    if mode is None:
        m = 0.5 * (lo + hi)
    else:
        m = lo if mode < lo else (hi if mode > hi else mode)
    a = 1.0 + lambd * (m - lo) / span
    b = 1.0 + lambd * (hi - m) / span
    if a < 1e-9:
        a = 1e-9
    if b < 1e-9:
        b = 1e-9
    return lo + float(rng.beta(a, b)) * span


def _poisson_event_times(rng: np.random.Generator, lam_per_yr: float, L_hrs: float) -> list[float]:
    if lam_per_yr <= 0.0:
        return []
    rate_per_hr = lam_per_yr / HOURS_PER_YEAR
    # Fast expectation cutoff when expected < 0.02
    exp_cnt = rate_per_hr * L_hrs
    if exp_cnt == 0.0:
        return []
    # Exact Poisson count + uniform times on [0, L] is mathematically identical to homogeneous Exp inter-arrivals!
    k = int(rng.poisson(exp_cnt))
    if k == 0:
        return []
    return list(rng.uniform(0.0, L_hrs, size=k))


def run_simulation(
    mission: MissionProfile,
    n_trials: int = 10000,
    config: EngineCalibrationConfig | None = None,
    condition_param_overrides: dict[str, dict[str, Any]] | None = None,
    track_resource_quantiles: bool = True,
) -> SimulationResult:
    """Run Monte Carlo simulation for a MissionProfile under IMM-100 or IMPACT-119.

    Args:
        mission: MissionProfile specifying duration, crew, treatment_mode, dataset_mode, etc.
        n_trials: Number of Monte Carlo trials (overridden if config.use_adaptive_convergence=True).
        config: EngineCalibrationConfig specifying prior/RAF/timing conventions.
        condition_param_overrides: Optional condition-specific scenario/rate patches
            (e.g., Orion Appendix C Depression BC=100% and Node 3 Fire rates).
        track_resource_quantiles: If False, skips storing per-trial 2D resource arrays and
            computing p50-p99 quantiles (useful for fast calibration sweeps).
    """
    t_start = time.perf_counter()
    cfg = config or EngineCalibrationConfig()
    seed = cfg.random_seed
    rng = np.random.default_rng(seed)

    dataset_mode = mission.dataset_mode
    comorb_db = load_dataset("comorbidities")
    crew = _effective_crew_with_comorbidities(mission.crew, comorb_db, dataset_mode)
    C = len(crew)
    if C == 0:
        raise ValueError("MissionProfile.crew must contain at least 1 CrewMember")
    L = mission.mission_hours

    raw_ds = load_dataset(dataset_mode)
    all_conditions = raw_ds["conditions"]

    # Filter conditions cleanly
    active_conditions: list[dict[str, Any]] = []
    excluded_set = set(mission.excluded_condition_ids)
    for c in all_conditions:
        cid = c["condition_id"]
        if cid in excluded_set or c.get("file_name", "") in excluded_set:
            continue
        if dataset_mode == "imm100" and c.get("optional_100th_condition") and not cfg.include_dental_filling_loss_reconstructed:
            continue
        # Gate surface/lunar dust conditions in IMPACT-119 when orbit_regime is leo/cislunar
        if dataset_mode == "impact119":
            seg = c["incidence"]["blocks"][0].get("segment", "")
            if mission.orbit_regime in {"leo", "cislunar"} and ("Surface" in seg or "EVA Habitat" in seg):
                continue
        active_conditions.append(c)

    N_cond = len(active_conditions)
    cid_list = [c["condition_id"] for c in active_conditions]
    cid_to_idx = {cid: idx for idx, cid in enumerate(cid_list)}
    cat_list = [c.get("category", "Medical") for c in active_conditions]

    # Resources setup (for both IMM-100 and IMPACT-119 via 118-condition crosswalk)
    res_catalog = load_dataset("resources")["resources"]
    res_ids = sorted(res_catalog.keys())
    res_to_idx = {rid: idx for idx, rid in enumerate(res_ids)}
    N_res = len(res_ids)

    # Initial kit quantities mapped to canonical resource indices
    kit_init = np.zeros(N_res, dtype=np.float64)
    res_consumable = np.ones(N_res, dtype=bool)
    res_alt_indices: list[list[int]] = [[] for _ in range(N_res)]

    for idx, rid in enumerate(res_ids):
        rmeta = res_catalog[rid]
        res_consumable[idx] = bool(rmeta["consumable"])
        res_alt_indices[idx] = [res_to_idx[a] for a in rmeta.get("alternative_resource_ids", []) if a in res_to_idx]
        if mission.treatment_mode in {"fully_treated", "medcap"}:
            kit_init[idx] = float(rmeta["iss_qty_available"])
        elif mission.treatment_mode == "untreated":
            kit_init[idx] = 0.0
        elif mission.treatment_mode == "custom_kit":
            kit_init[idx] = 0.0

    if mission.treatment_mode == "custom_kit" and mission.custom_kit is not None:
        for rid, q_f in normalize_kit_dict(mission.custom_kit, res_catalog).items():
            if rid in res_to_idx:
                kit_init[res_to_idx[rid]] = float(q_f)

    # Pre-compile per-condition static arrays for ultra-fast trial execution
    param_ov = condition_param_overrides or {}

    # Pre-compile resource lists per condition (idx -> (bc_list, wc_list)) where item = (res_idx, req_qty, is_consumable, is_essential)
    cond_res_bc: list[list[tuple[int, float, bool, bool]]] = [[] for _ in range(N_cond)]
    cond_res_wc: list[list[tuple[int, float, bool, bool]]] = [[] for _ in range(N_cond)]
    for idx, c in enumerate(active_conditions):
        for ritem in c.get("resources", []):
            rid = ritem["resource_id"]
            if rid not in res_to_idx:
                continue
            ridx = res_to_idx[rid]
            cons = bool(res_consumable[ridx])
            ess = bool(ritem["essential"])
            if ritem["req_bc"] > 0:
                cond_res_bc[idx].append((ridx, float(ritem["req_bc"]), cons, ess))
            if ritem["req_wc"] > 0:
                cond_res_wc[idx].append((ridx, float(ritem["req_wc"]), cons, ess))

    # Determine trial batch budget
    max_trials = cfg.convergence_max_trials if cfg.use_adaptive_convergence else n_trials
    batch_size = min(cfg.convergence_batch_size if cfg.use_adaptive_convergence else n_trials, max_trials)
    if batch_size <= 0:
        batch_size = n_trials

    # Pre-build scenario outcome tables (per condition, per scenario 0=TBC, 1=TWC, 2=UTBC, 3=UTWC)
    # Using Python tuples for fast unpacking inside loop
    scen_names_100 = ("treated_bc", "treated_wc", "untreated_bc", "untreated_wc")
    scen_names_119 = ("tbc", "twc", "utbc", "utwc")
    cond_bc_range: list[tuple[float, float]] = []
    cond_scen_data: list[list[tuple[float, float, float, float, float, float, float, float, float, float, float, float, float, float]]] = []
    # Tuple fields per scenario:
    # (cp1_fi_lo, cp1_fi_hi, cp1_d_lo, cp1_d_hi, cp2_fi_lo, cp2_fi_hi, cp2_d_lo, cp2_d_mode, cp2_d_hi,
    #  cp3_fi_lo, cp3_fi_hi, ev_lo, ev_hi, lo_lo, lo_hi) -> 15 floats!

    for idx, c in enumerate(active_conditions):
        cid = c["condition_id"]
        ov_c = param_ov.get(cid, {})
        if ov_c.get("bc_only"):
            cond_bc_range.append((1.0, 1.0))
        else:
            cond_bc_range.append((float(c["bc_prob_range"][0]), float(c["bc_prob_range"][1])))

        scens_out = []
        if dataset_mode == "imm100":
            for sname in scen_names_100:
                s = c["scenarios"][sname]
                cp2_d = s["cp2_dur_hrs"]
                cp2_mode = cp2_d["ml"] if cfg.cp2_duration_mode == "ml" else 0.5 * (cp2_d["min"] + cp2_d["max"])
                ev_lo, ev_hi = float(s["cp3_evac"][0]), float(s["cp3_evac"][1])
                if sname == "treated_wc" and "wc_evac_override" in ov_c:
                    ev_lo = ev_hi = float(ov_c["wc_evac_override"])
                scens_out.append((
                    float(s["cp1_fi"][0]), float(s["cp1_fi"][1]),
                    float(s["cp1_dur_hrs"][0]), float(s["cp1_dur_hrs"][1]),
                    float(s["cp2_fi"][0]), float(s["cp2_fi"][1]),
                    float(cp2_d["min"]), float(cp2_mode), float(cp2_d["max"]),
                    float(s["cp3_fi"][0]), float(s["cp3_fi"][1]),
                    ev_lo, ev_hi,
                    float(s["cp3_locl"][0]), float(s["cp3_locl"][1]),
                ))
        else:
            for sname in scen_names_119:
                s = c["scenarios"][sname]
                cp2_min = float(s["cp2_dur_min_hrs"])
                cp2_max = float(s["cp2_dur_max_hrs"])
                cp2_mode = 0.5 * (cp2_min + cp2_max)
                ti1 = float(s["cp1_ti"])
                d1 = float(s["cp1_dur_hrs"])
                ti2 = float(s["cp2_ti"])
                ti3 = float(s["cp3_ti"])
                scens_out.append((
                    ti1, ti1, d1, d1,
                    ti2, ti2, cp2_min, cp2_mode, cp2_max,
                    ti3, ti3,
                    float(s["cp3_rtdc"][0]), float(s["cp3_rtdc"][1]),
                    float(s["cp3_locl"][0]), float(s["cp3_locl"][1]),
                ))
        cond_scen_data.append(scens_out)

    # Pre-compile HSTC domain vectors for IMPACT-119 (per cond idx, per scen 'tbc'/'twc'/'utbc'/'utwc' -> dict domain->frac)
    hstc_domain_names = [
        "cognitive_simple", "cognitive_complex", "communications", "interpersonal",
        "vision", "hearing", "cardiopulmonary", "dentition", "gi", "gu",
        "hand_dom", "hand_any", "upper_extremity", "lower_extremity",
        "ambul_standing", "translation_stab", "don_doff_eq", "pressure_ops",
    ]
    cond_hstc: list[dict[str, dict[str, float]]] = []
    if dataset_mode == "impact119":
        for c in active_conditions:
            hm = c.get("hstc_impairment", {})
            p2 = hm.get("Phase 2: Treatment", {})
            p3 = hm.get("Phase 3: Condition End State", {})
            dmap = {}
            for sname in scen_names_119:
                p2d = p2.get(sname, {}).get("domains", {})
                p3d = p3.get(sname, {}).get("domains", {})
                dmap[sname] = {
                    "p2": {d: v / 3763.0 for d, v in p2d.items()},
                    "p3": {d: v / 3763.0 for d, v in p3d.items()},
                }
            cond_hstc.append(dmap)

    # Trial-level output buffers
    tme_trials = np.zeros(max_trials, dtype=np.float64)
    chi_trials = np.zeros(max_trials, dtype=np.float64)
    evac_trials = np.zeros(max_trials, dtype=np.float64)
    locl_trials = np.zeros(max_trials, dtype=np.float64)
    env_evac_trials = np.zeros(max_trials, dtype=np.float64)
    env_locl_trials = np.zeros(max_trials, dtype=np.float64)
    inj_evac_trials = np.zeros(max_trials, dtype=np.float64)
    inj_locl_trials = np.zeros(max_trials, dtype=np.float64)
    med_evac_trials = np.zeros(max_trials, dtype=np.float64)
    med_locl_trials = np.zeros(max_trials, dtype=np.float64)

    cond_occ_total = np.zeros(N_cond, dtype=np.int64)
    cond_trials_gt0 = np.zeros(N_cond, dtype=np.int64)
    cond_qtl_sum = np.zeros(N_cond, dtype=np.float64)
    cond_evac_cnt = np.zeros(N_cond, dtype=np.int64)
    cond_locl_cnt = np.zeros(N_cond, dtype=np.int64)

    resupply_days = mission.resupply_interval_days
    resupply_active = bool(
        resupply_days is not None
        and resupply_days > 0.0
        and resupply_days < mission.duration_days
    )
    resupply_hrs = float(resupply_days) * 24.0 if resupply_active else None

    track_res_q = bool(track_resource_quantiles and N_res > 0)
    need_kit_state = bool(mission.treatment_mode in {"medcap", "custom_kit"})
    res_uses_trials = np.zeros((max_trials, N_res), dtype=np.float64) if track_res_q else None
    res_net_trials = np.zeros((max_trials, N_res), dtype=np.float64) if track_res_q else None
    res_cycle_peak_trials = np.zeros((max_trials, N_res), dtype=np.float64) if (resupply_active and track_res_q) else None
    res_depleted_trials = np.zeros((max_trials, N_res), dtype=np.uint8) if (resupply_active and track_res_q) else None
    res_restocked_sum = np.zeros(N_res, dtype=np.float64) if resupply_active else None
    hstc_accum = {d: 0.0 for d in hstc_domain_names} if dataset_mode == "impact119" else {}

    # Pre-resolve per-(crew, cond) static metadata
    # Each active pair: (crew_idx, cond_idx, trigger_kind, sa_tuple, env_block_or_None, base_block_or_stratum, override)
    active_pairs: list[tuple[int, int, str, tuple[float, float, float] | None, Any, Any, IncidenceOverride | None]] = []
    # Also identify mission-level environmental triggers (SPE/ARS in imm100 or 2-block Environmental in impact119)
    mission_env_triggers: list[tuple[int, Any]] = []  # (cond_idx, info)

    if dataset_mode == "imm100":
        for cond_idx, c in enumerate(active_conditions):
            cid = c["condition_id"]
            trig = c["incidence"]["special_trigger"]
            sa_h = c["incidence"].get("sa_hours")
            sa_tup = (float(sa_h["min"]), float(sa_h["peak"]), float(sa_h["max"])) if sa_h else None
            ov_cond_rate = param_ov.get(cid, {}).get("rate_per_py")

            if trig == "spe_ars":
                if cfg.ars_spe_mode == "leo_excluded" and mission.orbit_regime == "leo":
                    continue
                if cfg.ars_spe_mode == "spe_poisson_conditional":
                    mission_env_triggers.append((cond_idx, ("spe_ars_imm100", c)))
                    for ci, member in enumerate(crew):
                        ov = member.condition_overrides.get(cid)
                        if ov is not None and ov.override_dist is not None:
                            st, _ = _resolve_imm100_stratum(c, member)
                            active_pairs.append((ci, cond_idx, "standard", None, c["incidence"], st or c["incidence"]["strata"].get("default", {}), ov))
                else:
                    # fixed_rate per crewmember
                    for ci, member in enumerate(crew):
                        st, mult = _resolve_imm100_stratum(c, member)
                        if st is not None and mult > 0:
                            active_pairs.append((ci, cond_idx, "standard", None, c["incidence"], st, member.condition_overrides.get(cid)))
                continue

            for ci, member in enumerate(crew):
                st, mult = _resolve_imm100_stratum(c, member)
                if st is None or mult <= 0.0:
                    continue
                ov = member.condition_overrides.get(cid)
                if ov_cond_rate is not None and ov is None:
                    ov = IncidenceOverride(override_type="rate", override_dist="fixed", mean=float(ov_cond_rate))
                active_pairs.append((ci, cond_idx, trig, sa_tup, c["incidence"], st, ov))
    else:
        seen_env_cond = set()
        for cond_idx, c in enumerate(active_conditions):
            cid = c["condition_id"]
            for ci, member in enumerate(crew):
                prim, env_b = _resolve_impact119_blocks(c, member)
                if prim is None:
                    continue
                ov = member.condition_overrides.get(cid)
                if env_b is not None:
                    if cond_idx not in seen_env_cond:
                        seen_env_cond.add(cond_idx)
                        mission_env_triggers.append((cond_idx, ("env_impact119", env_b, prim)))
                    if ov is not None and ov.override_dist is not None:
                        active_pairs.append((ci, cond_idx, "standard", None, prim, prim, ov))
                    continue
                itype = prim["incidence_type"]
                seg = prim["segment"]
                onset = prim.get("onset_timing_hours")
                sa_tup = (float(onset["min"]), float(onset["most_likely"]), float(onset["max"])) if onset else None
                if itype == "SAS":
                    trig = "space_adaptation"
                elif itype == "EVA" or prim["occurrence_dist"] == "binomial" and "EVA" in seg:
                    trig = "eva"
                elif "Gravity Well" in seg:
                    trig = "gravity_well"
                else:
                    trig = "standard"
                active_pairs.append((ci, cond_idx, trig, sa_tup, prim, prim, ov))

    # Execute batches
    completed_trials = 0
    converged = False
    sd_history: list[tuple[float, float, float]] = []

    while completed_trials < max_trials:
        cur_b = min(batch_size, max_trials - completed_trials)

        # 1. Batch-vectorized parameter sampling for all active (crew, cond) pairs -> dict[pair_idx -> ndarray(cur_b,)]
        sampled_params: list[np.ndarray] = []
        for ci, cond_idx, trig, sa_tup, meta, st, ov in active_pairs:
            if dataset_mode == "imm100":
                vec = _sample_param_vector_imm100(rng, meta, st, ov, cur_b, cfg)
                is_prop = meta["incidence_type"] == "proportion"
            else:
                vec = _sample_param_vector_impact119(rng, st, ov, cur_b, cfg)
                is_prop = st["occurrence_dist"] == "binomial"
            if ov is not None and ov.override_type is not None:
                is_prop = ov.override_type == "proportion"
            if ov is None or ov.override_dist is None:
                mult_env = _apply_lunar_eva_multipliers(
                    cid_list[cond_idx],
                    dataset_mode,
                    mission.orbit_regime,
                    mission.lunar_dust_mitigation,
                    mission.eva_dcs_risk_multiplier,
                )
                if mult_env != 1.0:
                    vec = vec * mult_env
                    if is_prop:
                        vec = np.clip(vec, 0.0, 1.0)
            sampled_params.append(vec)

        # Sample mission-level environmental trigger rates if any
        env_rates: list[np.ndarray] = []
        for cond_idx, info in mission_env_triggers:
            kind = info[0]
            if kind == "spe_ars_imm100":
                env_rates.append(np.full(cur_b, SPE_RATE_PER_YEAR, dtype=np.float64))
            else:
                env_b = info[1]
                env_rates.append(_sample_param_vector_impact119(rng, env_b, None, cur_b, cfg))

        # Schedule EVAs per crewmember evenly spaced inside (0, L)
        eva_schedules = [
            [(e + 0.5) * L / crew[ci].num_evas for e in range(crew[ci].num_evas)]
            for ci in range(C)
        ]

        # 2. Vectorized candidate event generation per batch -> list[list[(t0, ci, cond_idx)]]
        trial_events: list[list[tuple[float, int, int]]] = [[] for _ in range(cur_b)]
        l_over_yr = L / HOURS_PER_YEAR
        n_trans_gw = 1 if mission.orbit_regime in {"leo", "cislunar"} else 2

        for m_idx, (cond_idx, info) in enumerate(mission_env_triggers):
            exp_arr = np.maximum(env_rates[m_idx], 0.0) * l_over_yr
            ks = rng.poisson(exp_arr)
            nz = np.flatnonzero(ks)
            if nz.size == 0:
                continue
            cid = cid_list[cond_idx]
            if info[0] == "spe_ars_imm100":
                p_base = SPE_CONDITIONAL_ARS_PROB
            else:
                prim_b = info[2]
                p_base = float(prim_b["dist_params"].get("prop.", prim_b.get("mean") or 1.0))
            crew_probs = []
            for member in crew:
                ov = member.condition_overrides.get(cid)
                if ov is not None and ov.override_dist is not None:
                    # Direct rate or direct prob override is handled independently in active_pairs
                    pc = 0.0
                elif ov and ov.relative_risk:
                    pc = p_base * ov.relative_risk
                else:
                    pc = p_base
                crew_probs.append(1.0 if pc >= 1.0 else (0.0 if pc <= 0.0 else float(pc)))

            ks_nz = ks[nz].tolist()
            t_all = rng.uniform(0.0, L, size=sum(ks_nz)).tolist()
            pos = 0
            for bi_i, k_int in zip(nz.tolist(), ks_nz):
                ev_list = trial_events[bi_i]
                for th in t_all[pos : pos + k_int]:
                    for ci, pc in enumerate(crew_probs):
                        if pc > 0.0 and rng.random() < pc:
                            ev_list.append((th, ci, cond_idx))
                pos += k_int

        for p_idx, (ci, cond_idx, trig, sa_tup, meta, st, ov) in enumerate(active_pairs):
            vals = sampled_params[p_idx]
            if trig == "standard":
                if ov is not None and ov.override_type is not None:
                    is_bern = ov.override_type == "proportion"
                else:
                    is_bern = (
                        dataset_mode == "imm100"
                        and meta.get("incidence_type") == "proportion"
                        and meta.get("occurrence_dist") == "bernoulli"
                    )
                if is_bern:
                    probs = np.clip(vals, 0.0, 1.0)
                    hits = np.flatnonzero(rng.random(cur_b) < probs)
                    if hits.size > 0:
                        ts = rng.uniform(0.0, L, size=hits.size).tolist()
                        for bi_i, t0 in zip(hits.tolist(), ts):
                            trial_events[bi_i].append((t0, ci, cond_idx))
                else:
                    exp_arr = np.maximum(vals, 0.0) * l_over_yr
                    ks = rng.poisson(exp_arr)
                    nz = np.flatnonzero(ks)
                    if nz.size > 0:
                        ks_nz = ks[nz].tolist()
                        ts = rng.uniform(0.0, L, size=sum(ks_nz)).tolist()
                        pos = 0
                        for bi_i, k_int in zip(nz.tolist(), ks_nz):
                            ev_list = trial_events[bi_i]
                            if k_int == 1:
                                ev_list.append((ts[pos], ci, cond_idx))
                                pos += 1
                            else:
                                for t0 in ts[pos : pos + k_int]:
                                    ev_list.append((t0, ci, cond_idx))
                                pos += k_int
            elif trig == "space_adaptation":
                probs = np.clip(vals, 0.0, 1.0)
                hits = np.flatnonzero(rng.random(cur_b) < probs)
                if hits.size > 0:
                    if sa_tup is not None:
                        h_min, h_peak, h_max = sa_tup
                    else:
                        h_min, h_peak, h_max = 0.0, 48.0, 120.0
                    t0s = sample_beta_pert(rng, h_min, h_max, h_peak, size=hits.size).tolist()
                    for bi_i, t0 in zip(hits.tolist(), t0s):
                        if t0 < L:
                            trial_events[bi_i].append((t0, ci, cond_idx))
            elif trig == "eva":
                t_evas = eva_schedules[ci]
                if t_evas:
                    probs = np.clip(vals, 0.0, 1.0)
                    for t_eva in t_evas:
                        hits = np.flatnonzero(rng.random(cur_b) < probs)
                        if hits.size > 0:
                            for bi_i in hits.tolist():
                                trial_events[bi_i].append((t_eva, ci, cond_idx))
            elif trig == "gravity_well":
                probs = np.clip(vals, 0.0, 1.0)
                for tr_i in range(n_trans_gw):
                    t0 = max(0.0, L - 24.0) if tr_i == 0 else min(L - 1.0, 24.0)
                    hits = np.flatnonzero(rng.random(cur_b) < probs)
                    if hits.size > 0:
                        for bi_i in hits.tolist():
                            trial_events[bi_i].append((t0, ci, cond_idx))

        use_res_loop = bool(track_res_q or need_kit_state)
        is_untreated_mode = mission.treatment_mode == "untreated"
        is_fully_treated_mode = mission.treatment_mode == "fully_treated"

        for b_i in range(cur_b):
            t_idx = completed_trials + b_i
            events = trial_events[b_i]
            if not events:
                chi_trials[t_idx] = 100.0
                continue

            if len(events) > 1:
                events.sort(key=lambda x: x[0])

            # Per-trial state
            crew_cutoff = [L + 1.0] * C
            cond_busy_until: dict[tuple[int, int], float] = {}
            crew_intervals: list[list[tuple[float, float, float]]] = [[] for _ in range(C)]
            kit_rem = kit_init.copy() if need_kit_state else None
            # Track active consumable windows per crewmember: crew_active_res[ci][ridx] = [(end_t, req_qty), ...]
            crew_active_res = [defaultdict(list) for _ in range(C)] if use_res_loop else None
            cur_cycle = 0
            cycle_net = np.zeros(N_res, dtype=np.float64) if resupply_active else None
            trial_cycle_peak = np.zeros(N_res, dtype=np.float64) if resupply_active else None

            trial_tme = 0
            trial_evac = False
            trial_locl = False
            cat_evac_env = False
            cat_locl_env = False
            cat_evac_inj = False
            cat_locl_inj = False
            cat_evac_med = False
            cat_locl_med = False
            cond_seen_trial: set[int] = set()

            for t0, ci, cond_idx in events:
                if resupply_active and resupply_hrs is not None:
                    ev_cycle = int(t0 // resupply_hrs)
                    if ev_cycle > cur_cycle:
                        if kit_rem is not None and res_restocked_sum is not None:
                            used_cons = np.where(res_consumable, np.maximum(0.0, kit_init - kit_rem), 0.0)
                            res_restocked_sum += used_cons
                            kit_rem = np.where(res_consumable, kit_init, kit_rem)
                        elif is_fully_treated_mode and cycle_net is not None and res_restocked_sum is not None:
                            res_restocked_sum += np.where(res_consumable, cycle_net, 0.0)
                        if trial_cycle_peak is not None and cycle_net is not None:
                            np.maximum(trial_cycle_peak, cycle_net, out=trial_cycle_peak)
                            cycle_net.fill(0.0)
                        cur_cycle = ev_cycle

                if t0 >= crew_cutoff[ci]:
                    continue
                if cfg.enable_duplicate_suppression:
                    busy_t = cond_busy_until.get((ci, cond_idx))
                    if busy_t is not None and t0 < busy_t:
                        continue

                trial_tme += 1
                cond_occ_total[cond_idx] += 1
                cond_seen_trial.add(cond_idx)

                # Severity BC vs WC
                bc_lo, bc_hi = cond_bc_range[cond_idx]
                p_bc = bc_lo if bc_lo == bc_hi else float(rng.uniform(bc_lo, bc_hi))
                is_bc = rng.random() < p_bc

                # Resource Check & RAF (for both IMM-100 and IMPACT-119)
                if is_untreated_mode:
                    raf = 0.0
                    if track_res_q:
                        res_list = cond_res_bc[cond_idx] if is_bc else cond_res_wc[cond_idx]
                        if res_list:
                            sc_t = cond_scen_data[cond_idx][0 if is_bc else 1]
                            dur_est = sc_t[3] + sc_t[7]
                            rem_frac = 1.0
                            if cfg.enable_mission_end_proration and dur_est > 1.0 and (t0 + dur_est) > L:
                                rem_frac = max(0.0, (L - t0) / dur_est)
                            for ridx, raw_req, is_cons, _is_ess in res_list:
                                req = raw_req
                                if is_cons and rem_frac < 1.0 and req >= 2.0:
                                    req = max(1.0, req * rem_frac)
                                res_uses_trials[t_idx, ridx] += req
                                if not is_cons:
                                    if req > res_net_trials[t_idx, ridx]:
                                        res_net_trials[t_idx, ridx] = req
                                else:
                                    already = 0.0
                                    if cfg.enable_concurrent_max_consumables and dur_est > 0.0 and crew_active_res is not None:
                                        win_list = crew_active_res[ci][ridx]
                                        if win_list:
                                            kept = [(et, q) for et, q in win_list if et > t0]
                                            crew_active_res[ci][ridx] = kept
                                            if kept:
                                                already = max(q for _, q in kept)
                                    net_need = max(0.0, req - already)
                                    res_net_trials[t_idx, ridx] += net_need
                                    if cycle_net is not None:
                                        cycle_net[ridx] += net_need
                                    if res_depleted_trials is not None and net_need > 0.0:
                                        res_depleted_trials[t_idx, ridx] = 1
                elif use_res_loop:
                    raf = 1.0
                    res_list = cond_res_bc[cond_idx] if is_bc else cond_res_wc[cond_idx]
                    if res_list:
                        sc_t = cond_scen_data[cond_idx][0 if is_bc else 1]
                        dur_est = sc_t[3] + sc_t[7]  # approx CP1_hi + CP2_mode
                        rem_frac = 1.0
                        if cfg.enable_mission_end_proration and dur_est > 1.0 and (t0 + dur_est) > L:
                            rem_frac = max(0.0, (L - t0) / dur_est)

                        ess_ratios: list[float] = []
                        ess_hits = 0
                        ess_total = 0

                        for ridx, raw_req, is_cons, is_ess in res_list:
                            req = raw_req
                            if is_cons and rem_frac < 1.0 and req >= 2.0:
                                req = max(1.0, req * rem_frac)

                            if track_res_q:
                                res_uses_trials[t_idx, ridx] += req

                            if not is_cons:
                                # Non-consumable: infinite simultaneous reuse if present (>= 1 in kit)
                                if track_res_q and req > res_net_trials[t_idx, ridx]:
                                    res_net_trials[t_idx, ridx] = req
                                avail = req if kit_init[ridx] > 0 else 0.0
                                ratio = 1.0 if avail >= req else 0.0
                            else:
                                # Consumable: check concurrent overlap on same crewmember (Assumption #21)
                                already = 0.0
                                if cfg.enable_concurrent_max_consumables and dur_est > 0.0 and crew_active_res is not None:
                                    win_list = crew_active_res[ci][ridx]
                                    if win_list:
                                        kept = [(et, q) for et, q in win_list if et > t0]
                                        crew_active_res[ci][ridx] = kept
                                        if kept:
                                            already = max(q for _, q in kept)

                                net_need = max(0.0, req - already)
                                if track_res_q:
                                    res_net_trials[t_idx, ridx] += net_need
                                    if cycle_net is not None:
                                        cycle_net[ridx] += net_need

                                if is_fully_treated_mode:
                                    avail_net = net_need
                                    if crew_active_res is not None:
                                        crew_active_res[ci][ridx].append((t0 + max(dur_est, 1.0), req))
                                else:
                                    # Check kit_rem + optional therapeutic alternative (Assumption #22)
                                    got = 0.0
                                    if kit_rem is not None:
                                        if kit_rem[ridx] > 0.0 and net_need > 0.0:
                                            take = min(kit_rem[ridx], net_need)
                                            kit_rem[ridx] -= take
                                            got += take
                                        still_need = net_need - got
                                        if still_need > 1e-9 and cfg.enable_alternative_resources:
                                            for alt_idx in res_alt_indices[ridx]:
                                                if kit_rem[alt_idx] > 0.0:
                                                    take_alt = min(kit_rem[alt_idx], still_need)
                                                    kit_rem[alt_idx] -= take_alt
                                                    got += take_alt
                                                    still_need -= take_alt
                                                    if still_need <= 1e-9:
                                                        break
                                    if got > 0.0 and crew_active_res is not None:
                                        crew_active_res[ci][ridx].append((t0 + max(dur_est, 1.0), min(req, already + got)))
                                    avail_net = got
                                    if res_depleted_trials is not None and avail_net < net_need - 1e-9:
                                        res_depleted_trials[t_idx, ridx] = 1

                                avail_total = min(req, already + avail_net)
                                ratio = min(1.0, avail_total / max(req, 1e-12))

                            if is_ess:
                                ess_total += 1
                                ess_ratios.append(ratio)
                                if ratio >= 1.0 - 1e-6:
                                    ess_hits += 1

                        if ess_total > 0:
                            if cfg.raf_essential_aggregation == "line_fraction":
                                raf = ess_hits / ess_total
                            elif cfg.raf_essential_aggregation == "min_ratio":
                                raf = min(ess_ratios)
                            else:
                                raf = sum(ess_ratios) / ess_total
                else:
                    raf = 1.0

                # Resolve treated vs untreated pathway
                sc_t = cond_scen_data[cond_idx][0 if is_bc else 1]
                sc_u = cond_scen_data[cond_idx][2 if is_bc else 3]

                if cfg.raf_mode == "all_or_nothing":
                    use_treated = raf >= (1.0 - 1e-9)
                    w = 1.0 if use_treated else 0.0
                elif cfg.raf_mode == "mixture":
                    use_treated = True if raf >= 1.0 else (False if raf <= 0.0 else (rng.random() < raf))
                    w = 1.0 if use_treated else 0.0
                else:
                    w = raf

                if w >= 1.0 - 1e-12:
                    f1_lo, f1_hi, d1_lo, d1_hi, f2_lo, f2_hi, d2_lo, d2_m, d2_hi, f3_lo, f3_hi, ev_lo, ev_hi, lo_lo, lo_hi = sc_t
                elif w <= 1e-12:
                    f1_lo, f1_hi, d1_lo, d1_hi, f2_lo, f2_hi, d2_lo, d2_m, d2_hi, f3_lo, f3_hi, ev_lo, ev_hi, lo_lo, lo_hi = sc_u
                else:
                    omw = 1.0 - w
                    f1_lo = w * sc_t[0] + omw * sc_u[0]
                    f1_hi = w * sc_t[1] + omw * sc_u[1]
                    d1_lo = w * sc_t[2] + omw * sc_u[2]
                    d1_hi = w * sc_t[3] + omw * sc_u[3]
                    f2_lo = w * sc_t[4] + omw * sc_u[4]
                    f2_hi = w * sc_t[5] + omw * sc_u[5]
                    d2_lo = w * sc_t[6] + omw * sc_u[6]
                    d2_m = w * sc_t[7] + omw * sc_u[7]
                    d2_hi = w * sc_t[8] + omw * sc_u[8]
                    f3_lo = w * sc_t[9] + omw * sc_u[9]
                    f3_hi = w * sc_t[10] + omw * sc_u[10]
                    ev_lo = w * sc_t[11] + omw * sc_u[11]
                    ev_hi = w * sc_t[12] + omw * sc_u[12]
                    lo_lo = w * sc_t[13] + omw * sc_u[13]
                    lo_hi = w * sc_t[14] + omw * sc_u[14]

                cp1_dur = d1_lo if d1_lo == d1_hi else _fast_pert(rng, d1_lo, d1_hi)
                cp2_dur = d2_lo if d2_lo == d2_hi else _fast_pert(rng, d2_lo, d2_hi, d2_m)
                fi1 = f1_lo if f1_lo == f1_hi else _fast_pert(rng, f1_lo, f1_hi)
                fi2 = f2_lo if f2_lo == f2_hi else _fast_pert(rng, f2_lo, f2_hi)
                fi3 = f3_lo if f3_lo == f3_hi else _fast_pert(rng, f3_lo, f3_hi)
                p_ev = ev_lo if ev_lo == ev_hi else _fast_pert(rng, ev_lo, ev_hi)
                p_lo = lo_lo if lo_lo == lo_hi else _fast_pert(rng, lo_lo, lo_hi)

                t1 = min(L, t0 + cp1_dur)
                t2 = min(L, t0 + cp1_dur + cp2_dur)
                cond_busy_until[(ci, cond_idx)] = t0 + cp1_dur + cp2_dur

                if t1 > t0 and fi1 > 0.0:
                    crew_intervals[ci].append((t0, t1, fi1))
                if t2 > t1 and fi2 > 0.0:
                    crew_intervals[ci].append((t1, t2, fi2))
                if L > t2 and fi3 > 0.0:
                    crew_intervals[ci].append((t2, L, fi3))

                # Expected per-condition QAMTL attribution
                cond_qtl = (t1 - t0) * fi1 + max(0.0, t2 - t1) * fi2 + max(0.0, L - t2) * fi3
                cond_qtl_sum[cond_idx] += cond_qtl

                # Track IMPACT-119 18-domain HSTC mean impaired task-hours across mission
                if dataset_mode == "impact119":
                    sname_119 = ("tbc" if is_bc else "twc") if w >= 0.5 else ("utbc" if is_bc else "utwc")
                    hm_sc = cond_hstc[cond_idx][sname_119]
                    if t2 > t1:
                        dt2 = t2 - t1
                        for dom, frac in hm_sc["p2"].items():
                            hstc_accum[dom] += dt2 * frac
                    if L > t2:
                        dt3 = L - t2
                        for dom, frac in hm_sc["p3"].items():
                            hstc_accum[dom] += dt3 * frac

                # Sample EVAC and LOCL end states
                if cfg.evac_locl_exclusivity == "independent":
                    ev_hit = rng.random() < p_ev if p_ev > 0.0 else False
                    lo_hit = rng.random() < p_lo if p_lo > 0.0 else False
                elif cfg.evac_locl_exclusivity == "locl_subsets_evac":
                    u = rng.random()
                    p_max = max(p_ev, p_lo)
                    ev_hit = u < p_max if p_max > 0.0 else False
                    lo_hit = u < p_lo if p_lo > 0.0 else False
                else:
                    lo_hit = rng.random() < p_lo if p_lo > 0.0 else False
                    ev_hit = False if lo_hit else (rng.random() < p_ev if p_ev > 0.0 else False)

                if ev_hit or lo_hit:
                    if cfg.evac_onset_timing == "end_cp2":
                        t_cut = t2
                    elif cfg.evac_onset_timing == "end_cp1":
                        t_cut = t1
                    else:
                        t_cut = t0
                    if L > t_cut:
                        crew_intervals[ci].append((t_cut, L, 1.0))
                    if t_cut < crew_cutoff[ci]:
                        crew_cutoff[ci] = t_cut

                    cat_name = cat_list[cond_idx]
                    if ev_hit:
                        trial_evac = True
                        cond_evac_cnt[cond_idx] += 1
                        if cat_name == "Environmental":
                            cat_evac_env = True
                        elif cat_name == "Injury/Trauma":
                            cat_evac_inj = True
                        elif cat_name == "Medical":
                            cat_evac_med = True
                    if lo_hit:
                        trial_locl = True
                        cond_locl_cnt[cond_idx] += 1
                        if cat_name == "Environmental":
                            cat_locl_env = True
                        elif cat_name == "Injury/Trauma":
                            cat_locl_inj = True
                        elif cat_name == "Medical":
                            cat_locl_med = True

            if resupply_active and resupply_hrs is not None:
                if trial_cycle_peak is not None and cycle_net is not None:
                    np.maximum(trial_cycle_peak, cycle_net, out=trial_cycle_peak)
                    if res_cycle_peak_trials is not None:
                        res_cycle_peak_trials[t_idx, :] = trial_cycle_peak
                last_cycle = int(max(0.0, L - 1e-9) // resupply_hrs)
                if res_restocked_sum is not None and last_cycle > cur_cycle:
                    if kit_rem is not None:
                        used_cons = np.where(res_consumable, np.maximum(0.0, kit_init - kit_rem), 0.0)
                        res_restocked_sum += used_cons
                    elif is_fully_treated_mode and cycle_net is not None:
                        used_cons = np.where(res_consumable, cycle_net, 0.0)
                        res_restocked_sum += used_cons

            # Aggregate trial outcomes
            for cond_idx in cond_seen_trial:
                cond_trials_gt0[cond_idx] += 1

            total_qtl = 0.0
            for ci in range(C):
                if crew_intervals[ci]:
                    total_qtl += _compute_crew_qtl(crew_intervals[ci], L)

            tme_trials[t_idx] = float(trial_tme)
            chi_trials[t_idx] = 100.0 * (1.0 - total_qtl / (L * C))
            evac_trials[t_idx] = 1.0 if trial_evac else 0.0
            locl_trials[t_idx] = 1.0 if trial_locl else 0.0
            if cat_evac_env:
                env_evac_trials[t_idx] = 1.0
            if cat_locl_env:
                env_locl_trials[t_idx] = 1.0
            if cat_evac_inj:
                inj_evac_trials[t_idx] = 1.0
            if cat_locl_inj:
                inj_locl_trials[t_idx] = 1.0
            if cat_evac_med:
                med_evac_trials[t_idx] = 1.0
            if cat_locl_med:
                med_locl_trials[t_idx] = 1.0

        completed_trials += cur_b

        # NASA Convergence check over rolling 1,000-trial batches
        if cfg.use_adaptive_convergence and completed_trials >= cfg.convergence_min_trials:
            sd_chi = float(np.std(chi_trials[:completed_trials], ddof=1))
            sd_ev = float(np.std(evac_trials[:completed_trials], ddof=1))
            sd_lo = float(np.std(locl_trials[:completed_trials], ddof=1))
            sd_history.append((sd_chi, sd_ev, sd_lo))
            if len(sd_history) >= 3:
                prev2 = sd_history[-3]
                prev1 = sd_history[-2]
                cur = sd_history[-1]
                diffs = []
                for p2, p1, c_v in ((prev2[0], prev1[0], cur[0]), (prev2[1], prev1[1], cur[1]), (prev2[2], prev1[2], cur[2])):
                    if p1 > 1e-9:
                        diffs.append(abs(c_v - p1) / p1)
                        diffs.append(abs(p1 - p2) / max(p2, 1e-9))
                if diffs and max(diffs) <= cfg.convergence_tol:
                    converged = True
                    break

    n_run = completed_trials
    tme_slice = tme_trials[:n_run]
    chi_slice = chi_trials[:n_run]
    evac_slice = evac_trials[:n_run]
    locl_slice = locl_trials[:n_run]

    # Per-condition summary
    per_cond: dict[str, dict[str, Any]] = {}
    for idx, c in enumerate(active_conditions):
        cid = c["condition_id"]
        per_cond[cid] = {
            "title": c["title"],
            "category": cat_list[idx],
            "p_ge_1": float(cond_trials_gt0[idx] / n_run),
            "mean_occurrences": float(cond_occ_total[idx] / n_run),
            "mean_qamtl_hrs": float(cond_qtl_sum[idx] / n_run),
            "evac_prob_contribution": float(cond_evac_cnt[idx] / n_run),
            "locl_prob_contribution": float(cond_locl_cnt[idx] / n_run),
            "evac_count": int(cond_evac_cnt[idx]),
            "locl_count": int(cond_locl_cnt[idx]),
        }

    # Per-resource utilization & demand quantiles
    per_res: dict[str, dict[str, Any]] = {}
    resupply_summary: dict[str, Any] | None = None
    if N_res > 0 and res_uses_trials is not None and res_net_trials is not None:
        uses_sl = res_uses_trials[:n_run]
        net_sl = res_net_trials[:n_run]
        cyc_sl = res_cycle_peak_trials[:n_run] if res_cycle_peak_trials is not None else None
        dep_sl = res_depleted_trials[:n_run] if res_depleted_trials is not None else None
        for ridx, rid in enumerate(res_ids):
            col_net = net_sl[:, ridx]
            col_use = uses_sl[:, ridx]
            if float(np.max(col_use)) <= 0.0 and float(kit_init[ridx]) <= 0.0:
                continue
            rmeta = res_catalog[rid]
            init_q = float(kit_init[ridx])
            is_cons = bool(rmeta["consumable"])
            q_arr = cyc_sl[:, ridx] if (resupply_active and cyc_sl is not None and is_cons) else col_net
            if resupply_active and is_cons:
                if need_kit_state and dep_sl is not None:
                    depletion_prob = float(np.mean(dep_sl[:, ridx]))
                else:
                    depletion_prob = float(np.mean(q_arr > init_q))
            elif is_cons:
                depletion_prob = float(np.mean(col_net > init_q))
            else:
                depletion_prob = float(np.mean(col_use > 0) if init_q <= 0 else 0.0)
            p50, p90, p95, p99 = np.percentile(q_arr, [50, 90, 95, 99])
            entry_res: dict[str, Any] = {
                "canonical_name": rmeta["canonical_name"],
                "consumable": is_cons,
                "kit_start_qty": init_q,
                "mean_uses": float(np.mean(col_use)),
                "mean_qty": float(np.mean(q_arr)),
                "p50": float(p50),
                "p90": float(p90),
                "p95": float(p95),
                "p99": float(p99),
                "max_qty": float(np.max(q_arr)),
                "depletion_prob": depletion_prob,
            }
            if resupply_active:
                entry_res["mean_mission_total_qty"] = float(np.mean(col_net))
                entry_res["mean_restocked_qty"] = float(res_restocked_sum[ridx] / n_run) if (res_restocked_sum is not None and is_cons) else 0.0
            per_res[rid] = entry_res

    if resupply_active and resupply_days is not None:
        cycles = int(math.ceil(mission.duration_days / float(resupply_days)))
        restock_items: list[dict[str, Any]] = []
        total_restock_mass_g = 0.0
        for ridx, rid in enumerate(res_ids):
            if not res_consumable[ridx]:
                continue
            mean_rq = float(res_restocked_sum[ridx] / n_run) if res_restocked_sum is not None else 0.0
            if mean_rq > 1e-6:
                rmeta = res_catalog[rid]
                rmass = mean_rq * float(rmeta.get("unit_mass_g", 10.0))
                total_restock_mass_g += rmass
                restock_items.append({
                    "resource_id": rid,
                    "canonical_name": rmeta["canonical_name"],
                    "mean_restocked_qty": round(mean_rq, 3),
                    "mean_restocked_mass_g": round(rmass, 2),
                })
        restock_items.sort(key=lambda x: (-x["mean_restocked_mass_g"], -x["mean_restocked_qty"]))
        resupply_summary = {
            "resupply_interval_days": float(resupply_days),
            "resupply_cycles": cycles,
            "restock_events": max(0, cycles - 1),
            "mean_total_restocked_mass_kg": round(total_restock_mass_g / 1000.0, 3),
            "top_restocked_items": restock_items[:10],
        }

    hstc_out = {}
    if dataset_mode == "impact119":
        denom = float(n_run * L * C)
        hstc_out = {d: 100.0 * (hstc_accum[d] / denom) for d in hstc_domain_names}

    pevac_val = float(np.mean(evac_slice))
    plocl_val = float(np.mean(locl_slice))
    pevac_ci = compute_bootstrap_ci95(rng, evac_slice, cfg.bootstrap_resamples)
    plocl_ci = compute_bootstrap_ci95(rng, locl_slice, cfg.bootstrap_resamples)

    runtime_sec = time.perf_counter() - t_start
    return SimulationResult(
        mission_name=mission.name,
        dataset_mode=dataset_mode,
        treatment_mode=mission.treatment_mode,
        n_trials=n_run,
        converged=converged or (not cfg.use_adaptive_convergence),
        runtime_sec=runtime_sec,
        seed=seed,
        tme_mean=float(np.mean(tme_slice)),
        tme_sd=float(np.std(tme_slice, ddof=1)),
        tme_ci95=compute_empirical_ci95(tme_slice),
        chi_mean=float(np.mean(chi_slice)),
        chi_sd=float(np.std(chi_slice, ddof=1)),
        chi_ci95=compute_empirical_ci95(chi_slice),
        pevac=pevac_val,
        pevac_ci95=pevac_ci,
        plocl=plocl_val,
        plocl_ci95=plocl_ci,
        prtdc=pevac_val if dataset_mode == "impact119" else None,
        prtdc_ci95=pevac_ci if dataset_mode == "impact119" else None,
        hstc_impairment=hstc_out,
        environmental_subtotals={
            "pevac": float(np.mean(env_evac_trials[:n_run])),
            "plocl": float(np.mean(env_locl_trials[:n_run])),
        },
        non_environmental_subtotals={
            "injury_pevac": float(np.mean(inj_evac_trials[:n_run])),
            "injury_plocl": float(np.mean(inj_locl_trials[:n_run])),
            "medical_pevac": float(np.mean(med_evac_trials[:n_run])),
            "medical_plocl": float(np.mean(med_locl_trials[:n_run])),
            "combined_pevac": float(np.mean((inj_evac_trials[:n_run] > 0) | (med_evac_trials[:n_run] > 0))),
            "combined_plocl": float(np.mean((inj_locl_trials[:n_run] > 0) | (med_locl_trials[:n_run] > 0))),
        },
        per_condition_stats=per_cond,
        per_resource_stats=per_res,
        resupply_summary=resupply_summary,
        config_snapshot=cfg.to_dict(),
    )
