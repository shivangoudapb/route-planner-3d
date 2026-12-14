from __future__ import annotations

import json
import re
from pathlib import Path

from nav_agent.scene import constraints_from_scene, load_case_by_name, load_scene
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


def apply_request_to_session(session: dict, request: str, default_scene: Path) -> dict:
    """Merge natural-language constraint updates into session. Deterministic heuristics."""
    text = request.lower()
    scene_dir = Path(session.get("scene_dir", default_scene.parent))

    case_match = re.search(r"case\s+([abc])\b", text)
    if case_match:
        case_scene = load_case_by_name(scene_dir, case_match.group(1))
        session["scene_id"] = case_scene.scene_id
        session["obstacles"] = [
            {"id": o.id, "min": list(o.min), "max": list(o.max)} for o in case_scene.obstacles
        ]

    alt_match = re.search(r"altitude(?:\s+cap)?\s+(?:to\s+)?(\d+(?:\.\d+)?)\s*m", text)
    if alt_match:
        session["max_altitude"] = float(alt_match.group(1))

    if "limit altitude" in text:
        m = re.search(r"limit altitude to (\d+(?:\.\d+)?)", text)
        if m:
            session["max_altitude"] = float(m.group(1))

    if "greatest clearance" in text or "maximum clearance" in text:
        session["preference"] = "clearance"
    if "shortest" in text and "recommend" in text:
        session["preference"] = "shortest"
    if "find three routes" in text and "clearance" not in text:
        if "shortest" in text:
            session["preference"] = "shortest"

    return session


def merge_scene_and_session(scene_path: Path, session_path: Path | None) -> SceneConstraints:
    scene = load_scene(scene_path)
    if session_path is None or not session_path.is_file():
        return scene
    data = load_session(session_path)
    if not data:
        return scene
    base = dict_to_constraints({**session_from_scene(scene, scene_path.parent), **data})
    return base