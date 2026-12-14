from __future__ import annotations

import json
from pathlib import Path

from nav_agent.types import Obstacle, SceneConstraints


def load_scene(path: str | Path) -> SceneConstraints:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    obstacles = [
        Obstacle(id=o["id"], min=tuple(o["min"]), max=tuple(o["max"]))  # type: ignore[arg-type]
        for o in data["obstacles"]
    ]
    return SceneConstraints(
        scene_id=data["id"],
        bounds_min=tuple(data["bounds"]["min"]),  # type: ignore[arg-type]
        bounds_max=tuple(data["bounds"]["max"]),  # type: ignore[arg-type]
        start=tuple(data["start"]),  # type: ignore[arg-type]
        goal=tuple(data["goal"]),  # type: ignore[arg-type]
        max_altitude=float(data["max_altitude"]),
        max_distance=float(data["max_distance"]),
        clearance=float(data["clearance"]),
        obstacles=obstacles,
        preference=data.get("preference", "shortest"),
    )


def load_case_by_name(scene_dir: Path, case_name: str) -> SceneConstraints:
    """Resolve 'case B' / 'B' to case_b.json in scene_dir."""
    name = case_name.strip().lower().replace(" ", "_")
    if name.startswith("case_"):
        fname = f"{name}.json"
    else:
        fname = f"case_{name}.json"
    path = scene_dir / fname
    if not path.is_file():
        raise FileNotFoundError(f"No scene file {path}")
    return load_scene(path)


def constraints_from_scene(scene: SceneConstraints, **overrides) -> SceneConstraints:
    return SceneConstraints(
        scene_id=overrides.get("scene_id", scene.scene_id),
        bounds_min=overrides.get("bounds_min", scene.bounds_min),
        bounds_max=overrides.get("bounds_max", scene.bounds_max),
        start=overrides.get("start", scene.start),
        goal=overrides.get("goal", scene.goal),
        max_altitude=overrides.get("max_altitude", scene.max_altitude),
        max_distance=overrides.get("max_distance", scene.max_distance),
        clearance=overrides.get("clearance", scene.clearance),
        obstacles=overrides.get("obstacles", scene.obstacles),
        preference=overrides.get("preference", scene.preference),
    )