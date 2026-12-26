from __future__ import annotations

import logging
import re
import threading
from time import monotonic
from typing import Any

import httpx
import ollama
from security.budget import consume

from .activity import answering
from .errors import ModelUnavailable

MODEL_LIST_SECONDS = 10.0


def _same(name: str, other: str) -> bool:
    return name.removesuffix(":latest") == other.removesuffix(":latest")


def _family(name: str) -> str:
    return name.split(":", 1)[0]


class OllamaProvider:
    """Local models served by Ollama.

    With `substitute`, a missing `default_model` is replaced by an installed model
    of the same family (qwen3.5:9b by qwen3.5:4b...). A model the user named
    explicitly is never replaced: its absence is an error they must see.
    """

    name = "ollama"

    def __init__(self, host: str | None = None, timeout_seconds: float = 120.0,
                 default_model: str = "", substitute: bool = False) -> None:
        self.host = host
        self.timeout_seconds = max(1.0, timeout_seconds)
        self.client = ollama.Client(host=host or None, timeout=self.timeout_seconds)
        self.default_model = default_model
        self.substitute = substitute
        # Layers sent to the graphics card; None leaves the choice to Ollama.
        self.num_gpu: int | None = None
        self._refused_gpu: set[tuple[str, str]] = set()
        self._models: list[dict] | None = None
        self._models_at = float("-inf")
        self._models_lock = threading.Lock()

    # Installed models ------------------------------------------------------
    def models(self, refresh: bool = False) -> list[dict] | None:
        """Installed models, or None when Ollama does not answer."""
        with self._models_lock:
            if refresh or monotonic() - self._models_at > MODEL_LIST_SECONDS:
                try:
                    response = httpx.get(f"{(self.host or 'http://127.0.0.1:11434').rstrip('/')}/api/tags", timeout=2.0)
                    response.raise_for_status()
                    self._models = [item for item in response.json().get("models", []) if item.get("name")]
                except (httpx.HTTPError, ValueError):
                    self._models = None
                self._models_at = monotonic()
            return self._models

    def _installed(self, name: str) -> dict | None:
        return next((item for item in self.models() or [] if _same(item["name"], name)), None)

    def active_model(self, model: str) -> str:
        """The model that really answers when `model` is asked for."""
        if not self.substitute or model != self.default_model or not self.models() or self._installed(model):
            return model
        family = [item for item in self.models() or [] if _family(item["name"]) == _family(model)]
        return max(family, key=lambda item: item.get("size", 0))["name"] if family else model

    def parameters_billions(self, model: str) -> float | None:
        details = (self._installed(self.active_model(model)) or {}).get("details") or {}
        match = re.fullmatch(r"([\d.]+)([BM])", str(details.get("parameter_size", "")))
        return float(match[1]) / (1 if match[2] == "B" else 1000) if match else None

    def problem(self, model: str) -> str | None:
        """Why `model` cannot answer right now, in words the reader can act on."""
        if self.models() is None:
            return "Ollama ne répond pas. Lancez l’application Ollama, puis réessayez."
        if self._installed(self.active_model(model)):
            return None
        return (f"Le modèle « {model} » n’est pas installé. Installez-le avec la commande : ollama pull {model}")

    def notice(self, model: str) -> str | None:
        active = self.active_model(model)
        if active == model:
            return None
        return (f"Le modèle prévu « {model} » n’est pas installé : « {active} » répond à sa place, avec des réponses "
                f"moins fiables. Pour installer le modèle prévu : ollama pull {model}")

    # Calls -------------------------------------------------------------------
    def chat(self, **kwargs: Any) -> Any:
        kwargs["model"] = self.active_model(kwargs["model"])
        if self.num_gpu is not None:
            kwargs["options"] = {"num_gpu": self.num_gpu, **(kwargs.get("options") or {})}
        with answering():
            return self._call_on_gpu("chat", kwargs)

    def embed(self, **kwargs: Any) -> Any:
        return self._call_on_gpu("embed", kwargs)

    def _call_on_gpu(self, method: str, kwargs: dict[str, Any]) -> Any:
        """Honour "num_gpu", but let Ollama split the model when the card is too small for it."""
        key = (method, kwargs["model"])
        options = kwargs.get("options") or {}
        if options.get("num_gpu") and key in self._refused_gpu:
            kwargs["options"] = {name: value for name, value in options.items() if name != "num_gpu"}
        try:
            return self._call(method, kwargs)
        except ModelUnavailable as exc:
            cause = exc.__cause__
            if (not (kwargs.get("options") or {}).get("num_gpu") or not isinstance(cause, ollama.ResponseError)
                    or cause.status_code < 500):
                raise
            logging.getLogger(__name__).warning("Full GPU loading refused; Ollama chooses the split: %s", cause)
            self._refused_gpu.add(key)
            return self._call(method, {**kwargs, "options": {name: value for name, value in options.items() if name != "num_gpu"}})

    def _call(self, method: str, kwargs: dict[str, Any]) -> Any:
        budget = consume("model")
        client = ollama.Client(host=self.host or None, timeout=budget.remaining()) if budget else self.client
        try:
            return getattr(client, method)(**kwargs)
        except ollama.ResponseError as exc:
            model = kwargs["model"]
            if exc.status_code == 404:
                self._models_at = float("-inf")
                raise ModelUnavailable(
                    f"Le modèle « {model} » n’est pas installé. Installez-le avec la commande : ollama pull {model}") from exc
            raise ModelUnavailable(f"Ollama n’a pas pu faire fonctionner « {model} » : {exc.error}") from exc
        except httpx.TimeoutException as exc:
            seconds = round(budget.seconds if budget else self.timeout_seconds)
            raise ModelUnavailable(f"Le modèle local n’a pas répondu dans le délai prévu ({seconds} s). "
                                   "Réessayez, ou choisissez un modèle plus léger.") from exc
        except (ConnectionError, httpx.TransportError) as exc:
            self._models_at = float("-inf")
            raise ModelUnavailable("Ollama ne répond pas. Lancez l’application Ollama, puis réessayez.") from exc
        finally:
            if budget:
                client._client.close()


def create_provider(
    name: str,
    host: str | None = None,
    timeout_seconds: float = 120.0,
    default_model: str = "",
    substitute: bool = False,
) -> Any:
    """The local Ollama model, plus the hosted API when LLM_API_KEY is set.

    With an API configured, each request picks one or the other (see
    ``llm.api_provider``); without it, this is the plain local provider.
    """
    from .api_provider import ApiProvider, ApiSettings, RoutedProvider

    normalized = name.strip().casefold()
    if normalized != "ollama":
        raise ValueError(f"LLM provider non pris en charge : {name}")
    local = OllamaProvider(host=host, timeout_seconds=timeout_seconds, default_model=default_model, substitute=substitute)
    settings = ApiSettings.from_env()
    return RoutedProvider(local, ApiProvider(settings)) if settings else local
