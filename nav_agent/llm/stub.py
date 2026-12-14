from __future__ import annotations

import json
import os


class StubLLMClient:
    """Scripted tool-call sequence for offline tests and CI."""

    def plan_tool_calls(self, request: str, tool_specs: list, context: dict) -> list[dict]:
        if os.environ.get("NAV_AGENT_STUB_SCRIPT") == "tool_failure":
            return [
                {"name": "interpret_request", "arguments": {"request_text": request}},
                {"name": "check_infeasibility", "arguments": {}},
                {"name": "generate_route_candidates", "arguments": {"attempt_index": 1}},
                {"name": "finalize_result", "arguments": {}},
            ]

        calls = [
            {"name": "interpret_request", "arguments": {"request_text": request}},
            {"name": "check_infeasibility", "arguments": {}},
        ]
        inf_hint = context.get("preload_infeasible")
        if inf_hint:
            calls.append({"name": "finalize_result", "arguments": {}})
            return calls

        for i in range(1, 13):
            calls.append(
                {"name": "generate_route_candidates", "arguments": {"attempt_index": i}}
            )
        calls.append({"name": "finalize_result", "arguments": {}})
        return calls