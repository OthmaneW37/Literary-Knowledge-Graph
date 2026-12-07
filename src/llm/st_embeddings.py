"""Text embeddings computed in-process with sentence-transformers.

For servers without Ollama (for example when the hosted API writes the
answers): semantic search then stays available and local. The default model
is the Hugging Face release of the embedding model Ollama serves by default,
so both paths rank passages alike. Needs `pip install -e ".[visual]"` (or
torch + sentence-transformers); it runs on GPU when one is available.

    EMBEDDING_PROVIDER=sentence_transformers
    ST_EMBED_MODEL=Qwen/Qwen3-Embedding-0.6B
"""
from __future__ import annotations

import os
import threading
from typing import Any

DEFAULT_MODEL = "Qwen/Qwen3-Embedding-0.6B"


class SentenceTransformerEmbedder:
    name = "sentence_transformers"

    def __init__(self, model_name: str | None = None, model: Any = None, batch_size: int = 16) -> None:
        self.model_name = model_name or os.getenv("ST_EMBED_MODEL", DEFAULT_MODEL)
        self._model = model
        self._lock = threading.Lock()
        self.batch_size = batch_size

    def _load(self):
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed(self, model: str | None = None, input: list[str] | str = (), **_: Any) -> dict:
        texts = [input] if isinstance(input, str) else list(input)
        vectors = self._load().encode(texts, batch_size=self.batch_size, normalize_embeddings=True,
                                      convert_to_numpy=True, show_progress_bar=False)
        return {"embeddings": vectors.tolist()}

    def chat(self, **_: Any) -> Any:
        raise RuntimeError("Ce fournisseur ne calcule que des embeddings.")


def embedding_backend() -> tuple[str, Any] | None:
    """(model name, provider) when in-process embeddings are configured."""
    if os.getenv("EMBEDDING_PROVIDER", "ollama").strip().casefold() not in {"sentence_transformers", "st"}:
        return None
    embedder = SentenceTransformerEmbedder()
    return embedder.model_name, embedder
