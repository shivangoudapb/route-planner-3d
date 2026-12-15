from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema" / "result.schema.json").read_text(encoding="utf-8"))
PYTHON = sys.executable


def _run(scene: str) -> dict:
    out = ROOT / "results" / "_extra_tmp.json"
    cmd = [
        PYTHON,
        str(ROOT / "run.py"),
        "--scene",
        str(ROOT / scene),
        "--request",
        "Find three routes and recommend the shortest.",
        "--out",
        str(out),
    ]
    env = {**os.environ, "LLM_PROVIDER": "stub"}
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    data = json.loads(out.read_text(encoding="utf-8"))
    out.unlink(missing_ok=True)
    jsonschema.validate(data, SCHEMA)
    return data


def test_open_room_has_only_the_straight_route():
    data = _run("datasets/extra/open.json")
    assert data["status"] == "partial"
    assert len(data["routes"]) == 1
    assert data["routes"][0]["length_m"] == 8.0
    assert data["shortfall"]["code"] == "FEWER_DISTINCT_ROUTES_EXIST"


def test_start_inside_obstacle_is_infeasible():
    data = _run("datasets/extra/blocked_start.json")
    assert data["status"] == "infeasible"
    assert data["shortfall"]["code"] == "START_OR_GOAL_INVALID"
    assert data["routes"] == []


def test_distance_cap_rejects_every_detour():
    data = _run("datasets/extra/tight_distance.json")
    assert data["status"] == "not_found"
    assert data["routes"] == []
    assert data["shortfall"]["kind"] == "budget_exhausted"


def test_low_ceiling_keeps_the_side_routes_only():
    data = _run("datasets/extra/low_ceiling.json")
    assert data["status"] == "partial"
    assert len(data["routes"]) == 2
    assert data["constraints_applied"]["max_altitude"] == 3
    assert all(point[2] <= 3 for route in data["routes"] for point in route["waypoints"])
