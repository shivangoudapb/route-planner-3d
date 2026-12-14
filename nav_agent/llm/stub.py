"""Offline stand-in for the model. Used only when LLM_PROVIDER=stub.

It returns one tool call per turn, using the same message list as the live client.
The phrase matching here is the test double for the model. Production runs do not use this file.
"""

from __future__ import annotations

import json
import os
import re

from nav_agent.generate import STRATEGIES


class StubLLMClient:
    def chat(self, messages: list[dict], tools: list) -> "ChatTurn":
        if os.environ.get("NAV_AGENT_STUB_SCRIPT") == "tool_failure":
            return _turn("generate_route_candidates", {"strategy": "direct"})

        names, last_payload = _history(messages)
        request = _user_text(messages)
        updates = _updates_for_test_double(request)

        if updates and "update_constraints" not in names:
            return _turn("update_constraints", updates)
        if "check_infeasibility" not in names:
            return _turn("check_infeasibility", {})
        if isinstance(last_payload, dict) and last_payload.get("infeasible"):
            return _turn("finalize_result", {})

        valid_total = 0
        attempts = 0
        tried: list[str] = []
        if isinstance(last_payload, dict):
            valid_total = int(last_payload.get("valid_total") or 0)
            attempts = int(last_payload.get("attempt") or 0)
            tried = list(last_payload.get("strategies_tried") or [])

        if valid_total >= 3 or attempts >= 12 or set(STRATEGIES).issubset(set(tried)):
            return _turn("finalize_result", {})

        for name in STRATEGIES:
            if name not in tried:
                return _turn("generate_route_candidates", {"strategy": name})
        return _turn("finalize_result", {})


def _turn(name: str, arguments: dict) -> "ChatTurn":
    call_id = f"stub-{name}"
    raw = {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": call_id,
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }
    return ChatTurn(content="", tool_calls=[ToolCall(call_id, name, arguments)], raw_message=raw)


def _user_text(messages: list[dict]) -> str:
    for message in messages:
        if message.get("role") == "user":
            return str(message.get("content") or "")
    return ""


def _history(messages: list[dict]) -> tuple[list[str], dict | None]:
    names: list[str] = []
    last_payload = None
    for message in messages:
        if message.get("role") == "assistant":
            for call in message.get("tool_calls") or []:
                fn = call.get("function") or {}
                if fn.get("name"):
                    names.append(fn["name"])
        if message.get("role") == "tool":
            try:
                last_payload = json.loads(message.get("content") or "null")
            except json.JSONDecodeError:
                last_payload = None
    return names, last_payload if isinstance(last_payload, dict) else None


def _updates_for_test_double(text: str) -> dict:
    """Read the assignment's sample sentences the way a model is expected to."""
    updates: dict = {}
    low = text.lower()
    case_match = re.search(r"case\s+([a-z])\b", low)
    if case_match:
        updates["use_case"] = case_match.group(1).upper()
    altitude = re.search(r"altitude(?:\s+cap)?\s+(?:to\s+)?(\d+(?:\.\d+)?)", low)
    if altitude:
        updates["max_altitude"] = float(altitude.group(1))
    if "clearance" in low and ("greatest" in low or "maximum" in low):
        updates["preference"] = "clearance"
    elif "shortest" in low:
        updates["preference"] = "shortest"
    return updates


class ToolCall:
    def __init__(self, call_id: str, name: str, arguments: dict) -> None:
        self.id = call_id
        self.name = name
        self.arguments = arguments


class ChatTurn:
    def __init__(self, content: str, tool_calls: list[ToolCall], raw_message: dict) -> None:
        self.content = content
        self.tool_calls = tool_calls
        self.raw_message = raw_message
