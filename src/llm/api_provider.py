"""Hosted model behind an OpenAI-compatible chat API, chosen per request.

The local model stays the default. On a machine too slow for it, the user can
pick the API in the app: only text generation goes to the provider, the search
index and its embeddings stay local. The choice travels with each request
(header ``X-Model-Backend``) and is held in a context variable, like the
request budget.
"""
from __future__ import annotations

import os
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

import httpx
from security.budget import consume

current_backend: ContextVar[str | None] = ContextVar("narrativelens_backend", default=None)


@dataclass(frozen=True)
class ApiSettings:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 120.0

    @classmethod
    def from_env(cls) -> "ApiSettings | None":
        key = os.getenv("LLM_API_KEY", "").strip()
        if not key:
            return None
        return cls(
            base_url=os.getenv("LLM_API_BASE_URL", "https://api.mistral.ai/v1").strip().rstrip("/"),
            api_key=key,
            model=os.getenv("LLM_API_MODEL", "mistral-small-latest").strip(),
            timeout_seconds=max(1.0, float(os.getenv("LLM_API_TIMEOUT_SECONDS", "120"))),
        )

    @property
    def host(self) -> str:
        return httpx.URL(self.base_url).host


class ApiProvider:
    """Translates the Ollama-style calls of the engine into chat completions."""

    name = "api"

    def __init__(self, settings: ApiSettings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.model = settings.model
        self.client = client or httpx.Client(timeout=settings.timeout_seconds)

    def request_body(self, **kwargs: Any) -> dict:
        options = kwargs.get("options") or {}
        body: dict[str, Any] = {
            # The engine names its local model; the API uses its own.
            "model": self.model,
            "messages": [{"role": m["role"], "content": m.get("content", "")} for m in kwargs["messages"]],
        }
        if "temperature" in options:
            body["temperature"] = options["temperature"]
        if options.get("num_predict"):
            body["max_tokens"] = options["num_predict"]
        fmt = kwargs.get("format")
        if isinstance(fmt, dict):
            body["response_format"] = {"type": "json_schema",
                                       "json_schema": {"name": "answer", "schema": fmt, "strict": False}}
        elif fmt == "json":
            body["response_format"] = {"type": "json_object"}
        return body

    def chat(self, **kwargs: Any) -> dict:
        budget = consume("model")
        timeout = min(self.settings.timeout_seconds, budget.remaining()) if budget else self.settings.timeout_seconds
        try:
            response = self.client.post(
                f"{self.settings.base_url}/chat/completions",
                json=self.request_body(**kwargs),
                headers={"Authorization": f"Bearer {self.settings.api_key}"},
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"L’API {self.settings.host} est injoignable.") from exc
        if response.status_code in {401, 403}:
            raise RuntimeError("La clé d’API est refusée : vérifie LLM_API_KEY.")
        if response.status_code == 429:
            raise RuntimeError("L’API limite le nombre de demandes : réessaie dans un instant.")
        if response.status_code >= 400:
            raise RuntimeError(f"L’API a répondu {response.status_code}.")
        content = response.json()["choices"][0]["message"].get("content") or ""
        return {"message": {"role": "assistant", "content": content}}

    def embed(self, **kwargs: Any) -> Any:
        raise RuntimeError("Les embeddings restent calculés par le modèle local.")


class RoutedProvider:
    """Local model by default; the API for requests that ask for it."""

    name = "routed"

    def __init__(self, local: Any, remote: ApiProvider | None) -> None:
        self.local = local
        self.remote = remote

    def uses_api(self) -> bool:
        return self.remote is not None and current_backend.get() == "api"

    def chat(self, **kwargs: Any) -> Any:
        return (self.remote if self.uses_api() else self.local).chat(**kwargs)

    def embed(self, **kwargs: Any) -> Any:
        # The search index was built with the local embedding model.
        return self.local.embed(**kwargs)

    def active_model(self, local_model: str) -> str:
        return f"{self.remote.model} (API)" if self.uses_api() and self.remote else local_model
