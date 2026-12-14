from __future__ import annotations

import os

from nav_agent.llm.openai_compat import OpenAICompatClient
from nav_agent.llm.stub import StubLLMClient


def create_llm_client():
    provider = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
    if provider == "stub":
        return StubLLMClient()
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        if not host.endswith("/v1"):
            host = host + "/v1"
        return OpenAICompatClient(
            base_url=host,
            api_key=os.environ.get("OLLAMA_API_KEY", "ollama"),
            model=os.environ.get("OLLAMA_MODEL", "llama3.2"),
        )
    if provider in ("openai", "openai_compat"):
        return OpenAICompatClient()
    raise ValueError(
        f"Unknown LLM_PROVIDER={provider!r}. Use openai, ollama, or stub."
    )
