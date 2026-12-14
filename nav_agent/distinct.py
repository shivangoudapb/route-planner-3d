from __future__ import annotations

from nav_agent.geometry import euclidean, sample_path
from nav_agent.types import SAMPLE_STEP_M, Waypoints

DISTINCT_MIN_M = 1.5


def _has_point_far_from_all(points_a: list[tuple[float, float, float]], points_b: list[tuple[float, float, float]]) -> bool:
    for p in points_a:
        if all(euclidean(p, q) >= DISTINCT_MIN_M for q in points_b):
            return True
    return False


def routes_distinct(w1: Waypoints, w2: Waypoints) -> bool:
    pa = sample_path(w1, SAMPLE_STEP_M)
    pb = sample_path(w2, SAMPLE_STEP_M)
    return _has_point_far_from_all(pa, pb) and _has_point_far_from_all(pb, pa)


def filter_distinct(routes: list[Waypoints]) -> list[Waypoints]:
    kept: list[Waypoints] = []
    for w in routes:
        if all(routes_distinct(w, k) for k in kept):
            kept.append(w)
    return kept