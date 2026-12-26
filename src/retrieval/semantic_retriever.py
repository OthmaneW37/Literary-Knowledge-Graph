from __future__ import annotations

import hashlib
import logging
import re
import threading
from dataclasses import replace
from itertools import count
from pathlib import Path
from time import monotonic, sleep

import numpy as np
import ollama

from llm.activity import recently_answering
from rag.local_index import LocalLiteraryIndex
from rag.models import Passage
from storage.local import publish
from .spoiler_policy import SpoilerPolicy


LOGGER = logging.getLogger(__name__)
QUERY_INSTRUCTION = (
    "Instruct: Given a literary question, retrieve passages that contain the evidence "
    "needed to answer it.\nQuery: "
)
# Vectors lost at most when the application is killed (about 20 s of work on a small GPU).
SAVE_EVERY = 64
RETRY_SECONDS = 60
# On a card too small for both models, indexing waits this long after an answer,
# so that a follow-up question does not pay for reloading the answering model.
QUIET_SECONDS = 45
# A hot laptop cuts the power of its card (12 times slower, measured) for as long as it
# works: a batch this much slower than the best one means a rest gains time.
OVERHEATED = 4
COOLING_SECONDS = 120

# One indexing run at a time per cache folder: when a book is added, the new
# index takes over and the previous run stops after its current batch.
_REGISTRY_LOCK = threading.Lock()
_BUILD_LOCKS: dict[Path, threading.Lock] = {}
_CURRENT: dict[Path, "SemanticRetriever"] = {}
_SERIALS = count()


