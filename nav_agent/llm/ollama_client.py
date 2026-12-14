from __future__ import annotations

import json
import os
import urllib.request

from nav_agent.llm.stub import StubLLMClient


class OllamaClient:
    """Ollama chat with tool-style JSON; falls back to deterministic multi-call plan."""

    def plan_tool_calls(self, request: str, tool_specs: list, context: dict) -> list[dict]:
        host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        model = os.environ.get("OLLAMA_MODEL", "llama3.2")
        prompt = (
            f"User request: {request}\n"
            "Reply with JSON array of tool calls: [{\"name\":...,\"arguments\":{...}}] "
            "using tools interpret_request, check_infeasibility, generate_route_candidates, finalize_result."
        )
        try:
            body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
            req = urllib.request.Request(
                f"{host}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode())
            text = data.get("response", "").strip()
            start = text.find("[")
            end = text.rfind("]") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
        except Exception:
            pass
        return StubLLMClient().plan_tool_calls(request, tool_specs, context)