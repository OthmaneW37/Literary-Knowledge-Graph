from __future__ import annotations

import os
from dataclasses import dataclass, replace

DEFAULT_MODEL = "qwen3.5:9b"
# Below this size (billions of parameters) the model runs with the "small" profile.
SMALL_MODEL_BILLIONS = 6.0
_TRUE = {"1", "true", "yes"}

# What a small machine changes: one model call to write and one to check instead
# of four, and a context that stays entirely on a 4 GB graphics card. A setting
# given explicitly in the environment always wins over the profile.
SMALL_PROFILE = {
    "context_window": ("RAG_NUM_CTX", 4096),
    "max_output_tokens": ("RAG_NUM_PREDICT", 500),
    "max_context_chars": ("RAG_MAX_CONTEXT_CHARS", 6000),
    "llm_rerank": ("RAG_LLM_RERANK", False),
    "embedding_batch_size": ("RAG_EMBED_BATCH_SIZE", 8),
    "num_gpu": ("RAG_NUM_GPU", 99),
}


def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        return default
    return max(minimum, min(value, maximum))


@dataclass(frozen=True)
class RAGConfig:
    """Runtime settings with conservative limits for a responsive local chat."""

    model: str
    provider: str
    ollama_host: str
    ollama_timeout_seconds: float
    temperature: float
    embedding_model: str
    embedding_batch_size: int
    min_semantic_score: float
    min_lexical_coverage: float
    query_analysis: str
    context_window: int
    max_output_tokens: int
    max_context_chars: int
    keep_alive: str
    rerank: bool = True
    query_expansion: bool = True
    llm_rerank: bool = True
    audit_thinking: bool = False
    # True when nobody named a model: a missing default may then be replaced.
    model_is_default: bool = False
    # "auto" follows the size of the model that answers; "small" and "standard" force it.
    profile: str = "auto"
    compact: bool = False
    num_gpu: int | None = None

    def for_model_size(self, billions: float | None) -> "RAGConfig":
        """The same settings, adapted to a small model or machine when needed."""
        small = self.profile == "small" or (
            self.profile == "auto" and billions is not None and billions < SMALL_MODEL_BILLIONS)
        if not small or self.compact:
            return self
        changes = {name: value for name, (variable, value) in SMALL_PROFILE.items() if not os.getenv(variable, "").strip()}
        return replace(self, compact=True, **changes)

    @classmethod
    def from_env(cls, model: str | None = None) -> "RAGConfig":
        analysis = os.getenv("RAG_QUERY_ANALYSIS", "heuristic").strip().casefold()
        if analysis not in {"heuristic", "llm"}:
            analysis = "heuristic"
        named_model = os.getenv("OLLAMA_MODEL", "").strip()
        profile = os.getenv("RAG_PROFILE", "auto").strip().casefold()
        return cls(
            model=model or named_model or DEFAULT_MODEL,
            model_is_default=not (model or named_model),
            profile=profile if profile in {"small", "standard"} else "auto",
            num_gpu=_bounded_int("RAG_NUM_GPU", 0, 0, 999) if os.getenv("RAG_NUM_GPU", "").strip() else None,
            provider=os.getenv("LLM_PROVIDER", "ollama").strip().casefold() or "ollama",
            ollama_host=os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip(),
            ollama_timeout_seconds=_bounded_float("OLLAMA_TIMEOUT_SECONDS", 120.0, 1.0, 600.0),
            temperature=_bounded_float("RAG_TEMPERATURE", 0.0, 0.0, 2.0),
            embedding_model=os.getenv(
                "OLLAMA_EMBED_MODEL", "qwen3-embedding:0.6b"
            ).strip(),
            embedding_batch_size=_bounded_int("RAG_EMBED_BATCH_SIZE", 16, 1, 128),
            min_semantic_score=_bounded_float("RAG_MIN_SEMANTIC_SCORE", 0.40, 0.0, 1.0),
            min_lexical_coverage=_bounded_float("RAG_MIN_LEXICAL_COVERAGE", 0.30, 0.0, 1.0),
            query_analysis=analysis,
            context_window=_bounded_int("RAG_NUM_CTX", 8192, 2048, 32768),
            max_output_tokens=_bounded_int("RAG_NUM_PREDICT", 1200, 128, 3000),
            max_context_chars=_bounded_int("RAG_MAX_CONTEXT_CHARS", 18000, 4000, 60000),
            keep_alive=os.getenv("OLLAMA_KEEP_ALIVE", "15m").strip() or "15m",
            rerank=os.getenv("RAG_RERANK", "true").casefold() in _TRUE,
            query_expansion=os.getenv("RAG_QUERY_EXPANSION", "true").casefold() in _TRUE,
            llm_rerank=os.getenv("RAG_LLM_RERANK", "true").casefold() in _TRUE,
            audit_thinking=os.getenv("RAG_AUDIT_THINKING", "false").casefold() in _TRUE,
        )


def _bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except ValueError:
        return default
    return max(minimum, min(value, maximum))
