from __future__ import annotations

from pathlib import Path

from nav_agent.distinct import filter_distinct, routes_distinct
from nav_agent.generate import STRATEGIES, generate_for_strategy
from nav_agent.scene import load_scene
from nav_agent.validate import validate_waypoints

ROOT = Path(__file__).resolve().parents[1]


def _collect_valid(case_path: Path) -> list:
    c = load_scene(case_path)
    found = []
    for strat in STRATEGIES:
        for wps in generate_for_strategy(c, strat):
            v = validate_waypoints(c, wps)
            if v.valid:
                found.append(wps)
    distinct = filter_distinct(found)
    return distinct


def test_case_b_three_distinct_valid_routes():
    distinct = _collect_valid(ROOT / "datasets" / "case_b.json")
    assert len(distinct) >= 3, f"expected >=3 distinct valid routes, got {len(distinct)}"


def test_case_a_three_distinct_valid_routes():
    distinct = _collect_valid(ROOT / "datasets" / "case_a.json")
    assert len(distinct) >= 3, f"expected >=3 distinct valid routes, got {len(distinct)}"
    for i in range(3):
        for j in range(i + 1, 3):
            assert routes_distinct(distinct[i], distinct[j])