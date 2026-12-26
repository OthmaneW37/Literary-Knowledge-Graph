"""Hosted model behind an OpenAI-compatible chat API, chosen per request.

The local model stays the default. On a machine too slow for it, the user can
pick the API in the app: only text generation goes to the provider, the search
index and its embeddings stay local. The choice travels with each request
(header ``X-Model-Backend``) and is held in a context variable, like the
request budget.
"""
from __future__ import annotations

import os
import time
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

import httpx
from security.budget import consume

from .errors import ModelUnavailable

current_backend: ContextVar[str | None] = ContextVar("narrativelens_backend", default=None)


@dataclass(frozen=True)
class ApiSettings:
    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 120.0
    # Reasoning models (gpt-oss, o-series, Qwen3 thinking...) spend tokens on
    # hidden reasoning before the answer: the engine's small budgets (80 tokens
    # for a ranking) would leave an empty answer. Empty effort = not sent.
    reasoning_effort: str = ""
    reasoning_reserve: int = 0
    max_retries: int = 4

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
            reasoning_effort=os.getenv("LLM_API_REASONING_EFFORT", "").strip().casefold(),
            reasoning_reserve=max(0, int(os.getenv("LLM_API_REASONING_RESERVE", "1024") or 0)),
            max_retries=max(0, int(os.getenv("LLM_API_MAX_RETRIES", "4") or 0)),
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
        if self.settings.reasoning_effort:
            body["reasoning_effort"] = self.settings.reasoning_effort
            if "max_tokens" in body:
                body["max_tokens"] += self.settings.reasoning_reserve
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
        deadline = time.monotonic() + timeout
        attempt = 0
        while True:
            try:
                response = self.client.post(
                    f"{self.settings.base_url}/chat/completions",
                    json=self.request_body(**kwargs),
                    headers={"Authorization": f"Bearer {self.settings.api_key}"},
                    timeout=max(1.0, deadline - time.monotonic()),
                )
            except httpx.HTTPError as exc:
                raise ModelUnavailable(f"L’API {self.settings.host} est injoignable.") from exc
            # Rate limits are routine on shared plans: wait as the provider
            # asks, within the request's remaining time, then give up clearly.
            if response.status_code not in {429, 503} or attempt >= self.settings.max_retries:
                break
            wait = _retry_after(response, attempt)
            if time.monotonic() + wait >= deadline:
                break
            attempt += 1
            time.sleep(wait)
        if response.status_code in {401, 403}:
            raise ModelUnavailable("La clé d’API est refusée : vérifiez LLM_API_KEY.")
        if response.status_code == 429:
            raise ModelUnavailable("L’API limite le nombre de demandes : réessayez dans un instant.")
        if response.status_code >= 400:
            raise ModelUnavailable(f"L’API a répondu {response.status_code}.")
        content = response.json()["choices"][0]["message"].get("content") or ""
        return {"message": {"role": "assistant", "content": content}}

    def embed(self, **kwargs: Any) -> Any:
        raise RuntimeError("Les embeddings restent calculés par le modèle local.")


def _retry_after(response: httpx.Response, attempt: int) -> float:
    try:
        wait = float(response.headers.get("retry-after", ""))
    except ValueError:
        wait = 2.0 * (2 ** attempt)
    return min(max(wait, 0.5), 30.0)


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
        if self.uses_api() and self.remote:
            return f"{self.remote.model} (API)"
        resolve = getattr(self.local, "active_model", None)
        return resolve(local_model) if resolve else local_model
