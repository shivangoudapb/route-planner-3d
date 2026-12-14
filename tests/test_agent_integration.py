from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import jsonschema
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schema" / "result.schema.json").read_text(encoding="utf-8"))
PYTHON = sys.executable


def _run(scene: str, request: str, out: Path, session: Path | None = None, env: dict | None = None):
    cmd = [
        PYTHON,
        str(ROOT / "run.py"),
        "--scene",
        str(ROOT / scene),
        "--request",
        request,
        "--out",
        str(out),
    ]
    if session:
        cmd.extend(["--session", str(session)])
    e = {**os.environ, "LLM_PROVIDER": "stub"}
    if env:
        e.update(env)
    proc = subprocess.run(cmd, cwd=ROOT, env=e, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    return json.loads(out.read_text(encoding="utf-8"))


def _validate_result(data: dict):
    jsonschema.validate(data, SCHEMA)


def test_successful_run_case_a():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "result.json"
        data = _run("datasets/case_a.json", "Find three routes and recommend the shortest.", out)
        _validate_result(data)
        assert data["status"] == "ok"
        assert len(data["routes"]) == 3
        assert data["preference"] == "shortest"


def test_infeasible_case_c():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "result.json"
        data = _run("datasets/case_c.json", "Find three routes and recommend the shortest.", out)
        _validate_result(data)
        assert data["status"] == "infeasible"
        assert data["shortfall"]["code"] == "WALL_SEPARATES_START_GOAL"


def test_malformed_input():
    with tempfile.TemporaryDirectory() as td:
        bad = Path(td) / "bad.json"
        bad.write_text("{not json", encoding="utf-8")
        out = Path(td) / "result.json"
        cmd = [PYTHON, str(ROOT / "run.py"), "--scene", str(bad), "--request", "x", "--out", str(out)]
        subprocess.run(cmd, cwd=ROOT, env={**os.environ, "LLM_PROVIDER": "stub"}, check=True)
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["status"] == "error"
        assert data["error"]["code"] == "MALFORMED_INPUT"


def test_invalid_route_validator_unit():
    from nav_agent.scene import load_scene
    from nav_agent.validate import validate_waypoints

    c = load_scene(ROOT / "datasets" / "case_a.json")
    r = validate_waypoints(c, [c.start, c.goal])
    assert not r.valid


def test_simulated_tool_failure():
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "result.json"
        cmd = [
            PYTHON,
            str(ROOT / "run.py"),
            "--scene",
            str(ROOT / "datasets" / "case_a.json"),
            "--request",
            "Find routes.",
            "--out",
            str(out),
        ]
        env = {
            **os.environ,
            "LLM_PROVIDER": "stub",
            "NAV_AGENT_STUB_SCRIPT": "tool_failure",
            "NAV_AGENT_SIMULATE_TOOL_FAILURE": "1",
        }
        proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
        assert proc.returncode == 0
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["status"] == "error"
        assert data["error"]["code"] == "TOOL_FAILURE"


def test_session_case_b_flow():
    with tempfile.TemporaryDirectory() as td:
        session = Path(td) / "session.json"
        out_a = Path(td) / "a.json"
        _run(
            "datasets/case_a.json",
            "Find three routes and recommend the shortest.",
            out_a,
            session,
        )
        out_b = Path(td) / "b.json"
        data_b = _run(
            "datasets/case_a.json",
            "Use case B obstacles and limit altitude to 4 m.",
            out_b,
            session,
        )
        assert data_b["constraints_applied"]["max_altitude"] == 4
        assert len(data_b["constraints_applied"]["obstacle_ids"]) == 2
        out_bc = Path(td) / "bc.json"
        data_bc = _run(
            "datasets/case_a.json",
            "Now find the route with the greatest clearance among the feasible routes.",
            out_bc,
            session,
        )
        assert data_bc["preference"] == "clearance"