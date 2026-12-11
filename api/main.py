"""FastAPI backend service for Open-IMM Public Webapp."""

from __future__ import annotations

import asyncio
import csv
import io
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    ComorbidityMarginalRequest,
    CrewMemberSchema,
    KitCsvParseRequest,
    KitExportRequest,
    KitMetricsRequest,
    KitOptimizeRequest,
    KitSizeRequest,
    LiveValidationRequest,
    MissionRequest,
    SimulateRequest,
)
from imm_engine.comorbidity import run_comorbidity_marginal_analysis
from imm_engine.config import EngineCalibrationConfig
from imm_engine.models import CrewMember, IncidenceOverride, MissionProfile
from imm_engine.optimizer import (
    AVG_DAYS_PER_MONTH,
    evaluate_kit_metrics,
    get_mission_presets,
    get_preset_kits,
    optimize_kit_greedy,
    parse_custom_kit_csv,
    size_kit_by_demand,
)
from imm_engine.simulator import load_dataset, normalize_kit_dict, run_simulation

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_PATH = ROOT_DIR / "reports" / "validation_results.json"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(
    title="Open-IMM API",
    version="0.1.0",
    description="Open-access reverse-engineered NASA Integrated Medical Model (IMM v4.1 & IMPACT-119) for commercial spaceflight.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _to_mission_profile(m: MissionRequest) -> MissionProfile:
    crew_objs: list[CrewMember] = []
    for c in m.crew:
        ov_map: dict[str, IncidenceOverride] = {}
        for cid, ov in c.condition_overrides.items():
            ov_map[cid] = IncidenceOverride(
                relative_risk=ov.relative_risk,
                override_type=ov.override_type,
                override_dist=ov.override_dist,
                mean=ov.mean,
                sd=ov.sd,
                events=ov.events,
                exposure=ov.exposure,
                source_note=ov.source_note,
            )
        crew_objs.append(
            CrewMember(
                id=c.id,
                sex=c.sex,
                cac=c.cac,
                crowns=c.crowns,
                contacts=c.contacts,
                prior_abdominal_surgery=c.prior_abdominal_surgery,
                num_evas=c.num_evas,
                comorbidities=list(c.comorbidities),
                condition_overrides=ov_map,
            )
        )
    return MissionProfile(
        name=m.name,
        duration_days=float(m.duration_days),
        crew=crew_objs,
        orbit_regime=m.orbit_regime,
        treatment_mode=m.treatment_mode,
        custom_kit=m.custom_kit,
        excluded_condition_ids=set(m.excluded_condition_ids),
        dataset_mode=m.dataset_mode,
        resupply_interval_days=m.resupply_interval_days,
        lunar_dust_mitigation=m.lunar_dust_mitigation,
        eva_dcs_risk_multiplier=float(m.eva_dcs_risk_multiplier),
    )


def _active_kit_for_mission(m: MissionProfile) -> dict[str, float]:
    if m.treatment_mode == "untreated":
        return {}
    res_cat = load_dataset("resources")["resources"]
    if m.treatment_mode == "custom_kit":
        return normalize_kit_dict(m.custom_kit or {}, res_cat)
    return {rid: float(meta["iss_qty_available"]) for rid, meta in res_cat.items() if float(meta["iss_qty_available"]) > 0}


def _imm100_baseline_info(c: dict[str, Any]) -> tuple[float, str]:
    inc = c["incidence"]
    st = inc["strata"].get("default") or next(iter(inc["strata"].values()), {})
    idist = inc["incidence_dist"]
    if "fixed_value" in st:
        bm = float(st["fixed_value"])
    elif "mean" in st:
        bm = float(st["mean"])
    elif "a_post" in st and "b_post" in st:
        a, b = float(st["a_post"]), float(st["b_post"])
        bm = a / max(b, 1e-12) if idist == "gamma" else a / max(a + b, 1e-12)
    elif "person_years" in st:
        bm = (float(st["events"]) + 0.5) / (float(st["person_years"]) + 0.5)
    elif "persons_at_risk" in st:
        bm = (float(st["events"]) + 0.5) / (float(st["persons_at_risk"]) + 1.0)
    else:
        bm = 0.0
    trig = inc.get("special_trigger")
    unit = "/EVA" if trig == "eva" else ("/mission" if inc["incidence_type"] == "proportion" else "/PY")
    return round(bm, 6), unit


def _impact119_baseline_info(c: dict[str, Any]) -> tuple[float, str]:
    blocks = c["incidence"]["blocks"]
    b = next((bk for bk in blocks if bk.get("incidence_type") != "Environmental"), blocks[0])
    bm = float(b.get("mean") or 0.0)
    seg = b.get("segment", "")
    if b.get("incidence_type") == "EVA" or "EVA" in seg:
        unit = "/EVA"
    elif b.get("occurrence_dist") == "binomial":
        unit = "/mission"
    else:
        unit = "/PY"
    return round(bm, 6), unit


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": "0.1.0",
        "datasets": ["imm100", "impact119", "formulary_2023"],
        "frontend_built": (FRONTEND_DIST / "index.html").exists(),
    }


