from __future__ import annotations

import os

from nav_agent.llm.openai_compat import OpenAICompatClient
from nav_agent.llm.ollama_client import OllamaClient
from nav_agent.llm.stub import StubLLMClient


def create_llm_client() -> "LLMClient":
    provider = os.environ.get("LLM_PROVIDER", "stub").lower()
    if provider == "stub":
        return StubLLMClient()
    if provider == "ollama":
        return OllamaClient()
    if provider in ("openai", "openai_compat"):
        return OpenAICompatClient()
    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")


class LLMClient:
    def plan_tool_calls(self, request: str, tool_specs: list, context: dict) -> list[dict]:
        raise NotImplementedError