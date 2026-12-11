"""Automated FastAPI endpoint tests using in-process ASGI execution."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from api.main import app


def _call_asgi(
    method: str,
    path: str,
    json_body: dict[str, Any] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    body_bytes = json.dumps(json_body).encode("utf-8") if json_body is not None else b""
    headers = [(b"host", b"testserver")]
    if json_body is not None:
        headers.append((b"content-type", b"application/json"))
        headers.append((b"content-length", str(len(body_bytes)).encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }

    sent = False
    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def receive() -> dict[str, Any]:
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body_bytes, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message: dict[str, Any]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status_code = int(message["status"])
            for k, v in message.get("headers", []):
                resp_headers[k.decode("latin1").lower()] = v.decode("latin1")
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    asyncio.run(app(scope, receive, send))
    return status_code, resp_headers, b"".join(chunks)


def _sample_mission(dataset_mode: str = "imm100") -> dict[str, Any]:
    return {
        "name": "API Commercial LEO 14d",
        "duration_days": 14.0,
        "orbit_regime": "leo",
        "treatment_mode": "medcap" if dataset_mode == "imm100" else "fully_treated",
        "dataset_mode": dataset_mode,
        "crew": [
            {"id": "C1", "sex": "male", "num_evas": 0, "comorbidities": []},
            {"id": "C2", "sex": "female", "num_evas": 0, "comorbidities": ["age_50_59", "history_nephrolithiasis"]},
        ],
    }


def test_health_catalog_and_validation_endpoints() -> None:
    st, _, raw = _call_asgi("GET", "/api/health")
    assert st == 200
    h = json.loads(raw)
    assert h["status"] == "ok"

    st, _, raw_cat = _call_asgi("GET", "/api/catalog")
    assert st == 200
    cat = json.loads(raw_cat)
    assert len(cat["mission_presets"]) >= 6
    assert all(p["orbit_regime"] != "mars" for p in cat["mission_presets"])
    assert len(cat["comorbidities"]["comorbidities"]) == 18
    assert len(cat["conditions_imm100"]) == 100
    assert len(cat["conditions_impact119"]) == 118
    assert len(cat["formulary_2023"]["entries"]) == 111

    st, _, raw_val = _call_asgi("GET", "/api/validation")
    assert st == 200
    val = json.loads(raw_val)
    assert len(val["parity_rows"]) >= 15
    assert len(val["iss_pra_2021_categories"]) == 4
    assert len(val["stage_b_sweep"]) >= 12
    assert "drm1_iss_6mo" in val["stage_a_s403"]
    assert val["blind_holdout"]["metadata"]["total_scenarios"] == 30
    assert len(val["blind_holdout"]["scenarios"]) == 30

    st, _, raw_live = _call_asgi("POST", "/api/validation/live-check", {
        "benchmark_id": "artemis_iv_ft",
        "n_trials": 500,
        "seed": 42,
    })
    assert st == 200
    live = json.loads(raw_live)
    assert live["nasa_ref"]["tme"] == 22.75
    assert live["live_sim"]["tme_mean"] > 0


def test_simulate_imm100_and_impact119_endpoints() -> None:
    st, _, raw100 = _call_asgi("POST", "/api/simulate", {
        "mission": _sample_mission("imm100"),
        "n_trials": 400,
        "compare_to_nasa_baseline": True,
        "seed": 42,
    })
    assert st == 200
    r100 = json.loads(raw100)
    assert r100["dataset_mode"] == "imm100"
    assert r100["nasa_baseline_comparison"] is not None
    assert r100["kit_metrics"] is not None
    assert len(r100["top_conditions"]) > 0

    st, _, raw119 = _call_asgi("POST", "/api/simulate", {
        "mission": _sample_mission("impact119"),
        "n_trials": 400,
        "compare_to_nasa_baseline": False,
        "seed": 42,
    })
    assert st == 200
    r119 = json.loads(raw119)
    assert r119["dataset_mode"] == "impact119"
    assert r119["prtdc"] is not None
    assert len(r119["hstc_impairment"]) == 18


def test_comorbidity_kit_sizer_optimizer_and_csv_endpoints() -> None:
    st, _, raw_com = _call_asgi("POST", "/api/comorbidities/marginal", {
        "mission": _sample_mission("imm100"),
        "comorbidity_ids": ["afib_history", "history_nephrolithiasis"],
        "n_trials": 600,
        "seed": 42,
    })
    assert st == 200
    com_res = json.loads(raw_com)
    assert len(com_res["isolated_comorbidity_deltas"]) == 2

    st, _, raw_sz = _call_asgi("POST", "/api/kit/size", {
        "mission": _sample_mission("imm100"),
        "service_level": "p95",
        "n_trials": 500,
        "seed": 42,
    })
    assert st == 200
    sz_res = json.loads(raw_sz)
    assert sz_res["kit_metrics"]["total_mass_g"] > 0

    st, _, raw_opt = _call_asgi("POST", "/api/kit/optimize", {
        "mission": _sample_mission("imm100"),
        "max_mass_g": 5000.0,
        "max_volume_cm3": 8000.0,
        "objective": "balanced",
        "n_trials_surrogate": 500,
        "n_trials_verify": 400,
        "n_pareto_points": 4,
        "seed": 42,
    })
    assert st == 200
    opt_res = json.loads(raw_opt)
    assert opt_res["kit_metrics"]["total_mass_g"] <= 5000.0 + 1e-6
    assert len(opt_res["pareto_frontier"]) >= 3

    st, hdrs, raw_csv = _call_asgi("POST", "/api/kit/export-csv", {
        "kit": opt_res["optimized_kit"],
        "kit_name": "LEO 5kg Optimized",
        "duration_days": 14.0,
        "lead_time_months": 6.0,
    })
    assert st == 200
    assert "text/csv" in hdrs.get("content-type", "")
    csv_text = raw_csv.decode("utf-8")
    assert "shelf_life_status" in csv_text.splitlines()[0]
    assert len(csv_text.splitlines()) > 5