@app.get("/api/catalog")
async def get_catalog() -> dict[str, Any]:
    imm100_raw = load_dataset("imm100")
    imp119_raw = load_dataset("impact119")
    res_raw = load_dataset("resources")
    comorb_raw = load_dataset("comorbidities")
    f23_raw = load_dataset("formulary_2023")

    imm100_list = []
    for c in imm100_raw["conditions"]:
        bm, unit = _imm100_baseline_info(c)
        imm100_list.append({
            "condition_id": c["condition_id"],
            "title": c["title"],
            "category": c["category"],
            "incidence_type": c["incidence"]["incidence_type"],
            "incidence_dist": c["incidence"]["incidence_dist"],
            "baseline_mean": bm,
            "incidence_unit": unit,
            "bc_prob_range": c["bc_prob_range"],
            "essential_resource_count": sum(1 for r in c.get("resources", []) if r.get("essential")),
        })

    imp119_list = []
    for c in imp119_raw["conditions"]:
        bm, unit = _impact119_baseline_info(c)
        imp119_list.append({
            "condition_id": c["condition_id"],
            "title": c["title"],
            "segment": c["incidence"]["blocks"][0].get("segment", ""),
            "imm100_crosswalk": c.get("imm100_crosswalk"),
            "incidence_blocks": len(c["incidence"]["blocks"]),
            "baseline_mean": bm,
            "incidence_unit": unit,
            "bc_prob_range": c["bc_prob_range"],
            "essential_resource_count": sum(1 for r in c.get("resources", []) if r.get("essential")),
            "resource_mapping_provenance": c.get("resource_mapping_provenance"),
            "diaz_2023_pack_notes": c.get("diaz_2023_pack_notes", []),
        })

    return {
        "mission_presets": get_mission_presets(),
        "kit_presets": get_preset_kits(),
        "comorbidities": comorb_raw,
        "resources": res_raw,
        "formulary_2023": f23_raw,
        "conditions_imm100": imm100_list,
        "conditions_impact119": imp119_list,
    }


