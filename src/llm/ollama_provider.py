from __future__ import annotations

from typing import Any

import ollama
from security.budget import consume


class OllamaProvider:
    """Small provider boundary so application logic is not tied to a global Ollama client."""

    name = "ollama"

    def __init__(self, host: str | None = None, timeout_seconds: float = 120.0) -> None:
        self.host = host
        self.client = ollama.Client(
            host=host or None,
            timeout=max(1.0, timeout_seconds),
        )

    def chat(self, **kwargs: Any) -> Any:
        budget = consume('model')
        if budget:
            client = ollama.Client(host=self.host or None, timeout=budget.remaining())
            try:
                return client.chat(**kwargs)
            finally:
                client._client.close()
        return self.client.chat(**kwargs)

    def embed(self, **kwargs: Any) -> Any:
        budget = consume('model')
        if budget:
            client = ollama.Client(host=self.host or None, timeout=budget.remaining())
            try:
                return client.embed(**kwargs)
            finally:
                client._client.close()
        return self.client.embed(**kwargs)


def create_provider(
    name: str,
    host: str | None = None,
    timeout_seconds: float = 120.0,
) -> Any:
    """The local Ollama model, plus the hosted API when LLM_API_KEY is set.

    With an API configured, each request picks one or the other (see
    ``llm.api_provider``); without it, this is the plain local provider.
    """
    from .api_provider import ApiProvider, ApiSettings, RoutedProvider

    normalized = name.strip().casefold()
    if normalized != "ollama":
        raise ValueError(f"LLM provider non pris en charge : {name}")
    local = OllamaProvider(host=host, timeout_seconds=timeout_seconds)
    settings = ApiSettings.from_env()
    return RoutedProvider(local, ApiProvider(settings)) if settings else local
