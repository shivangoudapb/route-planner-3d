from __future__ import annotations

import json
from pathlib import Path

import pytest

from nav_agent.distinct import routes_distinct
from nav_agent.geometry import euclidean, round3, segment_aabb_distance
from nav_agent.rank import assign_ranks
from nav_agent.scene import load_scene
from nav_agent.types import ValidRoute, ValidationResult
from nav_agent.validate import validate_waypoints

ROOT = Path(__file__).resolve().parents[1]


def test_point_box_distance():
    p = (0.0, 0.0, 0.0)
    assert segment_aabb_distance(p, p, (4, 3, 0), (6, 7, 5)) > 3.0


def test_direct_case_a_invalid():
    c = load_scene(ROOT / "datasets" / "case_a.json")
    r = validate_waypoints(c, [c.start, c.goal])
    assert not r.valid
    assert "obstacle_clearance" in r.failed_checks


def test_distinctness_separated_paths():
    from nav_agent.generate import generate_for_strategy

    c = load_scene(ROOT / "datasets" / "case_a.json")
    w1 = generate_for_strategy(c, "detour_pos_y")[0]
    w2 = generate_for_strategy(c, "detour_neg_y")[0]
    assert routes_distinct(w1, w2)


def test_ranking_shortest():
    routes = [
        ValidRoute("a", [], 12.0, 0.5, ValidationResult(True, {}), 0),
        ValidRoute("b", [], 10.0, 0.5, ValidationResult(True, {}), 0),
    ]
    ranked = assign_ranks(routes, "shortest")
    assert ranked[0].id == "b"
    assert ranked[0].rank == 1