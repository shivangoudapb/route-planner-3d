from __future__ import annotations

import math

from nav_agent.types import Point, TOL, Waypoints


def euclidean(a: Point, b: Point) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def round3(x: float) -> float:
    return round(x + 0.0, 3)


def lerp(a: Point, b: Point, t: float) -> Point:
    return (
        a[0] + t * (b[0] - a[0]),
        a[1] + t * (b[1] - a[1]),
        a[2] + t * (b[2] - a[2]),
    )


def point_in_bounds(p: Point, bmin: Point, bmax: Point) -> bool:
    return (
        bmin[0] - TOL <= p[0] <= bmax[0] + TOL
        and bmin[1] - TOL <= p[1] <= bmax[1] + TOL
        and bmin[2] - TOL <= p[2] <= bmax[2] + TOL
    )


def point_aabb_distance(p: Point, box_min: Point, box_max: Point) -> float:
    dx = max(box_min[0] - p[0], 0.0, p[0] - box_max[0])
    dy = max(box_min[1] - p[1], 0.0, p[1] - box_max[1])
    dz = max(box_min[2] - p[2], 0.0, p[2] - box_max[2])
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def segment_aabb_distance(p0: Point, p1: Point, box_min: Point, box_max: Point) -> float:
    """Minimum distance from a closed segment to an axis-aligned box."""
    d0 = point_aabb_distance(p0, box_min, box_max)
    d1 = point_aabb_distance(p1, box_min, box_max)
    best = min(d0, d1)
    if best <= TOL:
        return 0.0
    seg_len = euclidean(p0, p1)
    steps = max(2, int(seg_len / 0.005) + 1)
    for i in range(1, steps):
        t = i / steps
        p = lerp(p0, p1, t)
        best = min(best, point_aabb_distance(p, box_min, box_max))
        if best <= TOL:
            return 0.0
    return best


def segment_min_clearance(
    p0: Point, p1: Point, obstacles: list[tuple[Point, Point]]
) -> float:
    if not obstacles:
        return float("inf")
    return min(segment_aabb_distance(p0, p1, omin, omax) for omin, omax in obstacles)


def path_length(waypoints: Waypoints) -> float:
    total = 0.0
    for i in range(len(waypoints) - 1):
        total += euclidean(waypoints[i], waypoints[i + 1])
    return total


def sample_segment(p0: Point, p1: Point, step: float) -> list[Point]:
    length = euclidean(p0, p1)
    if length <= TOL:
        return [p0]
    points = [p0]
    n = max(1, int(length / step))
    for i in range(1, n + 1):
        t = min(1.0, i * step / length) if length > 0 else 1.0
        if t >= 1.0 - TOL:
            points.append(p1)
            break
        points.append(lerp(p0, p1, t))
    if points[-1] != p1:
        points.append(p1)
    return points


def sample_path(waypoints: Waypoints, step: float) -> list[Point]:
    out: list[Point] = []
    for i in range(len(waypoints) - 1):
        seg_pts = sample_segment(waypoints[i], waypoints[i + 1], step)
        if out:
            seg_pts = seg_pts[1:]
        out.extend(seg_pts)
    return out