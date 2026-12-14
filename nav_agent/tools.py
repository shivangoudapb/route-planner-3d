from __future__ import annotations

import json
from typing import Any, Callable

from nav_agent.infeasible import check_infeasibility
from nav_agent.planner import PlannerState, build_from_state
from nav_agent.generate import generate_for_strategy
from nav_agent.generate import strategy_batches
from nav_agent.logging_util import EventLog
from nav_agent.session import apply_request_to_session, dict_to_constraints
from nav_agent.types import SceneConstraints
from nav_agent.validate import validate_waypoints

TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "interpret_request",
            "description": "Parse the user request and update session constraints (preference, altitude, obstacles, case reference).",
            "parameters": {
                "type": "object",
                "properties": {
                    "request_text": {"type": "string", "description": "Natural language request"},
                },
                "required": ["request_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_infeasibility",
            "description": "Prove start/goal invalid or wall blocks corridor. Returns code if infeasible.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_route_candidates",
            "description": "One planning attempt: run strategies and validate candidates. Increments attempt counter.",
            "parameters": {
                "type": "object",
                "properties": {
                    "attempt_index": {
                        "type": "integer",
                        "description": "1-based attempt index into predefined strategy batch",
                    },
                },
                "required": ["attempt_index"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finalize_result",
            "description": "Rank valid routes and produce final status ok/partial/not_found.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


class ToolContext:
    def __init__(
        self,
        constraints: SceneConstraints,
        session: dict,
        scene_dir,
        log: EventLog,
        planner_state: PlannerState | None = None,
    ) -> None:
        self.constraints = constraints
        self.session = session
        self.scene_dir = scene_dir
        self.log = log
        self.planner_state = planner_state or PlannerState(constraints)
        self.infeasible: tuple[str, str] | None = None
        self.final_result: dict | None = None

    def execute(self, name: str, arguments: dict) -> str:
        self.log.emit("tool_call", tool=name, arguments=arguments)
        try:
            out = self._dispatch(name, arguments or {})
        except Exception as exc:
            self.log.emit("tool_failure", tool=name, error=str(exc))
            raise
        self.log.emit("tool_result", tool=name, summary=out[:500] if isinstance(out, str) else str(out)[:500])
        return out

    def _dispatch(self, name: str, arguments: dict) -> str:
        if name == "interpret_request":
            req = arguments.get("request_text", "")
            self.session = apply_request_to_session(self.session, req, self.scene_dir)
            self.constraints = dict_to_constraints(self.session)
            return json.dumps({"scene_id": self.constraints.scene_id, "preference": self.constraints.preference})

        if name == "check_infeasibility":
            inf = check_infeasibility(self.constraints)
            if inf:
                self.infeasible = inf
            return json.dumps({"infeasible": inf})

        if name == "generate_route_candidates":
            idx = int(arguments.get("attempt_index", 1)) - 1
            batches = strategy_batches()
            if idx < 0 or idx >= len(batches):
                return json.dumps({"error": "attempt_index out of range"})
            if self.planner_state.attempts >= 12:
                return json.dumps({"skipped": "max attempts"})
            self.planner_state.attempts += 1
            self.planner_state.constraints = self.constraints
            batch = batches[idx]
            accepted = 0
            for strat in batch:
                for wps in generate_for_strategy(self.constraints, strat):
                    v = validate_waypoints(self.constraints, wps)
                    if not v.valid:
                        continue
                    if self.planner_state.add_valid(wps):
                        accepted += 1
            return json.dumps(
                {
                    "attempt": self.planner_state.attempts,
                    "accepted_this_call": accepted,
                    "valid_total": len(self.planner_state.valid_routes),
                }
            )

        if name == "finalize_result":
            if self.infeasible:
                code, reason = self.infeasible
                from nav_agent.result_builder import build_result

                self.final_result = build_result(
                    scene_id=self.constraints.scene_id,
                    request="",
                    status="infeasible",
                    preference=self.constraints.preference,
                    constraints=self.constraints,
                    routes=[],
                    recommended_route_id=None,
                    attempts=0,
                    explanation=reason,
                    shortfall={"kind": "proven", "code": code, "reason": reason},
                )
            else:
                self.final_result = build_from_state(self.planner_state)
            return json.dumps({"status": self.final_result["status"]})

        raise ValueError(f"Unknown tool: {name}")


def get_handlers() -> dict[str, Callable]:
    return {}