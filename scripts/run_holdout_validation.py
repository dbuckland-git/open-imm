#!/usr/bin/env python3
"""Blind hold-out validation of the frozen Open-IMM v4.1 engine against
5 completely untouched NASA IMM Service Request reports (30 unseen scenarios).

Strict rules:
- Zero modifications to imm_engine/, api/, or frontend/.
- Uses frozen Stage B calibrated defaults (EngineCalibrationConfig defaults,
  use_adaptive_convergence=False, random_seed=42, n_trials=20000).
- Evaluates 10 Post-2019 Primary Hold-Outs (S-447 NESC, S-412 2024 Lunar, S-408
  Cis-Lunar Docked) plus 20 Pre-2020 Historical Lockdown Hold-Outs (S-395 Gateway,
  S-387 Crew Sex Differences).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from imm_engine.config import EngineCalibrationConfig
from imm_engine.models import CrewMember, MissionProfile
from imm_engine.simulator import run_simulation

BENCHMARKS_PATH = ROOT / "data" / "processed" / "nasa_holdout_benchmarks.json"
OUT_PATH = ROOT / "reports" / "holdout_validation_results.json"


def _compute_metrics(pairs: list[tuple[float, float]]) -> dict[str, Any]:
    if len(pairs) < 2:
        return {"n": len(pairs), "pearson_r": None, "r2": None, "mae": None, "rmse": None}
    xs = np.array([p[0] for p in pairs], dtype=np.float64)
    ys = np.array([p[1] for p in pairs], dtype=np.float64)
    mae = float(np.mean(np.abs(ys - xs)))
    rmse = float(np.sqrt(np.mean((ys - xs) ** 2)))
    if float(np.std(xs)) < 1e-12 or float(np.std(ys)) < 1e-12:
        r = 1.0 if np.allclose(xs, ys) else 0.0
    else:
        r = float(np.corrcoef(xs, ys)[0, 1])
    ss_res = float(np.sum((ys - xs) ** 2))
    ss_tot = float(np.sum((xs - np.mean(xs)) ** 2))
    r2_id = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else None
    return {
        "n": len(pairs),
        "pearson_r": round(r, 5),
        "r2_identity": round(r2_id, 5) if r2_id is not None else None,
        "mae": round(mae, 6),
        "rmse": round(rmse, 6),
    }


def load_holdout_cases(path: Path = BENCHMARKS_PATH) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    bundle = json.loads(path.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []
    for raw in bundle["cases"]:
        c = dict(raw)
        c["crew"] = [CrewMember(**cm) for cm in raw["crew"]]
        c["excluded"] = set(raw.get("excluded", []))
        cases.append(c)
    return cases, bundle.get("kit_mapping_audits", {})


def _eval_case(task: tuple[dict[str, Any], int, EngineCalibrationConfig]) -> dict[str, Any]:
    c, n_trials, cfg = task
    mission = MissionProfile(
        name=c["suite"],
        duration_days=c["duration_days"],
        crew=c["crew"],
        orbit_regime=c["orbit_regime"],
        treatment_mode=c["treatment_mode"],
        custom_kit=c["custom_kit"],
        excluded_condition_ids=c["excluded"],
        dataset_mode="imm100",
    )
    r = run_simulation(
        mission,
        n_trials=n_trials,
        config=cfg,
        condition_param_overrides=c["param_overrides"],
        track_resource_quantiles=False,
    )
    ns = c["nasa"]
    tme_rel = ((r.tme_mean - ns["tme"]) / ns["tme"] * 100.0) if ns.get("tme") else None
    chi_diff = (r.chi_mean - ns["chi"]) if ns.get("chi") is not None else None
    evac_rel = ((r.pevac - ns["pevac"]) / ns["pevac"] * 100.0) if ns.get("pevac") else None
    evac_diff_pp = (r.pevac - ns["pevac"]) * 100.0 if ns.get("pevac") is not None else None
    locl_diff_pp = (r.plocl - ns["plocl"]) * 100.0 if ns.get("plocl") is not None else None
    return {
        "id": c["id"],
        "cohort": c["cohort"],
        "service_request": c["service_request"],
        "suite": c["suite"],
        "scenario": c["scenario"],
        "duration_days": c["duration_days"],
        "crew_size": len(c["crew"]),
        "treatment_mode": c["treatment_mode"],
        "n_trials": r.n_trials,
        "runtime_sec": round(r.runtime_sec, 2),
        "nasa_tme": ns.get("tme"),
        "sim_tme": round(r.tme_mean, 3),
        "nasa_chi": ns.get("chi"),
        "sim_chi": round(r.chi_mean, 2),
        "nasa_pevac": ns.get("pevac"),
        "nasa_pevac_ci95": ns.get("evac_ci95"),
        "sim_pevac": round(r.pevac, 5),
        "sim_pevac_ci95": [round(r.pevac_ci95[0], 5), round(r.pevac_ci95[1], 5)],
        "nasa_plocl": ns.get("plocl"),
        "nasa_plocl_ci95": ns.get("locl_ci95"),
        "sim_plocl": round(r.plocl, 5),
        "sim_plocl_ci95": [round(r.plocl_ci95[0], 5), round(r.plocl_ci95[1], 5)],
        "tme_rel_diff_pct": round(tme_rel, 2) if tme_rel is not None else None,
        "chi_diff_pp": round(chi_diff, 2) if chi_diff is not None else None,
        "evac_rel_diff_pct": round(evac_rel, 2) if evac_rel is not None else None,
        "evac_diff_pp": round(evac_diff_pp, 3) if evac_diff_pp is not None else None,
        "locl_diff_pp": round(locl_diff_pp, 3) if locl_diff_pp is not None else None,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=20000)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--cohort", choices=["all", "post_2019_primary", "pre_2020_cohort"], default="all")
    ap.add_argument("--out", type=str, default=str(OUT_PATH))
    args = ap.parse_args()

    out_path = Path(args.out)
    t0 = time.perf_counter()
    cfg = EngineCalibrationConfig(use_adaptive_convergence=False, random_seed=42, bootstrap_resamples=400)
    cases, kit_audits = load_holdout_cases(BENCHMARKS_PATH)

    existing_by_id: dict[str, dict[str, Any]] = {}
    if out_path.exists():
        try:
            prev = json.loads(out_path.read_text(encoding="utf-8"))
            for r in prev.get("scenarios", []):
                existing_by_id[r["id"]] = r
        except Exception:
            pass

    target_cases = [c for c in cases if args.cohort == "all" or c["cohort"] == args.cohort]
    print(f"Running {len(target_cases)} blind hold-out scenarios (cohort={args.cohort}, n_trials={args.trials}, workers={args.workers}).")
    for k, v in kit_audits.items():
        print(f"  {k}: {v['normalized_lines']}/{v['raw_nonzero_lines']} matched, unmatched_non_zero={len(v['unmatched_nonzero'])}, net={v['net_mass_lb']} lb / {v['net_vol_cm3']} cm3")

    tasks = [(c, args.trials, cfg) for c in target_cases]
    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            for idx, row in enumerate(pool.map(_eval_case, tasks), 1):
                existing_by_id[row["id"]] = row
                print(
                    f"[{idx:02d}/{len(target_cases)}] {row['id']:30s} | "
                    f"TME={row['sim_tme']:6.2f} (N:{str(row['nasa_tme'] or '—'):>6s}) | "
                    f"CHI={row['sim_chi']:5.2f}% (N:{str(row['nasa_chi'] or '—'):>6s}) | "
                    f"EVAC={row['sim_pevac']*100:6.3f}% (N:{row['nasa_pevac']*100:6.3f}%) | "
                    f"LOCL={row['sim_plocl']*100:5.3f}% (N:{row['nasa_plocl']*100:5.3f}%)"
                )
    else:
        for idx, t in enumerate(tasks, 1):
            row = _eval_case(t)
            existing_by_id[row["id"]] = row
            print(f"[{idx:02d}/{len(target_cases)}] {row['id']:30s} | EVAC={row['sim_pevac']*100:6.3f}%")

    # Preserve canonical scenario order from cases
    rows = [existing_by_id[c["id"]] for c in cases if c["id"] in existing_by_id]

    def summarize(sub_rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "count": len(sub_rows),
            "tme": _compute_metrics([(r["nasa_tme"], r["sim_tme"]) for r in sub_rows if r["nasa_tme"] is not None]),
            "chi_pct": _compute_metrics([(r["nasa_chi"], r["sim_chi"]) for r in sub_rows if r["nasa_chi"] is not None]),
            "pevac": _compute_metrics([(r["nasa_pevac"], r["sim_pevac"]) for r in sub_rows if r["nasa_pevac"] is not None]),
            "plocl": _compute_metrics([(r["nasa_plocl"], r["sim_plocl"]) for r in sub_rows if r["nasa_plocl"] is not None]),
        }

    summary = {
        "post_2019_primary": summarize([r for r in rows if r["cohort"] == "post_2019_primary"]),
        "pre_2020_cohort": summarize([r for r in rows if r["cohort"] == "pre_2020_cohort"]),
        "all_30": summarize(rows),
    }

    payload = {
        "metadata": {
            "frozen_config": asdict(cfg),
            "n_trials_per_scenario": args.trials,
            "total_scenarios": len(rows),
            "source_service_requests": ["S-20220624-447", "S-20190528-412", "S-20181015-408", "S-20171016-395", "S-20170724-387"],
            "total_runtime_sec": round(time.perf_counter() - t0, 2),
        },
        "kit_mapping_audits": kit_audits,
        "summary_metrics": summary,
        "scenarios": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("\n=== AGGREGATE BLIND HOLD-OUT PARITY ===")
    print(json.dumps(summary, indent=2))
    print(f"\nSaved {len(rows)} scenarios -> {out_path} in {payload['metadata']['total_runtime_sec']}s")


if __name__ == "__main__":
    main()
