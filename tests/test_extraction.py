"""Phase 1 extraction schema & integrity tests."""

from __future__ import annotations

import json
from pathlib import Path

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"


def test_imm100_completeness_and_bounds() -> None:
    d = json.loads((PROCESSED_DIR / "conditions_imm100.json").read_text())
    cat = json.loads((PROCESSED_DIR / "resources_catalog.json").read_text())["resources"]
    conds = d["conditions"]

    assert d["metadata"]["legacy_pdf_count"] == 99
    assert len(conds) == 100
    cats = d["metadata"]["category_counts"]
    assert cats["Environmental"] == 9
    assert cats["Injury/Trauma"] == 28
    assert cats["Medical"] == 63

    seen = set()
    for c in conds:
        cid = c["condition_id"]
        assert cid not in seen
        seen.add(cid)

        inc = c["incidence"]
        assert inc["incidence_dist"] in {"gamma", "beta", "lognormal", "fixed"}
        assert inc["occurrence_dist"] in {"poisson", "bernoulli", "binomial"}
        assert len(inc["strata"]) >= 1

        # Probabilities & durations in bounds
        b0, b1 = c["bc_prob_range"]
        w0, w1 = c["wc_prob_range"]
        assert 0.0 <= b0 <= b1 <= 1.0
        assert 0.0 <= w0 <= w1 <= 1.0

        for sname in ("treated_bc", "treated_wc", "untreated_bc", "untreated_wc"):
            sc = c["scenarios"][sname]
            for rng_key in ("cp1_fi", "cp2_fi", "cp3_fi", "cp3_evac", "cp3_locl"):
                lo, hi = sc[rng_key]
                assert 0.0 <= lo <= hi <= 1.0, f"{cid}.{sname}.{rng_key}: {lo}..{hi}"
            d_lo, d_hi = sc["cp1_dur_hrs"]
            assert 0.0 <= d_lo <= d_hi
            cp2d = sc["cp2_dur_hrs"]
            assert 0.0 <= cp2d["min"] <= cp2d["ml"] <= cp2d["max"], f"{cid}.{sname}.cp2_dur: {cp2d}"

        for r in c["resources"]:
            assert r["resource_id"] in cat, f"Missing catalog id {r['resource_id']} in {cid}"
            assert r["req_bc"] >= 0.0 and r["req_wc"] >= 0.0


def test_resources_catalog_normalization() -> None:
    bundle = json.loads((PROCESSED_DIR / "resources_catalog.json").read_text())
    res = bundle["resources"]
    assert len(res) == 199
    for rid, meta in res.items():
        assert rid == meta["resource_id"]
        assert "\n" not in meta["canonical_name"]
        assert not meta["canonical_name"].endswith(".")
        for alt in meta.get("alternative_resource_ids", []):
            assert alt in res, f"Invalid alternative {alt} on {rid}"


def test_impact119_completeness_and_crosswalk() -> None:
    d100 = json.loads((PROCESSED_DIR / "conditions_imm100.json").read_text())
    valid100 = {c["condition_id"] for c in d100["conditions"]}

    d119 = json.loads((PROCESSED_DIR / "conditions_impact119.json").read_text())
    conds = d119["conditions"]
    assert len(conds) == 118

    by_id = {c["condition_id"]: c for c in conds}
    assert "eva_related_decompression_sickness" in by_id
    assert by_id["eva_related_decompression_sickness"]["hstc_impairment"]["Phase 2: Treatment"]["tbc"]["total_tasks_impaired"] == 1718

    for c in conds:
        cid = c["condition_id"]
        assert len(c["incidence"]["blocks"]) >= 1
        for m in c["imm100_crosswalk"]:
            assert m in valid100, f"Invalid crosswalk target {m} from {cid}"
        b0, b1 = c["bc_prob_range"]
        assert 0.0 <= b0 <= b1 <= 1.0
        for sname in ("tbc", "twc", "utbc", "utwc"):
            sc = c["scenarios"][sname]
            assert 0.0 <= sc["cp1_ti"] <= 1.0
            assert 0.0 <= sc["cp2_ti"] <= 1.0
            assert 0.0 <= sc["cp3_ti"] <= 1.0
            assert 0.0 <= sc["cp3_rtdc"][0] <= sc["cp3_rtdc"][1] <= 1.0
            assert 0.0 <= sc["cp3_locl"][0] <= sc["cp3_locl"][1] <= 1.0
            assert 0.0 <= sc["cp2_dur_min_hrs"] <= sc["cp2_dur_max_hrs"]


def test_comorbidities_and_benchmarks() -> None:
    d100_ids = {c["condition_id"] for c in json.loads((PROCESSED_DIR / "conditions_imm100.json").read_text())["conditions"]}
    d119_ids = {c["condition_id"] for c in json.loads((PROCESSED_DIR / "conditions_impact119.json").read_text())["conditions"]}
    cm = json.loads((PROCESSED_DIR / "comorbidities.json").read_text())

    assert len(cm["comorbidities"]) == 18
    for item in cm["comorbidities"]:
        assert item["effects"]
        for eff in item["effects"]:
            if eff["condition_id_imm100"] is not None:
                assert eff["condition_id_imm100"] in d100_ids
            if eff["condition_id_impact119"] is not None:
                assert eff["condition_id_impact119"] in d119_ids
            assert eff["citation"]

    bm = json.loads((PROCESSED_DIR / "nasa_benchmarks.json").read_text())
    assert bm["artemis_iv_32day"]["evac_locl"]["Fully Treated"]["pevac"] == 0.00369
    assert bm["iss_imm_pra_2021"]["S-20200330-426"]["outcomes"]["All Conditions"]["pevac"] == 0.0324
    crew_426 = bm["iss_imm_pra_2021"]["S-20200330-426"]["crew"]
    assert len(crew_426) == 6
    assert all(c["sex"] in {"male", "female"} for c in crew_426)
    assert len(bm["medical_risk_mission_duration"]["drms"]) == 7
    assert bm["training_imm_S403"]["audit"]["table7_count"] == 99
