from __future__ import annotations

import json
from pathlib import Path

from nav_agent.generate import STRATEGIES, generate_for_strategy
from nav_agent.infeasible import check_infeasibility
from nav_agent.logging_util import EventLog
from nav_agent.planner import PlannerState, build_from_state
from nav_agent.result_builder import build_result
from nav_agent.session import apply_constraint_updates, dict_to_constraints
from nav_agent.types import SceneConstraints
from nav_agent.validate import validate_waypoints

_STRATEGY_LIST = ", ".join(STRATEGIES)

TOOL_SPECS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "update_constraints",
            "description": (
                "Change only the constraints the user asked to change. "
                "use_case loads obstacles from case_<letter>.json in the scene folder "
                "and sets scene_id to that case. Other constraints stay as they are."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "preference": {"type": "string", "enum": ["shortest", "clearance"]},
                    "max_altitude": {"type": "number"},
                    "max_distance": {"type": "number"},
                    "clearance": {"type": "number"},
                    "use_case": {
                        "type": "string",
                        "description": "Case letter, for example B, to load that case's obstacles.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_infeasibility",
            "description": (
                "Check whether start or goal is illegal, or a wall blocks every path. "
                "If infeasible is not null, call finalize_result and do not generate routes."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_route_candidates",
            "description": (
                "One planning attempt. Builds candidates for one strategy and validates them. "
                f"strategy must be one of: {_STRATEGY_LIST}."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "strategy": {"type": "string", "enum": list(STRATEGIES)},
                },
                "required": ["strategy"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finalize_result",
            "description": "Rank the valid routes and write the final status.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


class ToolContext:
    def __init__(self, session: dict, log: EventLog) -> None:
        self.session = session
        self.log = log
        self.constraints = dict_to_constraints(session)
        self.planner_state = PlannerState(self.constraints)
        self.infeasible: tuple[str, str] | None = None
        self.final_result: dict | None = None

    def execute(self, name: str, arguments: dict) -> str:
        self.log.emit("tool_call", tool=name, arguments=arguments)
        try:
            out = self._dispatch(name, arguments or {})
        except Exception as exc:
            self.log.emit("tool_failure", tool=name, error=str(exc))
            raise
        self.log.emit("tool_result", tool=name, summary=out[:800])
        return out

    def _dispatch(self, name: str, arguments: dict) -> str:
        if name == "update_constraints":
            return self._update(arguments)
        if name == "check_infeasibility":
            return self._check()
        if name == "generate_route_candidates":
            return self._generate(arguments)
        if name == "finalize_result":
            return self._finalize()
        raise ValueError(f"Unknown tool: {name}")

    def _update(self, arguments: dict) -> str:
        preference = arguments.get("preference")
        if preference is not None and preference not in ("shortest", "clearance"):
            return json.dumps({"error": "preference must be shortest or clearance"})
        geometry_changed = any(
            arguments.get(key) is not None
            for key in ("max_altitude", "max_distance", "clearance", "use_case")
        )
        try:
            apply_constraint_updates(self.session, arguments)
        except (ValueError, FileNotFoundError, OSError) as exc:
            return json.dumps({"error": str(exc)})
        self.constraints = dict_to_constraints(self.session)
        if geometry_changed:
            self.planner_state = PlannerState(self.constraints)
            self.infeasible = None
        else:
            self.planner_state.constraints = self.constraints
        return json.dumps({"constraints": _public_session(self.session)})

    def _check(self) -> str:
        found = check_infeasibility(self.constraints)
        self.infeasible = found
        if found is None:
            return json.dumps({"infeasible": None})
        return json.dumps({"infeasible": {"code": found[0], "reason": found[1]}})

    def _generate(self, arguments: dict) -> str:
        strategy = arguments.get("strategy")
        if strategy not in STRATEGIES:
            return json.dumps(
                {
                    "error": f"Unknown strategy {strategy!r}. Use one of: {_STRATEGY_LIST}.",
                    "valid_total": len(self.planner_state.valid_routes),
                    "strategies_tried": sorted(self.planner_state.strategies_tried),
                    "attempt": self.planner_state.attempts,
                }
            )
        if self.planner_state.attempts >= 12:
            return json.dumps(
                {
                    "skipped": "12 planning attempts already used",
                    "valid_total": len(self.planner_state.valid_routes),
                    "strategies_tried": sorted(self.planner_state.strategies_tried),
                    "attempt": self.planner_state.attempts,
                }
            )

        self.planner_state.attempts += 1
        self.planner_state.constraints = self.constraints
        self.planner_state.strategies_tried.add(strategy)
        accepted = 0
        failed: list[str] = []
        for waypoints in generate_for_strategy(self.constraints, strategy):
            validation = validate_waypoints(self.constraints, waypoints)
            if not validation.valid:
                failed.extend(validation.failed_checks)
                self.planner_state.add_valid(waypoints)
                continue
            before = len(self.planner_state.valid_routes)
            self.planner_state.add_valid(waypoints)
            if len(self.planner_state.valid_routes) > before:
                accepted += 1
        return json.dumps(
            {
                "strategy": strategy,
                "attempt": self.planner_state.attempts,
                "accepted_this_call": accepted,
                "valid_total": len(self.planner_state.valid_routes),
                "failed_checks": sorted(set(failed)),
                "strategies_tried": sorted(self.planner_state.strategies_tried),
            }
        )

    def _finalize(self) -> str:
        unused = [name for name in STRATEGIES if name not in self.planner_state.strategies_tried]
        if (
            self.infeasible is None
            and len(self.planner_state.valid_routes) < 3
            and self.planner_state.attempts < 12
            and unused
        ):
            return json.dumps(
                {
                    "error": "Fewer than 3 valid routes, and unused strategies remain.",
                    "valid_total": len(self.planner_state.valid_routes),
                    "unused_strategies": unused,
                    "attempt": self.planner_state.attempts,
                }
            )
        if self.infeasible:
            code, reason = self.infeasible
            self.final_result = build_result(
                scene_id=self.constraints.scene_id,
                request="",
                status="infeasible",
                preference=self.constraints.preference,
                constraints=self.constraints,
                routes=[],
                recommended_route_id=None,
                attempts=self.planner_state.attempts,
                explanation=reason,
                shortfall={"kind": "proven", "code": code, "reason": reason},
            )
        else:
            self.final_result = build_from_state(self.planner_state)
        return json.dumps({"status": self.final_result["status"]})


def _public_session(session: dict) -> dict:
    return {
        "scene_id": session["scene_id"],
        "start": session["start"],
        "goal": session["goal"],
        "bounds_min": session["bounds_min"],
        "bounds_max": session["bounds_max"],
        "max_altitude": session["max_altitude"],
        "max_distance": session["max_distance"],
        "clearance": session["clearance"],
        "preference": session["preference"],
        "obstacle_ids": [item["id"] for item in session["obstacles"]],
        "obstacles": session["obstacles"],
    }