class SemanticRetriever:
    """Local multilingual vector search backed by Ollama embeddings.

    Vectors are stored in one file per book, written as they are computed, and
    reused by content: an interrupted run resumes where it stopped. With
    `background` (the web application), a request never computes them: it uses
    the books already indexed and leaves the rest to a single worker thread.
    Without it (command line, evaluation), the first search builds the index.
    """

    def __init__(
        self,
        index: LocalLiteraryIndex,
        model: str = "qwen3-embedding:0.6b",
        cache_dir: str | Path = "data/library/embeddings",
        batch_size: int = 16,
        keep_alive: str = "15m",
        embedding_provider: object | None = None,
    ) -> None:
        self.index = index
        self.model = model
        self.cache_dir = Path(cache_dir)
        self.batch_size = max(1, batch_size)
        self.keep_alive = keep_alive
        self.embedding_provider = embedding_provider
        self.background = False
        # The answering model fills the card: questions are embedded on the processor.
        self.share_gpu = False
        self.last_error: str | None = None
        self.cache_path = (self.cache_dir / re.sub(r"[^a-zA-Z0-9._-]+", "_", model)).resolve()
        self._fingerprints = [self._fingerprint(passage) for passage in index.passages]
        self._positions: dict[str, list[int]] = {}
        for position, passage in enumerate(index.passages):
            self._positions.setdefault(passage.work_id, []).append(position)
        self._vectors: np.ndarray | None = None
        self._have = np.zeros(len(index.passages), dtype=bool)
        self._loaded = False
        self._load_lock = threading.Lock()
        self._wanted: tuple[str, ...] = ()
        self._thread: threading.Thread | None = None
        self._serial = next(_SERIALS)

    @staticmethod
    def _document_text(passage: Passage) -> str:
        return (
            f"Title: {passage.work_title}\n"
            f"Chapter: {passage.chapter}\n"
            f"Passage: {passage.text}"
        )

    @classmethod
    def _fingerprint(cls, passage: Passage) -> str:
        return hashlib.sha256(cls._document_text(passage).encode("utf-8")).hexdigest()

    @staticmethod
    def _normalize(vectors: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.maximum(norms, np.finfo(np.float32).eps)

    @staticmethod
    def _response_vectors(response: object) -> np.ndarray:
        raw = getattr(response, "embeddings", None)
        if raw is None and isinstance(response, dict):
            raw = response.get("embeddings")
        vectors = np.asarray(raw, dtype=np.float32)
        if vectors.ndim != 2 or not vectors.size:
            raise ValueError("Ollama returned no usable embedding vectors")
        return vectors

    def _embed(self, texts: list[str], indexing: bool = False) -> np.ndarray:
        embed = (
            getattr(self.embedding_provider, "embed")
            if self.embedding_provider is not None
            else ollama.embed
        )
        options = {"options": {"num_gpu": 99 if indexing else 0}} if self.share_gpu else {}
        response = embed(
            model=self.model,
            input=texts,
            truncate=True,
            keep_alive=self.keep_alive,
            **options,
        )
        vectors = self._normalize(self._response_vectors(response))
        if len(vectors) != len(texts):
            raise ValueError("Ollama returned an unexpected embedding batch size")
        return vectors

    # Stored vectors ----------------------------------------------------------
    def _read_vectors(self, path: Path) -> dict[str, np.ndarray]:
        try:
            with np.load(path, allow_pickle=False) as payload:
                if str(payload["model"].item()) != self.model:
                    return {}
                fingerprints = payload["fingerprints"].astype(str).tolist()
                vectors = np.asarray(payload["vectors"], dtype=np.float32)
            return dict(zip(fingerprints, vectors)) if len(fingerprints) == len(vectors) else {}
        except (OSError, ValueError, KeyError, EOFError):
            LOGGER.warning("Ignoring an invalid semantic cache at %s", path)
            return {}

    def _load(self, refresh: bool = False) -> None:
        with self._load_lock:
            if self._loaded and not refresh:
                return
            # The single file of earlier versions is still read.
            files = [self.cache_path.with_name(self.cache_path.name + ".npz"),
                     *(self.cache_path / f"{work_id}.npz" for work_id in self._positions)]
            stored: dict[str, np.ndarray] = {}
            for path in files:
                if path.is_file():
                    stored.update(self._read_vectors(path))
            for position, fingerprint in enumerate(self._fingerprints):
                vector = stored.get(fingerprint)
                if vector is not None and not self._have[position]:
                    self._store([position], vector[None, :])
            self._loaded = True

    def _store(self, positions: list[int], vectors: np.ndarray) -> None:
        if self._vectors is None or self._vectors.shape[1] != vectors.shape[1]:
            # First vectors, or an updated model with other dimensions: start over.
            self._have = np.zeros(len(self.index.passages), dtype=bool)
            self._vectors = np.zeros((len(self.index.passages), vectors.shape[1]), dtype=np.float32)
        self._vectors[positions] = vectors
        self._have[positions] = True

    def _save(self, work_ids: set[str]) -> None:
        for work_id in work_ids:
            positions = [position for position in self._positions[work_id] if self._have[position]]
            self.cache_path.mkdir(parents=True, exist_ok=True)
            path = self.cache_path / f"{work_id}.npz"
            temporary = path.with_suffix(".tmp.npz")
            np.savez(temporary, model=np.asarray(self.model),
                     fingerprints=np.asarray([self._fingerprints[position] for position in positions]),
                     vectors=self._vectors[positions])
            publish(temporary, path)

    # Building ------------------------------------------------------------------
    @property
    def progress(self) -> tuple[int, int]:
        """(passages searchable by meaning, passages in the library)."""
        self._load()
        return int(self._have.sum()), len(self._have)

    @property
    def ready(self) -> bool:
        embedded, total = self.progress
        return total > 0 and embedded == total

    def prepare(self, force: bool = False, progress=None) -> int:
        """Complete the vectors now and return the passage count.

        For command lines and worker threads; a web request uses `start_background`.
        """
        if not self.index.passages:
            raise ValueError("The literary index contains no passages")
        if force:
            self._load()
            self._have[:] = False
        if self.background:
            self.start_background()
            while not self.ready and not self._superseded():
                if self.last_error:
                    raise ValueError(self.last_error)
                if progress:
                    progress(*self.progress)
                sleep(0.5)
        elif not self.ready:
            with _REGISTRY_LOCK:
                _CURRENT[self.cache_path] = self
            self._build(progress)
        if progress:
            progress(*self.progress)
        return len(self.index.passages)

    def start_background(self) -> None:
        """Complete the vectors in one worker thread, outside any request budget."""
        with _REGISTRY_LOCK:
            if (self._thread is not None and self._thread.is_alive()) or not self.index.passages or self.ready:
                return
            newest = _CURRENT.get(self.cache_path)
            if newest is not None and newest._serial > self._serial:
                return  # A request still holding the previous index must not take over.
            _CURRENT[self.cache_path] = self
            self._thread = threading.Thread(target=self._work, name="semantic-index", daemon=True)
            self._thread.start()

    def _superseded(self) -> bool:
        return _CURRENT.get(self.cache_path) is not self

    def _work(self) -> None:
        while not self._superseded():
            try:
                self._build()
                return
            except Exception as exc:
                if self.last_error is None:
                    LOGGER.warning("Semantic indexing paused, keyword search still works: %s", exc)
                self.last_error = str(exc) or exc.__class__.__name__
            for _ in range(RETRY_SECONDS):
                if self._superseded():
                    return
                sleep(1)

    def _next_batch(self) -> list[int]:
        """The next missing passages, starting with the books someone is asking about."""
        batch: list[int] = []
        for work_id in dict.fromkeys([*self._wanted, *self._positions]):
            batch += [position for position in self._positions.get(work_id, []) if not self._have[position]]
            if len(batch) >= self.batch_size:
                break
        return batch[:self.batch_size]

    def _build(self, progress=None) -> None:
        """Embed every missing passage, unless a newer index takes over."""
        with _REGISTRY_LOCK:
            lock = _BUILD_LOCKS.setdefault(self.cache_path, threading.Lock())
        with lock:
            self._load(refresh=True)  # A previous run may have saved more meanwhile.
            unsaved: set[str] = set()
            pending, best = 0, float("inf")
            try:
                while batch := self._next_batch():
                    while self.background and not self._superseded() and recently_answering(QUIET_SECONDS if self.share_gpu else 0):
                        sleep(0.5)
                    if self._superseded():
                        return
                    started = monotonic()
                    vectors = self._embed([self._document_text(self.index.passages[i]) for i in batch], indexing=True)
                    pace = (monotonic() - started) / len(batch)
                    self._store(batch, vectors)
                    self.last_error = None
                    unsaved.update(self.index.passages[position].work_id for position in batch)
                    pending += len(batch)
                    if pending >= SAVE_EVERY:
                        self._save(unsaved)
                        unsaved, pending = set(), 0
                    if progress:
                        progress(*self.progress)
                    if self.background and self.share_gpu and pace > OVERHEATED * best:
                        LOGGER.info("The graphics card has slowed down; indexing rests for %s s", COOLING_SECONDS)
                        resume = monotonic() + COOLING_SECONDS
                        while monotonic() < resume and not self._superseded():
                            sleep(0.5)
                    best = min(best, pace)
            finally:
                self._save(unsaved)

    # Searching -------------------------------------------------------------------
    def _eligible(self, work_ids: list[str] | None, max_chapter: int | None) -> list[int]:
        """Readable passages of the books that are completely indexed up to the reading limit."""
        self._load()
        eligible, incomplete = [], []
        for work_id in dict.fromkeys(self.index.works if work_ids is None else work_ids):
            readable = [position for position in self._positions.get(work_id, [])
                        if SpoilerPolicy.allows(self.index.passages[position].chapter, max_chapter)]
            if all(self._have[position] for position in readable):
                eligible += readable
            else:
                incomplete.append(work_id)
        if incomplete and self.background:
            self._wanted = tuple(incomplete)
            self.start_background()
        return sorted(eligible)

    def retrieve(
        self,
        query: str,
        work_ids: list[str] | None = None,
        top_k: int = 6,
        max_chapter: int | None = None,
    ) -> list[Passage]:
        return self.retrieve_many([query], work_ids=work_ids, top_k=top_k, max_chapter=max_chapter)[0]

    def retrieve_many(
        self,
        queries: list[str],
        work_ids: list[str] | None = None,
        top_k: int = 6,
        max_chapter: int | None = None,
        documents: tuple[str, ...] | list[str] = (),
    ) -> list[list[Passage]]:
        """Rank passages for several probes with a single embedding call.

        `queries` get the retrieval instruction; `documents` are hypothetical
        passages, embedded like the indexed text so they match it directly.
        """
        probes = [f"{QUERY_INSTRUCTION}{query}" for query in queries] + [f"Passage: {text}" for text in documents]
        if not self.background:
            self.prepare()
        eligible = self._eligible(work_ids, max_chapter)
        if not eligible or top_k < 1 or not probes:
            return [[] for _ in probes]

        probe_vectors = self._embed(probes)
        if self._vectors.shape[1] != probe_vectors.shape[1]:
            # The local tag was updated to an embedding with another dimension:
            # the stored vectors no longer mean anything and are computed again.
            self._have[:] = False
            if self.background:
                self.start_background()
                return [[] for _ in probes]
            self.prepare()
            eligible = self._eligible(work_ids, max_chapter)
        rankings = []
        for scores in probe_vectors @ self._vectors.T:
            ordered = sorted(eligible, key=lambda position: (-float(scores[position]), position))
            rankings.append([
                replace(self.index.passages[position], score=round(float(scores[position]), 6))
                for position in ordered[:top_k]
            ])
        return rankings
