from __future__ import annotations

import json
import os
from pathlib import Path

from nav_agent.llm.factory import create_llm_client
from nav_agent.logging_util import EventLog
from nav_agent.planner import build_from_state, finalize_with_request
from nav_agent.result_builder import build_result
from nav_agent.scene import load_scene
from nav_agent.session import load_session, save_session, session_from_scene
from nav_agent.prompts import SYSTEM_PROMPT
from nav_agent.tools import TOOL_SPECS, ToolContext, _public_session

MAX_TOOL_RETRIES = 3
MAX_LLM_RETRIES = 3
MAX_MODEL_TURNS = 20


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
    session["scene_dir"] = str(scene_dir.resolve())

    context = ToolContext(session, log)
    try:
        llm = create_llm_client()
    except Exception as exc:
        return _llm_error(scene.scene_id, request, str(exc))

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Request: {request}\n\n"
                f"Current constraints:\n{json.dumps(_public_session(session), indent=2)}"
            ),
        },
    ]

    simulate_fail = os.environ.get("NAV_AGENT_SIMULATE_TOOL_FAILURE") == "1"
    fail_remaining = 3 if os.environ.get("NAV_AGENT_STUB_SCRIPT") == "tool_failure" else 0

    for _turn in range(MAX_MODEL_TURNS):
        turn = _chat_with_retries(llm, messages, log)
        if isinstance(turn, dict):
            _save(session_path, context.session)
            return turn

        if not turn.tool_calls:
            log.emit("decision", summary="model returned no tool call")
            break

        messages.append(turn.raw_message)
        for call in turn.tool_calls:
            outcome = _execute_with_retries(
                context,
                call.name,
                call.arguments,
                log,
                simulate_fail=simulate_fail and call.name == "generate_route_candidates",
                fail_remaining=fail_remaining,
            )
            if outcome["error"] is not None:
                outcome["error"]["request"] = request
                _save(session_path, context.session)
                return outcome["error"]
            fail_remaining = outcome["fail_remaining"]
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": outcome["content"]}
            )
            if context.final_result:
                _save(session_path, context.session)
                return finalize_with_request(context.final_result, request)

    log.emit("decision", summary="model stopped before finalize_result; building from tool results")
    if context.infeasible:
        code, reason = context.infeasible
        result = build_result(
            scene_id=context.constraints.scene_id,
            request=request,
            status="infeasible",
            preference=context.constraints.preference,
            constraints=context.constraints,
            routes=[],
            recommended_route_id=None,
            attempts=context.planner_state.attempts,
            explanation=reason,
            shortfall={"kind": "proven", "code": code, "reason": reason},
        )
    else:
        result = finalize_with_request(build_from_state(context.planner_state), request)
    _save(session_path, context.session)
    return result


def _chat_with_retries(llm, messages, log: EventLog):
    last_error = "LLM did not respond"
    for attempt in range(1, MAX_LLM_RETRIES + 1):
        try:
            return llm.chat(messages, TOOL_SPECS)
        except Exception as exc:
            last_error = str(exc)
            log.emit("llm_retry", attempt=attempt, error=last_error)
    scene_id = "unknown"
    request = ""
    for message in messages:
        if message.get("role") == "user":
            request = str(message.get("content") or "")
    return _llm_error(scene_id, request, last_error)


def _execute_with_retries(
    context: ToolContext,
    name: str,
    arguments: dict,
    log: EventLog,
    simulate_fail: bool,
    fail_remaining: int,
) -> dict:
    for attempt in range(1, MAX_TOOL_RETRIES + 1):
        try:
            if simulate_fail and fail_remaining > 0:
                fail_remaining -= 1
                raise RuntimeError("Simulated tool failure")
            content = context.execute(name, arguments)
            return {"content": content, "error": None, "fail_remaining": fail_remaining}
        except Exception as exc:
            log.emit("tool_retry", tool=name, retry=attempt, error=str(exc))
            last_error = str(exc)
    return {
        "content": "",
        "error": build_result(
            scene_id=context.constraints.scene_id,
            request="",
            status="error",
            preference=None,
            constraints=None,
            routes=[],
            recommended_route_id=None,
            attempts=context.planner_state.attempts,
            explanation="A tool failed after 3 tries.",
            error={"code": "TOOL_FAILURE", "message": last_error},
        ),
        "fail_remaining": fail_remaining,
    }


def _llm_error(scene_id: str, request: str, message: str) -> dict:
    return build_result(
        scene_id=scene_id,
        request=request,
        status="error",
        preference=None,
        constraints=None,
        routes=[],
        recommended_route_id=None,
        attempts=0,
        explanation="The language model could not complete the turn.",
        error={"code": "LLM_FAILURE", "message": message},
    )


def _save(session_path: Path | None, session: dict) -> None:
    if session_path is not None:
        save_session(session_path, session)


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
