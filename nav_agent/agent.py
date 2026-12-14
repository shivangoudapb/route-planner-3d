from __future__ import annotations

import json
import os
from pathlib import Path

from nav_agent.llm.factory import create_llm_client
from nav_agent.logging_util import EventLog
from nav_agent.planner import finalize_with_request
from nav_agent.result_builder import build_result
from nav_agent.scene import load_scene
from nav_agent.session import dict_to_constraints, load_session, save_session, session_from_scene, apply_request_to_session
from nav_agent.tools import TOOL_SPECS, ToolContext


MAX_TOOL_RETRIES = 3


def run_agent(
    scene_path: Path,
    request: str,
    session_path: Path | None,
    log: EventLog,
) -> dict:
    scene = load_scene(scene_path)
    scene_dir = scene_path.parent

    if session_path and session_path.is_file():
        session = load_session(session_path) or session_from_scene(scene, scene_dir)
    else:
        session = session_from_scene(scene, scene_dir)

    session = apply_request_to_session(session, request, scene_path)
    constraints = dict_to_constraints(session)

    if session_path:
        save_session(session_path, session)

    ctx = ToolContext(constraints, session, scene_path, log)
    llm = create_llm_client()

    try:
        planned = llm.plan_tool_calls(
            request, TOOL_SPECS, {"scene_id": constraints.scene_id}
        )
    except Exception as exc:
        log.emit("llm_failure", error=str(exc))
        return build_result(
            scene_id=constraints.scene_id,
            request=request,
            status="error",
            preference=None,
            constraints=None,
            routes=[],
            recommended_route_id=None,
            attempts=0,
            explanation="LLM could not plan tool calls.",
            error={"code": "LLM_FAILURE", "message": str(exc)},
        )

    simulate_fail = os.environ.get("NAV_AGENT_SIMULATE_TOOL_FAILURE") == "1"
    fail_tool = "generate_route_candidates"
    fail_remaining = 3 if os.environ.get("NAV_AGENT_STUB_SCRIPT") == "tool_failure" else 0

    for step in planned:
        name = step["name"]
        args = step.get("arguments") or {}
        retries = 0
        while True:
            try:
                if simulate_fail and name == fail_tool and fail_remaining > 0:
                    fail_remaining -= 1
                    raise RuntimeError("Simulated tool failure")
                result_str = ctx.execute(name, args)
                if name == "check_infeasibility":
                    data = json.loads(result_str)
                    if data.get("infeasible"):
                        ctx.infeasible = tuple(data["infeasible"])
                        ctx.execute("finalize_result", {})
                        return finalize_with_request(ctx.final_result, request)
                if name == "finalize_result" and ctx.final_result:
                    return finalize_with_request(ctx.final_result, request)
                break
            except Exception as exc:
                retries += 1
                log.emit("tool_retry", tool=name, retry=retries, error=str(exc))
                if retries >= MAX_TOOL_RETRIES:
                    return build_result(
                        scene_id=constraints.scene_id,
                        request=request,
                        status="error",
                        preference=None,
                        constraints=None,
                        routes=[],
                        recommended_route_id=None,
                        attempts=ctx.planner_state.attempts,
                        explanation="Tool failed after retries.",
                        error={"code": "TOOL_FAILURE", "message": str(exc)},
                    )

    if ctx.final_result:
        return finalize_with_request(ctx.final_result, request)

    # Agent ended without finalize — build from planner state
    from nav_agent.planner import build_from_state

    result = build_from_state(ctx.planner_state)
    return finalize_with_request(result, request)


def run_with_malformed(scene_path: Path, request: str) -> dict:
    return build_result(
        scene_id="?",
        request=request,
        status="error",
        preference=None,
        constraints=None,
        routes=[],
        recommended_route_id=None,
        attempts=0,
        explanation="Malformed scene input.",
        error={"code": "MALFORMED_INPUT", "message": f"Cannot load scene {scene_path}"},
    )