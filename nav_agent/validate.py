from __future__ import annotations

from nav_agent import geometry as geom
from nav_agent.types import Point, SceneConstraints, TOL, ValidationResult, Waypoints


def _obstacle_boxes(constraints: SceneConstraints) -> list[tuple[Point, Point]]:
    return [(o.min, o.max) for o in constraints.obstacles]


def validate_waypoints(constraints: SceneConstraints, waypoints: Waypoints) -> ValidationResult:
    checks = {
        "obstacle_clearance": True,
        "bounds": True,
        "altitude": True,
        "distance": True,
    }
    if len(waypoints) < 2 or len(waypoints) > 30:
        checks["bounds"] = False
        return ValidationResult(False, checks)

    bmin, bmax = constraints.bounds_min, constraints.bounds_max
    clearance = constraints.clearance
    boxes = _obstacle_boxes(constraints)

    if geom.euclidean(waypoints[0], constraints.start) > TOL:
        checks["bounds"] = False
    if geom.euclidean(waypoints[-1], constraints.goal) > TOL:
        checks["bounds"] = False

    min_clear = float("inf")
    length = 0.0

    for i in range(len(waypoints) - 1):
        p0, p1 = waypoints[i], waypoints[i + 1]
        length += geom.euclidean(p0, p1)

        z_max = max(p0[2], p1[2])
        if z_max > constraints.max_altitude + TOL:
            checks["altitude"] = False

        if not geom.point_in_bounds(p0, bmin, bmax) or not geom.point_in_bounds(p1, bmin, bmax):
            checks["bounds"] = False
        else:
            for axis in range(3):
                lo = min(p0[axis], p1[axis])
                hi = max(p0[axis], p1[axis])
                if lo < bmin[axis] - TOL or hi > bmax[axis] + TOL:
                    checks["bounds"] = False

        seg_clear = geom.segment_min_clearance(p0, p1, boxes)
        min_clear = min(min_clear, seg_clear)
        if seg_clear + TOL < clearance:
            checks["obstacle_clearance"] = False

    if length > constraints.max_distance + TOL:
        checks["distance"] = False

    if not boxes:
        min_clear = float("inf")

    valid = all(checks.values())
    return ValidationResult(
        valid=valid,
        checks=checks,
        length_m=geom.round3(length),
        min_clearance_m=geom.round3(min_clear if min_clear != float("inf") else 999.0),
    )