@app.get("/api/validation")
async def get_validation() -> dict[str, Any]:
    if not REPORTS_PATH.exists():
        raise HTTPException(status_code=404, detail="validation_results.json not found.")
    raw = json.loads(REPORTS_PATH.read_text())
    st_a = raw.get("stage_a_s403_single_condition", {})
    st_b = raw.get("stage_b_calibration_sweep", {})
    st_c = raw.get("stage_c_validation", {})

    def _rel_pct(sim_v: float | None, nasa_v: float | None) -> float | None:
        if sim_v is None or nasa_v is None or abs(nasa_v) < 1e-12:
            return None
        return round(100.0 * (sim_v - nasa_v) / nasa_v, 2)

    parity_rows: list[dict[str, Any]] = []

    # 1. Artemis IV 32-day (Cislunar / Lunar DRM)
    a4 = st_c.get("artemis_iv_32day", {})
    for sc_key, sc_label in (("fully_treated", "Fully Treated"), ("medcap", "MedCap (ISS Kit)")):
        node = a4.get(sc_key)
        if not node or "nasa" not in node:
            continue
        sm = node["sim"]
        ns = node["nasa"]
        ns_ev = ns["evac_locl"]
        parity_rows.append({
            "id": f"artemis_iv_{sc_key}",
            "suite": "Artemis IV 32-Day Cislunar",
            "service_request": "S-20221028-451",
            "scenario": sc_label,
            "orbit_group": "lunar_cislunar",
            "n_trials": node.get("n_trials", 50000),
            "nasa_tme": ns["tme"]["mean"],
            "sim_tme": sm["tme"]["mean"],
            "nasa_chi": ns["chi"]["mean"],
            "sim_chi": sm["chi"]["mean"],
            "nasa_pevac": ns_ev["pevac"],
            "nasa_pevac_ci95": ns_ev.get("evac_ci95"),
            "sim_pevac": sm["pevac"],
            "sim_pevac_ci95": sm.get("evac_ci95"),
            "nasa_plocl": ns_ev["plocl"],
            "nasa_plocl_ci95": ns_ev.get("locl_ci95"),
            "sim_plocl": sm["plocl"],
            "sim_plocl_ci95": sm.get("locl_ci95"),
            "pevac_rel_diff_pct": _rel_pct(sm["pevac"], ns_ev["pevac"]),
            "chi_diff_pp": round(sm["chi"]["mean"] - ns["chi"]["mean"], 2),
            "tme_rel_diff_pct": _rel_pct(sm["tme"]["mean"], ns["tme"]["mean"]),
            "notes": "Exact TME & CHI parity on FT; NASA MedCap reflects capsule-specific item exclusions." if sc_key == "medcap" else "Post-2020 Artemis IV benchmark.",
        })

    # 2. ISS IMM PRA 2021 (S-20200330-426 LEO)
    iss21 = st_c.get("iss_imm_pra_2021", {})
    iss_nasa_all = iss21.get("nasa_S426_outcomes", {}).get("All Conditions", {})
    iss_ft = iss21.get("fully_treated", {})
    if iss_nasa_all and iss_ft:
        parity_rows.append({
            "id": "iss_pra_2021_ft",
            "suite": "ISS PRA 2021 (180-Day 6-Crew)",
            "service_request": "S-20200330-426",
            "scenario": "Fully Treated",
            "orbit_group": "leo",
            "n_trials": iss21.get("n_trials", 50000),
            "nasa_tme": None,
            "sim_tme": iss_ft.get("tme_mean"),
            "nasa_chi": None,
            "sim_chi": iss_ft.get("chi_mean"),
            "nasa_pevac": iss_nasa_all.get("pevac"),
            "nasa_pevac_ci95": iss_nasa_all.get("evac_ci95"),
            "sim_pevac": iss_ft.get("pevac"),
            "sim_pevac_ci95": iss_ft.get("evac_ci95"),
            "nasa_plocl": iss_nasa_all.get("plocl"),
            "nasa_plocl_ci95": iss_nasa_all.get("locl_ci95"),
            "sim_plocl": iss_ft.get("plocl"),
            "sim_plocl_ci95": iss_ft.get("locl_ci95"),
            "pevac_rel_diff_pct": _rel_pct(iss_ft.get("pevac"), iss_nasa_all.get("pevac")),
            "chi_diff_pp": None,
            "tme_rel_diff_pct": None,
            "notes": "Within NASA 95% CI on EVAC (+0.37%) and LOCL (-7.35%); #1 Nephrolithiasis & #2 Sepsis match.",
        })

    # 3. Orion Medical Kit Validation & Contents Studies
    orion_runs = st_c.get("orion_medkit_benchmarks", {}).get("runs", {})
    orion_meta = [
        ("S417_46_63lb_29755cc", "Orion Kit Validation (21-Day 46.63 lb)", "S-20190904-417", "Requestor 46.63 lb / 29,755 cc", "Captures urinary retention (#1) & eye chemical burn (#2) spikes within 3.4%."),
        ("S406_20lb_13721cc", "Orion Kit Contents (21-Day 20 lb Vol)", "S-20180815-406", "Optimized 20 lb / 13,721 cc", "CHI -0.08 pp; +0.003 EVAC delta driven by 2020 vs 2018 Shingles RWS update."),
        ("S406_20lb_inf_vol", "Orion Kit Contents (21-Day 20 lb Inf)", "S-20180815-406", "Optimized 20 lb / Inf Vol", "Pre-2020 RWS baseline vs 2020 frozen public CliFFs."),
        ("S411_10_5d_20lb", "Orion Short DRM (10.5-Day 20 lb)", "S-20190515-411", "Optimized 20 lb / 13,721 cc", "CHI +0.08 pp parity vs 2019 Service Request."),
    ]
    for rkey, rsuite, rsr, rscen, rnote in orion_meta:
        rn = orion_runs.get(rkey)
        if not rn:
            continue
        sm = rn["sim"]
        ns = rn["nasa"]
        parity_rows.append({
            "id": f"orion_{rkey}",
            "suite": rsuite,
            "service_request": rsr,
            "scenario": rscen,
            "orbit_group": "lunar_cislunar",
            "n_trials": rn.get("n_trials", 50000),
            "nasa_tme": ns["tme"]["mean"],
            "sim_tme": sm["tme"],
            "nasa_chi": ns["chi"]["mean"],
            "sim_chi": sm["chi"],
            "nasa_pevac": ns["pevac"],
            "nasa_pevac_ci95": ns.get("evac_ci95"),
            "sim_pevac": sm["pevac"],
            "sim_pevac_ci95": sm.get("evac_ci95"),
            "nasa_plocl": ns["plocl"],
            "nasa_plocl_ci95": ns.get("locl_ci95"),
            "sim_plocl": sm["plocl"],
            "sim_plocl_ci95": sm.get("locl_ci95"),
            "pevac_rel_diff_pct": _rel_pct(sm["pevac"], ns["pevac"]),
            "chi_diff_pp": round(sm["chi"] - ns["chi"]["mean"], 2),
            "tme_rel_diff_pct": _rel_pct(sm["tme"], ns["tme"]["mean"]),
            "notes": rnote,
        })

    # 4. Medical Risk Based on Mission Duration (14d-180d active LEO/Cislunar, 365d+ archived Mars)
    medrisk = st_c.get("medical_risk_mission_duration", {})
    for drm_name, drm_v in medrisk.items():
        orb_raw = str(drm_v.get("orbit_regime", "leo")).lower()
        orb_grp = "mars_archive" if "mars" in orb_raw else ("lunar_cislunar" if "cis" in orb_raw or "lunar" in orb_raw else "leo")
        for sc_name in ("Treated", "MedCap", "Untreated"):
            sc_node = drm_v.get("scenarios", {}).get(sc_name)
            if not sc_node:
                continue
            sm = sc_node["sim"]
            ns = sc_node["nasa"]
            parity_rows.append({
                "id": f"medrisk_{drm_name.split()[0]}_{sc_name.lower()}",
                "suite": f"MedRisk {drm_name}",
                "service_request": "Flight Surgeons DRM Matrix",
                "scenario": sc_name,
                "orbit_group": orb_grp,
                "n_trials": drm_v.get("n_trials", 50000),
                "nasa_tme": ns.get("tme"),
                "sim_tme": sm.get("tme"),
                "nasa_chi": ns.get("chi"),
                "sim_chi": sm.get("chi"),
                "nasa_pevac": ns.get("pevac"),
                "nasa_pevac_ci95": None,
                "sim_pevac": sm.get("pevac"),
                "sim_pevac_ci95": None,
                "nasa_plocl": ns.get("plocl"),
                "nasa_plocl_ci95": None,
                "sim_plocl": sm.get("plocl"),
                "sim_plocl_ci95": None,
                "pevac_rel_diff_pct": _rel_pct(sm.get("pevac"), ns.get("pevac")),
                "chi_diff_pp": round(sm["chi"] - ns["chi"], 2) if (sm.get("chi") is not None and ns.get("chi") is not None) else None,
                "tme_rel_diff_pct": _rel_pct(sm.get("tme"), ns.get("tme")),
                "notes": "Mars long-duration validation archive" if orb_grp == "mars_archive" else "Pre-2020 baseline vs post-2020 frozen public CliFFs.",
            })

    # ISS PRA 2021 category parity
    iss_cats = []
    if iss21:
        ns_cats = iss21.get("nasa_S426_outcomes", {})
        env_s = iss_ft.get("environmental_subtotals", {})
        non_env = iss_ft.get("non_environmental_subtotals", {})
        cat_pairs = [
            ("All Conditions", iss_ft.get("pevac"), iss_ft.get("plocl")),
            ("Medical", non_env.get("medical_pevac"), non_env.get("medical_plocl")),
            ("Injury/Trauma", non_env.get("injury_pevac"), non_env.get("injury_plocl")),
            ("Environmental", env_s.get("pevac"), env_s.get("plocl")),
        ]
        for cname, s_ev, s_lo in cat_pairs:
            n_cat = ns_cats.get(cname, {})
            if n_cat:
                iss_cats.append({
                    "category": cname,
                    "nasa_pevac": n_cat.get("pevac"),
                    "nasa_pevac_ci95": n_cat.get("evac_ci95"),
                    "sim_pevac": s_ev,
                    "nasa_plocl": n_cat.get("plocl"),
                    "nasa_plocl_ci95": n_cat.get("locl_ci95"),
                    "sim_plocl": s_lo,
                })

    holdout_path = REPORTS_PATH.parent / "holdout_validation_results.json"
    blind_holdout = json.loads(holdout_path.read_text(encoding="utf-8")) if holdout_path.exists() else None

    return {
        "parity_rows": parity_rows,
        "iss_pra_2021_categories": iss_cats,
        "iss_pra_2021_top_evac": iss_ft.get("top_evac_drivers", []),
        "iss_pra_2021_top_locl": iss_ft.get("top_locl_drivers", []),
        "stage_a_s403": {
            k: {sk: sv for sk, sv in v.items() if sk != "top_15_discrepancies"}
            for k, v in st_a.items()
        },
        "stage_a_top_shifts": {
            k: v.get("top_15_discrepancies", [])[:8] for k, v in st_a.items()
        },
        "stage_b_sweep": sorted(st_b.get("sweep_results", []), key=lambda x: x["composite_score"]),
        "impact119_dual_mode": st_c.get("impact119_dual_mode", {}),
        "orion_kit_mapping_audits": st_c.get("orion_medkit_benchmarks", {}).get("kit_mapping_audits", {}),
        "blind_holdout": blind_holdout,
        "known_residuals": [
            "Public NASA Legacy CliFF PDFs were locked in Apr–May 2020 after RWS updates (reducing VIIP WC EVAC and removing Feb 2020 eye anti-fog surfactant chemical burns), accounting for pre-2020 shift deltas on S-403, S-406, S-387, and S-395.",
            "Post-2020 benchmarks (ISS PRA 2021 EVAC +0.37% within 95% CI, Artemis IV FT TME -0.09%) and unseen Post-2019 Blind Hold-Outs (NESC 4/12-crew S-447, 2024 Lunar S-412, Cis-Lunar Docked S-408: TME r=0.99999, CHI MAE=0.32 pp, EVAC r=0.9993) generalize cleanly out-of-sample.",
            "NASA's Artemis IV 32-day MedCap run (0.00785 EVAC) omitted certain capsule-specific supplies not individually enumerated in the summary PDF; when explicit Orion kit manifests are provided, Open-IMM tracks MedCap degradation quantitatively.",
            "IMPACT-119 public NASA release includes Untreated and Fully Treated timelines across 118 conditions & 18 HSTC domains without per-condition resource tables (Open-IMM adds a 199-resource crosswalk for MedCap modeling).",
        ],
    }


