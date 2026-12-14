from __future__ import annotations

from nav_agent.geometry import point_aabb_distance
from nav_agent.types import SceneConstraints, TOL
from nav_agent.validate import validate_waypoints


def start_or_goal_invalid(constraints: SceneConstraints) -> str | None:
    bmin, bmax = constraints.bounds_min, constraints.bounds_max
    for name, p in (("start", constraints.start), ("goal", constraints.goal)):
        if p[2] > constraints.max_altitude + TOL:
            return f"{name} altitude {p[2]} exceeds max_altitude {constraints.max_altitude}."
        for i, (lo, hi) in enumerate(zip(bmin, bmax)):
            if p[i] < lo - TOL or p[i] > hi + TOL:
                return f"{name} is outside bounds on axis {i}."
        for obs in constraints.obstacles:
            if point_aabb_distance(p, obs.min, obs.max) + TOL < constraints.clearance:
                return f"{name} violates clearance {constraints.clearance} m from obstacle {obs.id}."
    return None


def wall_separates_start_goal(constraints: SceneConstraints) -> str | None:
    sx, gx = constraints.start[0], constraints.goal[0]
    if (sx < constraints.bounds_min[0] and gx < constraints.bounds_min[0]) or (
        sx > constraints.bounds_max[0] and gx > constraints.bounds_max[0]
    ):
        return None
    if (sx - gx) * (constraints.start[1] - constraints.goal[1]) == 0 and sx == gx:
        pass
    ymin, ymax = constraints.bounds_min[1], constraints.bounds_max[1]
    zmin, zmax = constraints.bounds_min[2], constraints.bounds_max[2]
    clear = constraints.clearance

    for obs in constraints.obstacles:
        ox0, oy0, oz0 = obs.min
        ox1, oy1, oz1 = obs.max
        if oy0 <= ymin + TOL and oy1 >= ymax - TOL and oz0 <= zmin + TOL and oz1 >= zmax - TOL:
            wall_x0, wall_x1 = ox0 - clear, ox1 + clear
            if sx < wall_x0 and gx > wall_x1:
                return (
                    f"Obstacle {obs.id} with clearance inflation spans y–z cross-section; "
                    f"start x={sx} and goal x={gx} cannot be connected inside bounds."
                )
            if gx < wall_x0 and sx > wall_x1:
                return (
                    f"Obstacle {obs.id} with clearance inflation spans y–z cross-section; "
                    f"start x={sx} and goal x={gx} cannot be connected inside bounds."
                )
    return None


def check_infeasibility(constraints: SceneConstraints) -> tuple[str, str] | None:
    """Return (code, reason) when proven infeasible."""
    sg = start_or_goal_invalid(constraints)
    if sg:
        return ("START_OR_GOAL_INVALID", sg)
    wall = wall_separates_start_goal(constraints)
    if wall:
        return ("WALL_SEPARATES_START_GOAL", wall)
    direct = [constraints.start, constraints.goal]
    v = validate_waypoints(constraints, direct)
    if not v.valid and wall_separates_start_goal(constraints) is None:
        pass
    return None