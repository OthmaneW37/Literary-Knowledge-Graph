from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from rag.models import Passage
from retrieval import SemanticRetriever


def make_index():
    passages = [
        Passage("book_a", "Book A", 1, "a_1", "A man is troubled by guilt."),
        Passage("book_b", "Book B", 2, "b_1", "A family welcomes a joyful return."),
    ]
    return SimpleNamespace(passages=passages, works={"book_a": object(), "book_b": object()})


def test_semantic_cache_embeds_only_missing_passages(monkeypatch, tmp_path) -> None:
    calls: list[list[str]] = []

    def embed(**kwargs):
        texts = kwargs["input"]
        calls.append(texts)
        return {"embeddings": [[1.0, float(index + 1)] for index, _ in enumerate(texts)]}

    monkeypatch.setattr("retrieval.semantic_retriever.ollama.embed", embed)
    first = SemanticRetriever(make_index(), cache_dir=tmp_path, batch_size=8)
    assert first.prepare() == 2
    assert len(calls) == 1

    calls.clear()
    second = SemanticRetriever(make_index(), cache_dir=tmp_path, batch_size=8)
    assert second.prepare() == 2
    assert calls == []


def test_semantic_retrieval_filters_selected_work(monkeypatch, tmp_path) -> None:
    def embed(**kwargs):
        texts = kwargs["input"]
        return {"embeddings": [[1.0, 0.0] if "guilt" in text else [0.0, 1.0] for text in texts]}

    monkeypatch.setattr("retrieval.semantic_retriever.ollama.embed", embed)
    retriever = SemanticRetriever(make_index(), cache_dir=tmp_path, batch_size=8)
    results = retriever.retrieve("guilt", work_ids=["book_a"], top_k=2)

    assert [passage.chunk_id for passage in results] == ["a_1"]
    assert np.isclose(results[0].score, 1.0)


def test_in_process_embeddings_replace_ollama_when_configured(monkeypatch):
    import numpy as np
    from llm.st_embeddings import SentenceTransformerEmbedder, embedding_backend

    class FakeModel:
        def encode(self, texts, **kwargs):
            assert kwargs["normalize_embeddings"] is True
            return np.ones((len(texts), 3), dtype=np.float32)

    embedder = SentenceTransformerEmbedder("fake-model", model=FakeModel())
    assert embedder.embed(model="ignored", input=["a", "b"], truncate=True, keep_alive="5m") == {"embeddings": [[1.0] * 3] * 2}

    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)
    assert embedding_backend() is None
    monkeypatch.setenv("EMBEDDING_PROVIDER", "sentence_transformers")
    monkeypatch.setenv("ST_EMBED_MODEL", "some/model")
    name, provider = embedding_backend()
    assert name == "some/model" and isinstance(provider, SentenceTransformerEmbedder)


# Background indexing --------------------------------------------------------
def library_index(per_book=100):
    passages = [Passage(book, book, 1 + i // 10, f"{book}_{i}", f"passage {i} de {book}") for book in ("a", "b") for i in range(per_book)]
    return SimpleNamespace(passages=passages, works={"a": object(), "b": object()})


class Embedder:
    """Counts passages, and can stop working or wait after a while."""

    def __init__(self, fail_after=None):
        self.indexed, self.threads, self.fail_after, self.gate = [], set(), fail_after, threading.Event()
        self.gate.set()

    def embed(self, input, **kwargs):
        if input[0].startswith("Title:"):
            self.gate.wait(10)
            if self.fail_after is not None and len(self.indexed) >= self.fail_after:
                raise ConnectionError("stopped")
            self.indexed += input
            self.threads.add(threading.current_thread().name)
        return {"embeddings": [[1.0, float(len(text) % 7)] for text in input]}


def background(tmp_path, embedder, index=None):
    retriever = SemanticRetriever(index or library_index(), cache_dir=tmp_path, batch_size=16, embedding_provider=embedder)
    retriever.background = True
    return retriever


def wait_until(condition):
    deadline = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < deadline
        time.sleep(0.01)


def test_a_request_never_builds_the_index(tmp_path):
    embedder = Embedder()
    embedder.gate.clear()
    retriever = background(tmp_path, embedder)
    assert retriever.retrieve("question", ["a"]) == []  # At once: keyword search answers meanwhile.
    retriever.retrieve("question", ["b"])
    assert not retriever.ready
    embedder.gate.set()
    wait_until(lambda: retriever.ready)
    assert embedder.threads == {"semantic-index"} and len(embedder.indexed) == 200
    assert retriever.retrieve("question", ["a"], top_k=2)


def test_an_interrupted_index_resumes_where_it_stopped(tmp_path):
    index = library_index()
    first = SemanticRetriever(index, cache_dir=tmp_path, batch_size=16, embedding_provider=Embedder(fail_after=96))
    with pytest.raises(ConnectionError):
        first.prepare()
    embedder = Embedder()
    second = SemanticRetriever(index, cache_dir=tmp_path, batch_size=16, embedding_provider=embedder)
    assert second.progress == (96, 200)
    second.prepare()
    assert len(embedder.indexed) == 104


def test_a_finished_book_is_searchable_while_another_is_indexed(tmp_path):
    index = library_index()
    with pytest.raises(ConnectionError):
        SemanticRetriever(index, cache_dir=tmp_path, batch_size=20, embedding_provider=Embedder(fail_after=100)).prepare()
    embedder = Embedder()
    embedder.gate.clear()
    retriever = background(tmp_path, embedder, index)
    assert {p.work_id for p in retriever.retrieve("question", None, top_k=200)} == {"a"}
    embedder.gate.set()
    wait_until(lambda: retriever.ready)


def test_indexing_does_not_spend_the_budget_of_the_request(tmp_path):
    from security.budget import RequestBudget, current_budget
    embedder, seen = Embedder(), []
    original = embedder.embed
    embedder.embed = lambda **kwargs: (seen.append(current_budget.get()), original(**kwargs))[1]
    token = current_budget.set(RequestBudget())
    try:
        retriever = background(tmp_path, embedder)
        retriever.retrieve("question", ["a"])
        wait_until(lambda: retriever.ready)
    finally:
        current_budget.reset(token)
    assert seen and set(seen) == {None}


def test_indexing_rests_when_the_card_slows_down(tmp_path, monkeypatch):
    from retrieval import semantic_retriever as module
    clock, rests = [0.0], []
    embedder = Embedder()
    original = embedder.embed

    def embed(**kwargs):
        clock[0] += 60 if len(embedder.indexed) == 32 else 5  # The third batch is slow.
        return original(**kwargs)
    embedder.embed = embed

    def rest(seconds):
        clock[0] += seconds
        rests.append(seconds)
    monkeypatch.setattr(module, "monotonic", lambda: clock[0])
    monkeypatch.setattr(module, "sleep", rest)
    monkeypatch.setattr(module, "recently_answering", lambda quiet: False)
    retriever = background(tmp_path, embedder)
    retriever.share_gpu = True
    module._CURRENT[retriever.cache_path] = retriever
    retriever._build()
    assert retriever.ready and sum(rests) == module.COOLING_SECONDS