@app.post("/api/validation/live-check")
async def run_live_validation_check(req: LiveValidationRequest) -> dict[str, Any]:
    bm = load_dataset("benchmarks")
    cfg = EngineCalibrationConfig(random_seed=req.seed, use_adaptive_convergence=False, bootstrap_resamples=200)
    ov_params: dict[str, Any] | None = None

    if req.benchmark_id in {"artemis_iv_ft", "artemis_iv_mc"}:
        a4 = bm["artemis_iv_32day"]
        crew = [CrewMember(**c) for c in a4["crew"]]
        tmode = "fully_treated" if req.benchmark_id == "artemis_iv_ft" else "medcap"
        bkey = "Fully Treated" if req.benchmark_id == "artemis_iv_ft" else "MedCap"
        mission = MissionProfile(f"Artemis IV 32d ({bkey})", a4["duration_days"], crew, a4["orbit_regime"], tmode)
        nasa_ref = {
            "suite": f"Artemis IV 32-Day ({bkey})",
            "service_request": "S-20221028-451",
            "tme": a4["tme"][bkey]["mean"],
            "chi": a4["chi"][bkey]["mean"],
            "pevac": a4["evac_locl"][bkey]["pevac"],
            "pevac_ci95": a4["evac_locl"][bkey]["evac_ci95"],
            "plocl": a4["evac_locl"][bkey]["plocl"],
            "plocl_ci95": a4["evac_locl"][bkey]["locl_ci95"],
        }
    elif req.benchmark_id == "iss_pra_2021_ft":
        iss = bm["iss_imm_pra_2021"]["S-20200330-426"]
        crew = [CrewMember(**c) for c in iss["crew"]]
        mission = MissionProfile("ISS PRA 2021 180d FT", 180.0, crew, "leo", "fully_treated")
        ns_all = iss["outcomes"]["All Conditions"]
        nasa_ref = {
            "suite": "ISS PRA 2021 (180-Day 6-Crew FT)",
            "service_request": "S-20200330-426",
            "tme": None,
            "chi": None,
            "pevac": ns_all["pevac"],
            "pevac_ci95": ns_all["evac_ci95"],
            "plocl": ns_all["plocl"],
            "plocl_ci95": ns_all["locl_ci95"],
        }
    elif req.benchmark_id == "orion_s417":
        o417 = bm["orion_medkit_benchmarks"]["S-20190904-417_orion_kit_validation"]
        crew = [CrewMember(**c) for c in o417["crew"]]
        ov_params = {k: dict(v) for k, v in o417.get("node3_fire_rates", {}).items()}
        if o417.get("depression_bc_only"):
            ov_params["depression"] = {"bc_only": True}
        mission = MissionProfile(
            "Orion S-417 (46.63 lb)",
            o417["duration_days"],
            crew,
            o417["orbit_regime"],
            "custom_kit",
            custom_kit=o417["kit_46_63lb_29755cc"],
            excluded_condition_ids=set(o417.get("excluded_conditions", [])),
        )
        ns = o417["outcomes"]["46_63lb_29755cc"]
        nasa_ref = {
            "suite": "Orion Kit Validation (46.63 lb, 21-Day)",
            "service_request": "S-20190904-417",
            "tme": ns["tme"]["mean"],
            "chi": ns["chi"]["mean"],
            "pevac": ns["pevac"],
            "pevac_ci95": ns["evac_ci95"],
            "plocl": ns["plocl"],
            "plocl_ci95": ns["locl_ci95"],
        }
    else:
        o406 = bm["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]
        crew = [CrewMember(**c) for c in o406["crew"]]
        ov_params = {k: dict(v) for k, v in o406.get("node3_fire_rates", {}).items()}
        if o406.get("depression_bc_only"):
            ov_params["depression"] = {"bc_only": True}
        mission = MissionProfile(
            "Orion S-406 (20 lb / 13721cc)",
            o406["duration_days"],
            crew,
            o406["orbit_regime"],
            "custom_kit",
            custom_kit=o406["kit_20lb_13721cc"],
            excluded_condition_ids=set(o406.get("excluded_conditions", [])),
        )
        ns = o406["outcomes"]["20lb_13721cc"]
        nasa_ref = {
            "suite": "Orion Kit Contents (20 lb / 13,721 cc, 21-Day)",
            "service_request": "S-20180815-406",
            "tme": ns["tme"]["mean"],
            "chi": ns["chi"]["mean"],
            "pevac": ns["pevac"],
            "pevac_ci95": ns["evac_ci95"],
            "plocl": ns["plocl"],
            "plocl_ci95": ns["locl_ci95"],
        }

    res = await asyncio.to_thread(
        run_simulation,
        mission,
        req.n_trials,
        cfg,
        ov_params,
        False,
    )
    return {
        "benchmark_id": req.benchmark_id,
        "n_trials": res.n_trials,
        "nasa_ref": nasa_ref,
        "live_sim": {
            "tme_mean": round(res.tme_mean, 2),
            "tme_ci95": [round(x, 2) for x in res.tme_ci95],
            "chi_mean": round(res.chi_mean, 2),
            "chi_ci95": [round(x, 2) for x in res.chi_ci95],
            "pevac": round(res.pevac, 5),
            "pevac_ci95": [round(x, 5) for x in res.pevac_ci95],
            "plocl": round(res.plocl, 5),
            "plocl_ci95": [round(x, 5) for x in res.plocl_ci95],
            "runtime_sec": round(res.runtime_sec, 2),
        },
    }


@app.post("/api/simulate")
async def simulate(req: SimulateRequest) -> dict[str, Any]:
    mission = _to_mission_profile(req.mission)
    cfg = EngineCalibrationConfig(
        random_seed=req.seed,
        use_adaptive_convergence=False,
        bootstrap_resamples=200,
    )

    def _work() -> dict[str, Any]:
        res = run_simulation(mission, n_trials=req.n_trials, config=cfg, track_resource_quantiles=True)
        payload = res.to_dict()
        # Sort top conditions & resources cleanly for fast frontend visualization
        cond_list = sorted(
            [
                {"condition_id": cid, **vals}
                for cid, vals in res.per_condition_stats.items()
                if vals["mean_occurrences"] > 0 or vals["evac_prob_contribution"] > 0 or vals["mean_qamtl_hrs"] > 0
            ],
            key=lambda x: (-x["evac_prob_contribution"], -x["mean_qamtl_hrs"], -x["mean_occurrences"]),
        )
        res_list = sorted(
            [
                {"resource_id": rid, **vals}
                for rid, vals in res.per_resource_stats.items()
                if vals["mean_uses"] > 0 or vals["depletion_prob"] > 0
            ],
            key=lambda x: (-x["depletion_prob"], -x["mean_uses"]),
        )
        payload["top_conditions"] = cond_list
        payload["top_resources"] = res_list

        has_commercial_risks = any(c.comorbidities or c.condition_overrides for c in mission.crew)
        if req.compare_to_nasa_baseline and has_commercial_risks:
            clean_crew = [
                CrewMember(
                    id=m.id,
                    sex=m.sex,
                    cac=m.cac,
                    crowns=m.crowns,
                    contacts=m.contacts,
                    prior_abdominal_surgery=m.prior_abdominal_surgery,
                    num_evas=m.num_evas,
                    comorbidities=[],
                    condition_overrides={},
                )
                for m in mission.crew
            ]
            clean_m = MissionProfile(
                name=f"{mission.name} [NASA Baseline]",
                duration_days=mission.duration_days,
                crew=clean_crew,
                orbit_regime=mission.orbit_regime,
                treatment_mode=mission.treatment_mode,
                custom_kit=mission.custom_kit,
                excluded_condition_ids=mission.excluded_condition_ids,
                dataset_mode=mission.dataset_mode,
                resupply_interval_days=mission.resupply_interval_days,
                lunar_dust_mitigation=mission.lunar_dust_mitigation,
                eva_dcs_risk_multiplier=mission.eva_dcs_risk_multiplier,
            )
            base_res = run_simulation(clean_m, n_trials=req.n_trials, config=cfg, track_resource_quantiles=False)
            payload["nasa_baseline_comparison"] = {
                "baseline_tme": base_res.tme_mean,
                "baseline_chi": base_res.chi_mean,
                "baseline_pevac": base_res.pevac,
                "baseline_plocl": base_res.plocl,
                "delta_tme": res.tme_mean - base_res.tme_mean,
                "delta_chi": res.chi_mean - base_res.chi_mean,
                "delta_pevac": res.pevac - base_res.pevac,
                "delta_plocl": res.plocl - base_res.plocl,
                "evac_multiplier": (res.pevac / base_res.pevac) if base_res.pevac > 0 else None,
                "locl_multiplier": (res.plocl / base_res.plocl) if base_res.plocl > 0 else None,
            }
        else:
            payload["nasa_baseline_comparison"] = None

        kit_used = _active_kit_for_mission(mission)
        payload["kit_metrics"] = evaluate_kit_metrics(
            kit_used,
            duration_days=mission.duration_days,
            lead_time_months=req.lead_time_months,
            mass_vol_overrides=req.mass_vol_overrides,
            resupply_interval_days=mission.resupply_interval_days,
        )
        payload["impact119_kit_note"] = (
            "IMPACT-119 uses Open-IMM's 118-condition IMM-100 crosswalk + curated 2023 clinical & Diaz formulary links."
            if mission.dataset_mode == "impact119"
            else None
        )
        return payload

    return await asyncio.to_thread(_work)


@app.post("/api/comorbidities/marginal")
async def comorbidities_marginal(req: ComorbidityMarginalRequest) -> dict[str, Any]:
    mission = _to_mission_profile(req.mission)
    cfg = EngineCalibrationConfig(
        random_seed=req.seed,
        use_adaptive_convergence=False,
        bootstrap_resamples=200,
    )
    apply_ids = set(req.apply_to_crew_ids) if req.apply_to_crew_ids else None
    try:
        out = await asyncio.to_thread(
            run_comorbidity_marginal_analysis,
            mission,
            req.comorbidity_ids,
            apply_ids,
            req.n_trials,
            cfg,
        )
        return out
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=f"Unknown comorbidity_id: {exc}") from exc


