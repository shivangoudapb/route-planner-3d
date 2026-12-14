from __future__ import annotations

from nav_agent.types import Point, SceneConstraints, Waypoints

STRATEGIES = (
    "direct",
    "detour_pos_y",
    "detour_neg_y",
    "detour_pos_z",
    "detour_pos_y_high",
    "detour_neg_z",
    "corridor_y_mid",
    "detour_wide_pos_y",
    "detour_wide_neg_y",
)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _obstacle_bbox(obstacles: list, idx: int = 0) -> tuple[Point, Point]:
    o = obstacles[idx]
    return o.min, o.max


def _arc_detour(
    constraints: SceneConstraints,
    obs_min: Point,
    obs_max: Point,
    y_pass: float | None = None,
    z_pass: float | None = None,
) -> Waypoints:
    """Three-segment bypass: start -> entry corner -> exit corner -> goal (no shared stair waypoints)."""
    clear = constraints.clearance
    start, goal = constraints.start, constraints.goal
    x_left = obs_min[0] - clear
    x_right = obs_max[0] + clear
    x_left = _clamp(x_left, constraints.bounds_min[0], constraints.bounds_max[0])
    x_right = _clamp(x_right, constraints.bounds_min[0], constraints.bounds_max[0])

    if y_pass is not None:
        y_pass = _clamp(y_pass, constraints.bounds_min[1], constraints.bounds_max[1])
        if z_pass is None:
            z = start[2]
        else:
            z = _clamp(z_pass, constraints.bounds_min[2], min(constraints.bounds_max[2], constraints.max_altitude))
        entry = (x_left, y_pass, z)
        exit_ = (x_right, y_pass, z)
        return [start, entry, exit_, goal]

    assert z_pass is not None
    z_pass = _clamp(z_pass, constraints.bounds_min[2], constraints.max_altitude)
    entry = (x_left, start[1], z_pass)
    exit_ = (x_right, goal[1], z_pass)
    return [start, entry, exit_, goal]


def _corridor_y_between_obstacles(constraints: SceneConstraints) -> Waypoints | None:
    if len(constraints.obstacles) < 2:
        return None
    obs = sorted(constraints.obstacles, key=lambda o: o.min[1])
    gap_lo = obs[0].max[1] + constraints.clearance
    gap_hi = obs[1].min[1] - constraints.clearance
    if gap_hi <= gap_lo:
        return None
    y_mid = (gap_lo + gap_hi) / 2.0
    x0 = max(obs[0].min[0], obs[1].min[0]) - constraints.clearance
    x1 = min(obs[0].max[0], obs[1].max[0]) + constraints.clearance
    obs_min = (min(obs[0].min[0], obs[1].min[0]), obs[0].min[1], obs[0].min[2])
    obs_max = (max(obs[0].max[0], obs[1].max[0]), obs[1].max[1], obs[1].max[2])
    return _arc_detour(
        constraints,
        obs_min,
        obs_max,
        y_pass=y_mid,
    )


def generate_for_strategy(constraints: SceneConstraints, strategy: str) -> list[Waypoints]:
    start, goal = constraints.start, constraints.goal
    out: list[Waypoints] = []

    if strategy == "direct":
        out.append([start, goal])
        return out

    if not constraints.obstacles:
        return []

    obs_min, obs_max = _obstacle_bbox(constraints.obstacles)
    clear = constraints.clearance

    if strategy == "corridor_y_mid":
        w = _corridor_y_between_obstacles(constraints)
        if w:
            out.append(w)
        return out

    if strategy == "detour_pos_y":
        out.append(_arc_detour(constraints, obs_min, obs_max, y_pass=obs_max[1] + clear))
    elif strategy == "detour_neg_y":
        out.append(_arc_detour(constraints, obs_min, obs_max, y_pass=obs_min[1] - clear))
    elif strategy == "detour_pos_y_high":
        # Same side passage as detour_pos_y, but at the altitude cap when that
        # is at least 2 m above the cruise height, so the paths can be distinct.
        if constraints.max_altitude >= start[2] + 2.0:
            out.append(
                _arc_detour(
                    constraints,
                    obs_min,
                    obs_max,
                    y_pass=obs_max[1] + clear,
                    z_pass=constraints.max_altitude,
                )
            )
    elif strategy == "detour_pos_z":
        z = obs_max[2] + clear
        if z <= constraints.max_altitude + 1e-6:
            out.append(_arc_detour(constraints, obs_min, obs_max, z_pass=z))
    elif strategy == "detour_neg_z":
        z = max(obs_min[2] - clear, constraints.bounds_min[2])
        out.append(_arc_detour(constraints, obs_min, obs_max, z_pass=z))
    elif strategy == "detour_wide_pos_y":
        y = min(obs_max[1] + clear + 0.8, constraints.bounds_max[1])
        out.append(_arc_detour(constraints, obs_min, obs_max, y_pass=y))
    elif strategy == "detour_wide_neg_y":
        y = max(obs_min[1] - clear - 0.8, constraints.bounds_min[1])
        out.append(_arc_detour(constraints, obs_min, obs_max, y_pass=y))

    return out


def strategy_batches() -> list[list[str]]:
    return [
        ["direct", "detour_pos_y", "detour_neg_y", "detour_pos_z"],
        ["detour_neg_z", "corridor_y_mid", "detour_wide_pos_y", "detour_wide_neg_y"],
        ["detour_pos_y", "detour_neg_y"],
        ["detour_pos_z", "detour_wide_pos_y"],
        ["detour_neg_z", "detour_wide_neg_y"],
        ["corridor_y_mid"],
        ["detour_pos_y", "detour_pos_z"],
        ["detour_neg_y", "detour_neg_z"],
        ["detour_wide_pos_y", "detour_wide_neg_y"],
        ["direct"],
        ["corridor_y_mid", "detour_pos_z"],
        ["detour_neg_y", "detour_pos_z"],
    ]