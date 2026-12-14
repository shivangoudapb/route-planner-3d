from __future__ import annotations

from nav_agent.distinct import routes_distinct
from nav_agent.generate import STRATEGIES, generate_for_strategy, strategy_batches
from nav_agent.infeasible import check_infeasibility
from nav_agent.logging_util import EventLog
from nav_agent.rank import assign_ranks
from nav_agent.result_builder import build_result, rejected_to_dict
from nav_agent.types import SceneConstraints, ValidRoute
from nav_agent.validate import validate_waypoints


class PlannerState:
    def __init__(self, constraints: SceneConstraints) -> None:
        self.constraints = constraints
        self.valid_routes: list[ValidRoute] = []
        self.rejected: list[dict] = []
        self.attempts = 0
        self.route_counter = 0
        self.strategies_tried: set[str] = set()

    def add_valid(self, waypoints) -> bool:
        wps = [tuple(p) for p in waypoints]
        v = validate_waypoints(self.constraints, wps)
        if not v.valid:
            self.rejected.append(
                rejected_to_dict(f"X{len(self.rejected)+1}", wps, v)
            )
            return False
        for existing in self.valid_routes:
            if not routes_distinct(wps, existing.waypoints):
                return False
        self.route_counter += 1
        self.valid_routes.append(
            ValidRoute(
                id=f"R{self.route_counter}",
                waypoints=wps,
                length_m=v.length_m,
                min_clearance_m=v.min_clearance_m,
                validation=v,
            )
        )
        return True


def build_from_state(state: PlannerState) -> dict:
    constraints = state.constraints
    ranked = assign_ranks(state.valid_routes, constraints.preference)
    n = len(ranked)
    pref = constraints.preference

    if n >= 3:
        best = ranked[0]
        expl = (
            f"{best.id} is the best under preference {pref}: length {best.length_m} m, "
            f"min clearance {best.min_clearance_m} m."
        )
        return build_result(
            scene_id=constraints.scene_id,
            request="",
            status="ok",
            preference=pref,
            constraints=constraints,
            routes=ranked[:3],
            recommended_route_id=ranked[0].id,
            attempts=state.attempts,
            explanation=expl,
            rejected=state.rejected[:5] if state.rejected else None,
        )

    if n >= 1:
        best = ranked[0]
        all_tried = set(STRATEGIES).issubset(state.strategies_tried)
        if all_tried:
            kind = "proven"
            code = "FEWER_DISTINCT_ROUTES_EXIST"
        else:
            kind = "budget_exhausted"
            code = "SEARCH_BUDGET_EXHAUSTED"
        reason = (
            f"Only {n} distinct valid route(s) found after {state.attempts} attempt(s); "
            f"best length {best.length_m} m, clearance {best.min_clearance_m} m."
        )
        return build_result(
            scene_id=constraints.scene_id,
            request="",
            status="partial",
            preference=pref,
            constraints=constraints,
            routes=ranked,
            recommended_route_id=best.id,
            attempts=state.attempts,
            explanation=reason,
            rejected=state.rejected[:5] if state.rejected else None,
            shortfall={"kind": kind, "code": code, "reason": reason},
        )

    reason = f"No valid route after {state.attempts} planning attempt(s)."
    return build_result(
        scene_id=constraints.scene_id,
        request="",
        status="not_found",
        preference=pref,
        constraints=constraints,
        routes=[],
        recommended_route_id=None,
        attempts=state.attempts,
        explanation=reason,
        rejected=state.rejected[:5] if state.rejected else None,
        shortfall={
            "kind": "budget_exhausted",
            "code": "SEARCH_BUDGET_EXHAUSTED",
            "reason": reason,
        },
    )


def run_planner(constraints: SceneConstraints, log: EventLog | None = None) -> dict:
    state = PlannerState(constraints)
    inf = check_infeasibility(constraints)
    if inf:
        code, reason = inf
        if log:
            log.emit("infeasibility_proven", code=code, reason=reason)
        return build_result(
            scene_id=constraints.scene_id,
            request="",
            status="infeasible",
            preference=constraints.preference,
            constraints=constraints,
            routes=[],
            recommended_route_id=None,
            attempts=0,
            explanation=reason,
            shortfall={"kind": "proven", "code": code, "reason": reason},
        )

    for batch in strategy_batches():
        if state.attempts >= 12 or len(state.valid_routes) >= 3:
            break
        state.attempts += 1
        if log:
            log.emit("planning_attempt", attempt=state.attempts, strategies=batch)
        for strat in batch:
            for wps in generate_for_strategy(constraints, strat):
                v = validate_waypoints(constraints, wps)
                if not v.valid:
                    state.rejected.append(
                        rejected_to_dict(f"X{len(state.rejected)+1}", wps, v)
                    )
                    continue
                if state.add_valid(wps):
                    if log:
                        log.emit("route_accepted", route_id=state.valid_routes[-1].id, strategy=strat)

    return build_from_state(state)


def finalize_with_request(result: dict, request: str) -> dict:
    result["request"] = request
    return result