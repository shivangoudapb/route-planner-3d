from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

Point = tuple[float, float, float]
Waypoints = list[Point]

TOL = 1e-6
SAMPLE_STEP_M = 0.02


@dataclass
class Obstacle:
    id: str
    min: Point
    max: Point


@dataclass
class SceneConstraints:
    scene_id: str
    bounds_min: Point
    bounds_max: Point
    start: Point
    goal: Point
    max_altitude: float
    max_distance: float
    clearance: float
    obstacles: list[Obstacle]
    preference: str  # shortest | clearance

    @property
    def obstacle_ids(self) -> list[str]:
        return [o.id for o in self.obstacles]

    def to_constraints_applied(self) -> dict[str, Any]:
        return {
            "start": list(self.start),
            "goal": list(self.goal),
            "max_altitude": self.max_altitude,
            "max_distance": self.max_distance,
            "clearance": self.clearance,
            "obstacle_ids": self.obstacle_ids,
        }


@dataclass
class ValidationResult:
    valid: bool
    checks: dict[str, bool]
    length_m: float = 0.0
    min_clearance_m: float = 0.0

    @property
    def failed_checks(self) -> list[str]:
        return [k for k, v in self.checks.items() if not v]


@dataclass
class ValidRoute:
    id: str
    waypoints: Waypoints
    length_m: float
    min_clearance_m: float
    validation: ValidationResult
    rank: int = 0