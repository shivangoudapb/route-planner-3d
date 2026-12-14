from __future__ import annotations

import json
import os
import urllib.request


class OpenAICompatClient:
    def plan_tool_calls(self, request: str, tool_specs: list, context: dict) -> list[dict]:
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a 3D navigation planning agent. Use tools only. "
                    "Call interpret_request, check_infeasibility, then generate_route_candidates "
                    "with attempt_index 1..12 until enough routes, then finalize_result."
                ),
            },
            {"role": "user", "content": request},
        ]
        calls: list[dict] = []
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        key = os.environ.get("OPENAI_API_KEY", "")
        if not key:
            raise RuntimeError("OPENAI_API_KEY not set")

        for _ in range(25):
            body = json.dumps(
                {"model": model, "messages": messages, "tools": tool_specs, "tool_choice": "auto"}
            ).encode()
            req = urllib.request.Request(
                f"{base}/chat/completions",
                data=body,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode())
            msg = data["choices"][0]["message"]
            if msg.get("tool_calls"):
                for tc in msg["tool_calls"]:
                    fn = tc["function"]
                    args = json.loads(fn.get("arguments") or "{}")
                    calls.append({"name": fn["name"], "arguments": args})
                    messages.append(msg)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc["id"],
                            "content": json.dumps({"ok": True}),
                        }
                    )
                    if fn["name"] == "finalize_result":
                        return calls
            else:
                break
        if not calls:
            calls = [
                {"name": "interpret_request", "arguments": {"request_text": request}},
                {"name": "check_infeasibility", "arguments": {}},
                {"name": "generate_route_candidates", "arguments": {"attempt_index": 1}},
                {"name": "finalize_result", "arguments": {}},
            ]
        return calls