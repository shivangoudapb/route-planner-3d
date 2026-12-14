from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from nav_agent.llm.stub import ChatTurn, ToolCall


class OpenAICompatClient:
    """One chat turn against any OpenAI-compatible /chat/completions URL."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "")).rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")
        self.model = model if model is not None else os.environ.get("OPENAI_MODEL", "")

    def chat(self, messages: list[dict], tools: list) -> ChatTurn:
        if not self.base_url:
            raise RuntimeError("OPENAI_BASE_URL is not set")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        if not self.model:
            raise RuntimeError("OPENAI_MODEL is not set")

        body = json.dumps(
            {
                "model": self.model,
                "messages": messages,
                "tools": tools,
                "tool_choice": "auto",
            }
        ).encode()
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                data = json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            raise RuntimeError(f"LLM HTTP {exc.code}: {detail[:500]}") from exc

        message = data["choices"][0]["message"]
        message["role"] = "assistant"
        message["content"] = message.get("content") or ""
        tool_calls: list[ToolCall] = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            raw_arguments = function.get("arguments") or "{}"
            if isinstance(raw_arguments, str):
                arguments = json.loads(raw_arguments) if raw_arguments.strip() else {}
                function["arguments"] = raw_arguments
            else:
                arguments = raw_arguments or {}
                function["arguments"] = json.dumps(arguments)
            call["function"] = function
            tool_calls.append(
                ToolCall(call.get("id") or function.get("name") or "call", function.get("name"), arguments)
            )
        return ChatTurn(content=message["content"], tool_calls=tool_calls, raw_message=message)
