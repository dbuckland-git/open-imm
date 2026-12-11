"""Commercial spaceflight participant comorbidity checklist & marginal delta engine."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from imm_engine.config import EngineCalibrationConfig
from imm_engine.models import CrewMember, MissionProfile, SimulationResult
from imm_engine.simulator import _effective_crew_with_comorbidities, load_dataset, run_simulation


def build_commercial_overrides(
    crew_member: CrewMember,
    comorbidities_db: dict[str, Any] | None = None,
    dataset_mode: str = "imm100",
) -> tuple[CrewMember, list[dict[str, Any]]]:
    """Resolve a CrewMember's checklist comorbidities into effective NASA strata + condition overrides."""
    db = comorbidities_db or load_dataset("comorbidities")
    resolved = _effective_crew_with_comorbidities([crew_member], db, dataset_mode)[0]
    by_id = {c["id"]: c for c in db["comorbidities"]}
    provenance = []
    for cm_id in crew_member.comorbidities:
        cm = by_id[cm_id]
        provenance.append({
            "id": cm_id,
            "name": cm["name"],
            "category": cm["category"],
            "effects": cm["effects"],
        })
    return resolved, provenance


def _delta_summary(
    label: str,
    name: str,
    category: str,
    base: SimulationResult,
    cur: SimulationResult,
) -> dict[str, Any]:
    d_tme = cur.tme_mean - base.tme_mean
    d_chi = cur.chi_mean - base.chi_mean
    d_evac = cur.pevac - base.pevac
    d_locl = cur.plocl - base.plocl

    cond_deltas = []
    for cid, cstats in cur.per_condition_stats.items():
        bstats = base.per_condition_stats.get(cid, {})
        d_occ = cstats["mean_occurrences"] - bstats.get("mean_occurrences", 0.0)
        d_ev = cstats["evac_prob_contribution"] - bstats.get("evac_prob_contribution", 0.0)
        d_qtl = cstats["mean_qamtl_hrs"] - bstats.get("mean_qamtl_hrs", 0.0)
        if abs(d_occ) > 1e-6 or abs(d_ev) > 1e-6 or abs(d_qtl) > 1e-4:
            cond_deltas.append({
                "condition_id": cid,
                "title": cstats["title"],
                "delta_occurrences": d_occ,
                "delta_evac_prob": d_ev,
                "delta_qamtl_hrs": d_qtl,
            })
    cond_deltas.sort(key=lambda x: (-abs(x["delta_evac_prob"]), -abs(x["delta_qamtl_hrs"]), -abs(x["delta_occurrences"])))

    res_deltas = []
    for rid, rstats in cur.per_resource_stats.items():
        b_qty = base.per_resource_stats.get(rid, {}).get("mean_qty", 0.0)
        dq = rstats["mean_qty"] - b_qty
        if abs(dq) > 1e-4:
            res_deltas.append({
                "resource_id": rid,
                "canonical_name": rstats["canonical_name"],
                "baseline_mean_qty": b_qty,
                "new_mean_qty": rstats["mean_qty"],
                "delta_mean_qty": dq,
            })
    res_deltas.sort(key=lambda x: -abs(x["delta_mean_qty"]))

    return {
        "comorbidity_id": label,
        "name": name,
        "category": category,
        "tme_mean": cur.tme_mean,
        "chi_mean": cur.chi_mean,
        "pevac": cur.pevac,
        "plocl": cur.plocl,
        "delta_tme": d_tme,
        "delta_chi": d_chi,
        "delta_pevac": d_evac,
        "delta_plocl": d_locl,
        "evac_multiplier": (cur.pevac / base.pevac) if base.pevac > 0 else None,
        "locl_multiplier": (cur.plocl / base.plocl) if base.plocl > 0 else None,
        "top_affected_conditions": cond_deltas[:6],
        "top_increased_resources": res_deltas[:6],
    }