@app.post("/api/kit/metrics")
async def kit_metrics_endpoint(req: KitMetricsRequest) -> dict[str, Any]:
    return evaluate_kit_metrics(
        req.kit,
        duration_days=req.duration_days,
        lead_time_months=req.lead_time_months,
        mass_vol_overrides=req.mass_vol_overrides,
        resupply_interval_days=req.resupply_interval_days,
    )


@app.post("/api/kit/parse-csv")
async def kit_parse_csv_endpoint(req: KitCsvParseRequest) -> dict[str, Any]:
    try:
        return parse_custom_kit_csv(
            req.csv_text,
            duration_days=req.duration_days,
            lead_time_months=req.lead_time_months,
            resupply_interval_days=req.resupply_interval_days,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/kit/size")
async def kit_size_endpoint(req: KitSizeRequest) -> dict[str, Any]:
    mission = _to_mission_profile(req.mission)
    cfg = EngineCalibrationConfig(
        random_seed=req.seed,
        use_adaptive_convergence=False,
        bootstrap_resamples=200,
    )
    return await asyncio.to_thread(
        size_kit_by_demand,
        mission,
        req.service_level,
        req.baseline_kit,
        req.n_trials,
        req.lead_time_months,
        req.mass_vol_overrides,
        cfg,
    )


@app.post("/api/kit/optimize")
async def kit_optimize_endpoint(req: KitOptimizeRequest) -> dict[str, Any]:
    mission = _to_mission_profile(req.mission)
    cfg = EngineCalibrationConfig(
        random_seed=req.seed,
        use_adaptive_convergence=False,
        bootstrap_resamples=200,
    )
    try:
        return await asyncio.to_thread(
            optimize_kit_greedy,
            mission,
            req.max_mass_g,
            req.max_volume_cm3,
            req.objective,
            req.locked_kit,
            req.mass_vol_overrides,
            req.n_trials_surrogate,
            req.n_trials_verify,
            req.n_pareto_points,
            req.lead_time_months,
            cfg,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/kit/export-csv")
async def export_kit_csv(req: KitExportRequest) -> Response:
    res_cat = load_dataset("resources")["resources"]
    norm_kit = normalize_kit_dict(req.kit, res_cat)
    eff_days = (
        float(req.resupply_interval_days)
        if (req.resupply_interval_days is not None and 0.0 < req.resupply_interval_days < req.duration_days)
        else float(req.duration_days)
    )
    req_months = eff_days / AVG_DAYS_PER_MONTH + req.lead_time_months

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "resource_id",
        "canonical_name",
        "category",
        "consumable",
        "qty",
        "unit_mass_g",
        "unit_volume_cm3",
        "total_mass_g",
        "total_volume_cm3",
        "in_2023_iss_formulary",
        "pack_2023",
        "shelf_life_min_months",
        "shelf_life_max_months",
        "shelf_life_status",
    ])
    for rid, qty in sorted(norm_kit.items()):
        if qty <= 0 or rid not in res_cat:
            continue
        rmeta = res_cat[rid]
        ov = (req.mass_vol_overrides or {}).get(rid, {})
        um = float(ov.get("unit_mass_g") or rmeta["unit_mass_g"])
        uv = float(ov.get("unit_volume_cm3") or rmeta["unit_volume_cm3"])
        f23 = rmeta.get("formulary_2023", {})
        in_23 = bool(f23.get("in_2023_iss"))
        s_min = f23.get("shelf_life_min_months")
        s_max = f23.get("shelf_life_max_months")
        if not in_23:
            st = "not_in_2023_drug_table"
        elif s_max is None:
            st = "no_public_expiry"
        elif s_max < req_months:
            st = "expired_before_max"
        elif s_min is not None and s_min < req_months:
            st = "caution_before_min"
        else:
            st = "ok"
        writer.writerow([
            rid,
            rmeta["canonical_name"],
            rmeta.get("category", ""),
            "Yes" if rmeta["consumable"] else "No",
            round(qty, 2),
            round(um, 2),
            round(uv, 2),
            round(um * qty, 2),
            round(uv * qty, 1),
            "Yes" if in_23 else "No",
            f23.get("pack") or "",
            s_min if s_min is not None else "",
            s_max if s_max is not None else "",
            st,
        ])

    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in req.kit_name)[:48] or "open_imm_kit"
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.csv"'},
    )


if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
