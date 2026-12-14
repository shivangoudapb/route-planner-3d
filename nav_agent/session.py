from __future__ import annotations

import json
from pathlib import Path

from nav_agent.scene import load_case_by_name
from nav_agent.types import Obstacle, SceneConstraints


def session_from_scene(scene: SceneConstraints, scene_dir: Path) -> dict:
    return {
        "scene_dir": str(scene_dir.resolve()),
        "scene_id": scene.scene_id,
        "bounds_min": list(scene.bounds_min),
        "bounds_max": list(scene.bounds_max),
        "start": list(scene.start),
        "goal": list(scene.goal),
        "max_altitude": scene.max_altitude,
        "max_distance": scene.max_distance,
        "clearance": scene.clearance,
        "obstacles": [
            {"id": o.id, "min": list(o.min), "max": list(o.max)} for o in scene.obstacles
        ],
        "preference": scene.preference,
    }


def load_session(path: Path) -> dict | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def save_session(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def dict_to_constraints(data: dict) -> SceneConstraints:
    obstacles = [
        Obstacle(id=o["id"], min=tuple(o["min"]), max=tuple(o["max"]))  # type: ignore[arg-type]
        for o in data["obstacles"]
    ]
    return SceneConstraints(
        scene_id=data["scene_id"],
        bounds_min=tuple(data["bounds_min"]),  # type: ignore[arg-type]
        bounds_max=tuple(data["bounds_max"]),  # type: ignore[arg-type]
        start=tuple(data["start"]),  # type: ignore[arg-type]
        goal=tuple(data["goal"]),  # type: ignore[arg-type]
        max_altitude=float(data["max_altitude"]),
        max_distance=float(data["max_distance"]),
        clearance=float(data["clearance"]),
        obstacles=obstacles,
        preference=data.get("preference", "shortest"),
    )


def apply_constraint_updates(session: dict, updates: dict) -> dict:
    """Apply structured fields. The model decides the fields; this function does not read English."""
    if updates.get("preference") is not None:
        preference = str(updates["preference"])
        if preference not in ("shortest", "clearance"):
            raise ValueError("preference must be shortest or clearance")
        session["preference"] = preference

    for key in ("max_altitude", "max_distance", "clearance"):
        if updates.get(key) is not None:
            session[key] = float(updates[key])

    if updates.get("use_case"):
        scene_dir = Path(session["scene_dir"])
        case_scene = load_case_by_name(scene_dir, str(updates["use_case"]))
        session["scene_id"] = case_scene.scene_id
        session["obstacles"] = [
            {"id": o.id, "min": list(o.min), "max": list(o.max)} for o in case_scene.obstacles
        ]
    return session