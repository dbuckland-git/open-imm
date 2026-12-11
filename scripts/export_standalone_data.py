#!/usr/bin/env python3
"""Export compact verified JSON payload from Open-IMM Python datasets and validation archive
for standalone interactive HTML artifact execution.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.main import get_validation
from imm_engine.optimizer import get_mission_presets, get_preset_kits
from imm_engine.simulator import load_dataset, normalize_kit_dict

DEFAULT_OUT_PATH = ROOT / "build" / "standalone_data.json"


def _parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Export compact JSON payload for standalone HTML artifact.")
    ap.add_argument(
        "--out",
        type=str,
        default=os.environ.get("OPEN_IMM_STANDALONE_OUT", str(DEFAULT_OUT_PATH)),
        help="Output path for standalone JSON payload (default: <repo>/build/standalone_data.json).",
    )
    return ap.parse_args()


def _compact_imm100_stratum(st: dict[str, Any], idist: str) -> dict[str, Any]:
    if idist == "fixed":
        return {"d": "fx", "v": float(st["fixed_value"])}
    if idist == "gamma":
        if "a_post" in st and "b_post" in st:
            return {"d": "ga", "a": float(st["a_post"]), "b": float(st["b_post"])}
        return {"d": "ga", "a": float(st["events"]) + 0.5, "b": float(st["person_years"]) + 0.5}
    if idist == "beta":
        if "a_post" in st and "b_post" in st:
            return {"d": "be", "a": float(st["a_post"]), "b": float(st["b_post"])}
        n = float(st["persons_at_risk"])
        k = float(st["events"])
        return {"d": "be", "a": k + 0.5, "b": max(n - k, 0.0) + 0.5}
    if idist == "lognormal":
        return {"d": "ln", "m": float(st["mean"]), "s": float(st["sd"])}
    return {"d": "fx", "v": 0.0}


def _compact_2023_block(b: dict[str, Any]) -> dict[str, Any]:
    dist = b["incidence_dist"]
    dp = b["dist_params"]
    if dist == "gamma":
        p = {"d": "ga", "a": float(dp.get("shape", 1.0)), "b": float(dp.get("rate", 1.0))}
    elif dist == "beta":
        p = {"d": "be", "a": float(dp.get("alpha", 1.0)), "b": float(dp.get("beta", 1.0))}
    elif dist == "log-normal":
        p = {"d": "ln", "m": float(dp.get("mean", b.get("mean") or 0.0)), "s": float(dp.get("sd", b.get("sd") or 0.0))}
    else:
        val = dp.get("rate")
        if val is None:
            val = dp.get("prop.")
        if val is None:
            val = b.get("mean") or 0.0
        p = {"d": "fx", "v": float(val)}
    return {
        "it": b["incidence_type"],
        "sg": b["segment"],
        "sx": b["sex"],
        "cr": b["crowns"],
        "ct": b["contacts"],
        "pr": b["pregnancy"],
        "od": b["occurrence_dist"],
        "on": b.get("onset_timing_hours"),
        **p,
    }


def main(out_path: str | Path | None = None) -> None:
    target = Path(out_path) if out_path is not None else Path(_parse_args().out)
    target.parent.mkdir(parents=True, exist_ok=True)
    res_raw = load_dataset("resources")["resources"]
    res_ids = sorted(res_raw.keys())
    res_to_idx = {rid: i for i, rid in enumerate(res_ids)}

    resources_compact = []
    for rid in res_ids:
        rm = res_raw[rid]
        f23 = rm.get("formulary_2023", {})
        resources_compact.append({
            "id": rid,
            "nm": rm["canonical_name"],
            "cat": rm.get("category", "consumable_supply"),
            "cs": 1 if rm["consumable"] else 0,
            "iss": float(rm["iss_qty_available"]),
            "g": float(rm["unit_mass_g"]),
            "cc": float(rm["unit_volume_cm3"]),
            "alt": [res_to_idx[a] for a in rm.get("alternative_resource_ids", []) if a in res_to_idx],
            "p23": f23.get("pack") if f23.get("in_2023_iss") else None,
            "smin": f23.get("shelf_life_min_months"),
            "smax": f23.get("shelf_life_max_months"),
            "st23": f23.get("status_vs_imm2020"),
        })

    # Compact IMM-100 conditions
    imm100_raw = load_dataset("imm100")["conditions"]
    imm100_compact = []
    for c in imm100_raw:
        inc = c["incidence"]
        idist = inc["incidence_dist"]
        strata = {sk: _compact_imm100_stratum(sv, idist) for sk, sv in inc["strata"].items()}
        scens = {}
        for sname, sk in (("tbc", "treated_bc"), ("twc", "treated_wc"), ("utbc", "untreated_bc"), ("utwc", "untreated_wc")):
            s = c["scenarios"][sk]
            cp2d = s["cp2_dur_hrs"]
            cp2_mid = 0.5 * (float(cp2d["min"]) + float(cp2d["max"]))
            scens[sname] = [
                round(float(s["cp1_fi"][0]), 5), round(float(s["cp1_fi"][1]), 5),
                round(float(s["cp1_dur_hrs"][0]), 3), round(float(s["cp1_dur_hrs"][1]), 3),
                round(float(s["cp2_fi"][0]), 5), round(float(s["cp2_fi"][1]), 5),
                round(float(cp2d["min"]), 2), round(cp2_mid, 2), round(float(cp2d["max"]), 2),
                round(float(s["cp3_fi"][0]), 5), round(float(s["cp3_fi"][1]), 5),
                round(float(s["cp3_evac"][0]), 6), round(float(s["cp3_evac"][1]), 6),
                round(float(s["cp3_locl"][0]), 6), round(float(s["cp3_locl"][1]), 6),
            ]
        sa_h = inc.get("sa_hours")
        res_lines = [
            [res_to_idx[r["resource_id"]], round(float(r["req_bc"]), 4), round(float(r["req_wc"]), 4), 1 if r["essential"] else 0]
            for r in c.get("resources", [])
            if r["resource_id"] in res_to_idx and (r["req_bc"] > 0 or r["req_wc"] > 0)
        ]
        imm100_compact.append({
            "id": c["condition_id"],
            "nm": c["title"].replace(" Cliff", ""),
            "cat": c["category"],
            "trig": inc["special_trigger"],
            "sa": [float(sa_h["min"]), float(sa_h["peak"]), float(sa_h["max"])] if sa_h else None,
            "req": inc.get("requires_attribute"),
            "it": inc["incidence_type"],
            "idist": idist,
            "odist": inc["occurrence_dist"],
            "bc": [round(float(c["bc_prob_range"][0]), 4), round(float(c["bc_prob_range"][1]), 4)],
            "st": strata,
            "sc": scens,
            "rs": res_lines,
        })

    # Compact IMPACT-119 conditions
    imp119_raw = load_dataset("impact119")["conditions"]
    imp119_compact = []
    for c in imp119_raw:
        scens = {}
        for sk in ("tbc", "twc", "utbc", "utwc"):
            s = c["scenarios"][sk]
            d2min = float(s["cp2_dur_min_hrs"])
            d2max = float(s["cp2_dur_max_hrs"])
            scens[sk] = [
                round(float(s["cp1_ti"]), 5), round(float(s["cp1_dur_hrs"]), 3),
                round(float(s["cp2_ti"]), 5), round(d2min, 2), round(0.5 * (d2min + d2max), 2), round(d2max, 2),
                round(float(s["cp3_ti"]), 5),
                round(float(s["cp3_rtdc"][0]), 6), round(float(s["cp3_rtdc"][1]), 6),
                round(float(s["cp3_locl"][0]), 6), round(float(s["cp3_locl"][1]), 6),
            ]
        hm = c.get("hstc_impairment", {})
        p2 = hm.get("Phase 2: Treatment", {})
        p3 = hm.get("Phase 3: Condition End State", {})
        hstc_c = {}
        for sk in ("tbc", "twc", "utbc", "utwc"):
            d2 = {k: round(v / 3763.0, 6) for k, v in p2.get(sk, {}).get("domains", {}).items() if v > 0}
            d3 = {k: round(v / 3763.0, 6) for k, v in p3.get(sk, {}).get("domains", {}).items() if v > 0}
            if d2 or d3:
                hstc_c[sk] = {"p2": d2, "p3": d3}

        seg = c["incidence"]["blocks"][0].get("segment", "")
        imp119_compact.append({
            "id": c["condition_id"],
            "nm": c["title"].replace("ICL", "").lstrip("0123456789_"),
            "seg": seg,
            "cw": c.get("imm100_crosswalk"),
            "bc": [round(float(c["bc_prob_range"][0]), 4), round(float(c["bc_prob_range"][1]), 4)],
            "bl": [_compact_2023_block(b) for b in c["incidence"]["blocks"]],
            "sc": scens,
            "hm": hstc_c,
        })

    comorb_raw = load_dataset("comorbidities")["comorbidities"]
    val_payload = asyncio.run(get_validation())
    reports_raw = json.loads((ROOT / "reports" / "validation_results.json").read_text())
    comm_bench_archive = reports_raw.get("stage_c_validation", {}).get("commercial_comorbidity_analysis", {})

    f23_raw = load_dataset("formulary_2023")
    f23_compact = {
        "metadata": f23_raw["metadata"],
        "entries": [
            {
                "id": e["entry_id"],
                "pk": e["pack"],
                "cl": e["drug_class"],
                "nm": e["medication_name"],
                "smin": e["shelf_life_min_months"],
                "smax": e["shelf_life_max_months"],
                "src": e["registry_sources"],
                "rid": e["imm100_resource_id"],
                "st": e["status_vs_imm2020"],
                "dup": e["is_duplicate"],
                "dil": e["is_diluent"],
                "nt": e["notes"],
            }
            for e in f23_raw["entries"]
        ],
    }

    bm = load_dataset("benchmarks")
    fname_to_cid = {c.get("file_name", ""): c["condition_id"] for c in imm100_raw if c.get("file_name")}
    a4 = bm["artemis_iv_32day"]
    iss = bm["iss_imm_pra_2021"]["S-20200330-426"]
    o417 = bm["orion_medkit_benchmarks"]["S-20190904-417_orion_kit_validation"]
    o406 = bm["orion_medkit_benchmarks"]["S-20180815-406_orion_21day"]

    nasa_live_benchmarks = {
        "artemis_iv_ft": {
            "label": "Artemis IV 32d Fully Treated (S-20221028-451)",
            "service_request": "S-20221028-451",
            "duration_days": a4["duration_days"],
            "orbit_regime": a4["orbit_regime"],
            "treatment_mode": "fully_treated",
            "crew": a4["crew"],
            "excluded": [],
            "node3": {},
            "nasa": {"tme": a4["tme"]["Fully Treated"]["mean"], "chi": a4["chi"]["Fully Treated"]["mean"], "pevac": a4["evac_locl"]["Fully Treated"]["pevac"], "plocl": a4["evac_locl"]["Fully Treated"]["plocl"]},
        },
        "artemis_iv_mc": {
            "label": "Artemis IV 32d MedCap (S-20221028-451)",
            "service_request": "S-20221028-451",
            "duration_days": a4["duration_days"],
            "orbit_regime": a4["orbit_regime"],
            "treatment_mode": "medcap",
            "crew": a4["crew"],
            "excluded": [],
            "node3": {},
            "nasa": {"tme": a4["tme"]["MedCap"]["mean"], "chi": a4["chi"]["MedCap"]["mean"], "pevac": a4["evac_locl"]["MedCap"]["pevac"], "plocl": a4["evac_locl"]["MedCap"]["plocl"]},
        },
        "iss_pra_2021_ft": {
            "label": "ISS PRA 2021 180d 6-Crew FT (S-20200330-426)",
            "service_request": "S-20200330-426",
            "duration_days": 180.0,
            "orbit_regime": "leo",
            "treatment_mode": "fully_treated",
            "crew": iss["crew"],
            "excluded": [],
            "node3": {},
            "nasa": {"tme": None, "chi": None, "pevac": iss["outcomes"]["All Conditions"]["pevac"], "plocl": iss["outcomes"]["All Conditions"]["plocl"]},
        },
        "orion_s417": {
            "label": "Orion S-417 46.63 lb Kit (21-Day)",
            "service_request": "S-20190904-417",
            "duration_days": o417["duration_days"],
            "orbit_regime": o417["orbit_regime"],
            "treatment_mode": "custom_kit",
            "kit": normalize_kit_dict(o417["kit_46_63lb_29755cc"], res_raw),
            "crew": o417["crew"],
            "excluded": [fname_to_cid.get(x, x) for x in o417.get("excluded_conditions", [])],
            "node3": o417.get("node3_fire_rates", {}),
            "depression_bc_only": bool(o417.get("depression_bc_only")),
            "nasa": {"tme": o417["outcomes"]["46_63lb_29755cc"]["tme"]["mean"], "chi": o417["outcomes"]["46_63lb_29755cc"]["chi"]["mean"], "pevac": o417["outcomes"]["46_63lb_29755cc"]["pevac"], "plocl": o417["outcomes"]["46_63lb_29755cc"]["plocl"]},
        },
        "orion_s406_13721cc": {
            "label": "Orion S-406 20 lb / 13,721cc Kit (21-Day)",
            "service_request": "S-20180815-406",
            "duration_days": o406["duration_days"],
            "orbit_regime": o406["orbit_regime"],
            "treatment_mode": "custom_kit",
            "kit": normalize_kit_dict(o406["kit_20lb_13721cc"], res_raw),
            "crew": o406["crew"],
            "excluded": [fname_to_cid.get(x, x) for x in o406.get("excluded_conditions", [])],
            "node3": o406.get("node3_fire_rates", {}),
            "depression_bc_only": bool(o406.get("depression_bc_only")),
            "nasa": {"tme": o406["outcomes"]["20lb_13721cc"]["tme"]["mean"], "chi": o406["outcomes"]["20lb_13721cc"]["chi"]["mean"], "pevac": o406["outcomes"]["20lb_13721cc"]["pevac"], "plocl": o406["outcomes"]["20lb_13721cc"]["plocl"]},
        },
    }

    from api.main import _imm100_baseline_info, _impact119_baseline_info

    res_to_idx = {r["id"]: i for i, r in enumerate(resources_compact)}
    imm100_by_id = {c["condition_id"]: c for c in load_dataset("imm100")["conditions"]}
    imp119_by_id = {c["condition_id"]: c for c in load_dataset("impact119")["conditions"]}

    for item in imm100_compact:
        raw_c = imm100_by_id[item["id"]]
        bm, bu = _imm100_baseline_info(raw_c)
        item["bm"] = bm
        item["bu"] = bu

    for item in imp119_compact:
        raw_c = imp119_by_id[item["id"]]
        bm, bu = _impact119_baseline_info(raw_c)
        item["bm"] = bm
        item["bu"] = bu
        item["rs"] = [
            [
                res_to_idx[r["resource_id"]],
                round(float(r["req_bc"]), 4),
                round(float(r["req_wc"]), 4),
                1 if r.get("essential") else 0,
            ]
            for r in raw_c.get("resources", [])
            if r.get("resource_id") in res_to_idx
        ]
        item["rmp"] = raw_c.get("resource_mapping_provenance")
        item["dn"] = raw_c.get("diaz_2023_pack_notes", [])

    payload = {
        "presets": get_mission_presets(),
        "kit_presets": get_preset_kits(),
        "resources": resources_compact,
        "imm100": imm100_compact,
        "impact119": imp119_compact,
        "comorbidities": comorb_raw,
        "archived_commercial_14d": comm_bench_archive.get("imm100_full_18"),
        "formulary_2023": f23_compact,
        "validation": val_payload,
        "nasa_live_benchmarks": nasa_live_benchmarks,
    }

    txt = json.dumps(payload, separators=(",", ":"))
    target.write_text(txt, encoding="utf-8")
    print(f"Exported standalone bundle -> {target} ({len(txt) / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
