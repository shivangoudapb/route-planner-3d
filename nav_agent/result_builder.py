from __future__ import annotations

from typing import Any

from nav_agent.types import SceneConstraints, ValidRoute, ValidationResult


def route_to_dict(route: ValidRoute) -> dict[str, Any]:
    return {
        "id": route.id,
        "rank": route.rank,
        "waypoints": [list(p) for p in route.waypoints],
        "length_m": route.length_m,
        "min_clearance_m": route.min_clearance_m,
        "validation": {
            "status": "valid",
            "checks": {
                "obstacle_clearance": True,
                "bounds": True,
                "altitude": True,
                "distance": True,
            },
        },
    }


def rejected_to_dict(
    route_id: str | None, waypoints: list, validation: ValidationResult
) -> dict[str, Any]:
    return {
        "id": route_id,
        "waypoints": [list(p) for p in waypoints],
        "failed_checks": validation.failed_checks,
    }


def build_result(
    *,
    scene_id: str,
    request: str,
    status: str,
    preference: str | None,
    constraints: SceneConstraints | None,
    routes: list[ValidRoute],
    recommended_route_id: str | None,
    attempts: int,
    explanation: str,
    rejected: list[dict] | None = None,
    shortfall: dict | None = None,
    error: dict | None = None,
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "schema_version": "1.0",
        "scene_id": scene_id,
        "request": request,
        "status": status,
        "preference": preference,
        "constraints_applied": constraints.to_constraints_applied() if constraints else None,
        "routes": [route_to_dict(r) for r in routes],
        "recommended_route_id": recommended_route_id,
        "attempts": attempts,
        "max_attempts": 12,
        "explanation": explanation,
    }
    if rejected:
        out["rejected_routes"] = rejected
    if shortfall:
        out["shortfall"] = shortfall
    if error:
        out["error"] = error
    return out