def run_comorbidity_marginal_analysis(
    base_mission: MissionProfile,
    comorbidity_ids: list[str] | None = None,
    apply_to_crew_ids: set[str] | None = None,
    n_trials: int = 20000,
    config: EngineCalibrationConfig | None = None,
) -> dict[str, Any]:
    """Run baseline, each individual comorbidity isolated via Common Random Numbers, and combined profile."""
    cfg = config or EngineCalibrationConfig()
    comorb_db = load_dataset("comorbidities")
    by_id = {c["id"]: c for c in comorb_db["comorbidities"]}
    target_ids = comorbidity_ids if comorbidity_ids is not None else [c["id"] for c in comorb_db["comorbidities"]]

    # Clean baseline (ensure target comorbidities empty unless already intentionally set outside target_ids)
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
            condition_overrides=dict(m.condition_overrides),
        )
        for m in base_mission.crew
    ]
    baseline_mission = replace(base_mission, name=f"{base_mission.name} [NASA Baseline]", crew=clean_crew)
    base_res = run_simulation(baseline_mission, n_trials=n_trials, config=cfg)

    isolated_results: list[dict[str, Any]] = []
    for cid in target_ids:
        cm = by_id[cid]
        iso_crew = []
        for m in clean_crew:
            apply_here = apply_to_crew_ids is None or m.id in apply_to_crew_ids
            iso_crew.append(
                CrewMember(
                    id=m.id,
                    sex=m.sex,
                    cac=m.cac,
                    crowns=m.crowns,
                    contacts=m.contacts,
                    prior_abdominal_surgery=m.prior_abdominal_surgery,
                    num_evas=m.num_evas,
                    comorbidities=[cid] if apply_here else [],
                    condition_overrides=dict(m.condition_overrides),
                )
            )
        iso_mission = replace(base_mission, name=f"{base_mission.name} [+{cid}]", crew=iso_crew)
        cur_res = run_simulation(iso_mission, n_trials=n_trials, config=cfg)
        isolated_results.append(_delta_summary(cid, cm["name"], cm["category"], base_res, cur_res))

    # Combined profile (avoid double-counting age_50_59 + age_60_69 if full list passed: keep highest age bracket)
    combined_ids = list(target_ids)
    if "age_50_59" in combined_ids and "age_60_69" in combined_ids:
        combined_ids = [x for x in combined_ids if x != "age_50_59"]
    if "elevated_cac_1_99" in combined_ids and "elevated_cac_100_plus" in combined_ids:
        combined_ids = [x for x in combined_ids if x != "elevated_cac_1_99"]

    comb_crew = []
    for m in clean_crew:
        apply_here = apply_to_crew_ids is None or m.id in apply_to_crew_ids
        comb_crew.append(
            CrewMember(
                id=m.id,
                sex=m.sex,
                cac=m.cac,
                crowns=m.crowns,
                contacts=m.contacts,
                prior_abdominal_surgery=m.prior_abdominal_surgery,
                num_evas=m.num_evas,
                comorbidities=combined_ids if apply_here else [],
                condition_overrides=dict(m.condition_overrides),
            )
        )
    comb_mission = replace(base_mission, name=f"{base_mission.name} [Combined Commercial]", crew=comb_crew)
    comb_res = run_simulation(comb_mission, n_trials=n_trials, config=cfg)
    combined_summary = _delta_summary(
        "combined",
        f"Combined Commercial Profile ({len(combined_ids)} active factors)",
        "Combined",
        base_res,
        comb_res,
    )

    isolated_results.sort(key=lambda x: (-x["delta_pevac"], -x["delta_tme"]))
    return {
        "mission_name": base_mission.name,
        "dataset_mode": base_mission.dataset_mode,
        "n_trials": n_trials,
        "baseline": {
            "tme_mean": base_res.tme_mean,
            "tme_ci95": base_res.tme_ci95,
            "chi_mean": base_res.chi_mean,
            "chi_ci95": base_res.chi_ci95,
            "pevac": base_res.pevac,
            "pevac_ci95": base_res.pevac_ci95,
            "plocl": base_res.plocl,
            "plocl_ci95": base_res.plocl_ci95,
        },
        "isolated_comorbidity_deltas": isolated_results,
        "combined_commercial_profile": combined_summary,
    }
