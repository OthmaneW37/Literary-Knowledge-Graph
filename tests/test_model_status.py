"""A missing book or a failed model is named, never disguised as a lack of evidence."""
from types import SimpleNamespace

import httpx
import ollama
import pytest
from fastapi.testclient import TestClient

from app import api as api_module
from evaluation.checks import classify
from llm import ModelUnavailable
from llm.ollama_provider import OllamaProvider
from rag.config import RAGConfig
from rag.engine import LiteraryAssistant
from security.budget import BudgetExceeded

from test_api import FakeAssistant
from test_engine import StubRetriever
from test_local_index import make_index


def provider(monkeypatch, names, **kwargs):
    models = [{"name": name, "size": size, "details": {"parameter_size": billions}} for name, size, billions in names]
    monkeypatch.setattr("llm.ollama_provider.httpx.get", lambda url, timeout: httpx.Response(
        200, json={"models": models}, request=httpx.Request("GET", url)))
    return OllamaProvider(**kwargs)


SMALL = ("qwen3.5:4b-q4_K_M", 3_400, "4.7B")
OTHER = ("qwen2.5:3b", 1_900, "3.1B")


def test_a_missing_default_model_is_replaced_by_its_family_and_announced(monkeypatch):
    llm = provider(monkeypatch, [OTHER, SMALL], default_model="qwen3.5:9b", substitute=True)
    assert llm.active_model("qwen3.5:9b") == SMALL[0]
    assert llm.problem("qwen3.5:9b") is None
    assert SMALL[0] in llm.notice("qwen3.5:9b") and "ollama pull qwen3.5:9b" in llm.notice("qwen3.5:9b")


def test_a_named_model_is_never_replaced(monkeypatch):
    llm = provider(monkeypatch, [SMALL], default_model="qwen3.5:9b", substitute=False)
    assert llm.active_model("qwen3.5:9b") == "qwen3.5:9b"
    assert "ollama pull qwen3.5:9b" in llm.problem("qwen3.5:9b")


@pytest.mark.parametrize("variable, is_default", [(None, True), ("qwen3.5:9b", False)])
def test_only_the_unnamed_default_may_be_replaced(monkeypatch, variable, is_default):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    if variable:
        monkeypatch.setenv("OLLAMA_MODEL", variable)
    assert RAGConfig.from_env().model_is_default is is_default


def raising(error):
    def call(**kwargs):
        raise error
    return call


@pytest.mark.parametrize("error, expected", [
    (ollama.ResponseError("model not found", 404), "ollama pull m"),
    (ConnectionError("refused"), "Lance l’application Ollama"),
    (httpx.ReadTimeout("slow"), "délai prévu"),
])
def test_every_ollama_failure_says_what_to_do(monkeypatch, error, expected):
    llm = OllamaProvider()
    monkeypatch.setattr(llm.client, "chat", raising(error))
    with pytest.raises(ModelUnavailable, match=expected):
        llm.chat(model="m", messages=[])


def test_a_card_too_small_for_the_whole_model_falls_back_to_a_split(monkeypatch):
    llm, seen = OllamaProvider(), []

    def chat(**kwargs):
        seen.append(kwargs["options"])
        if "num_gpu" in kwargs["options"]:
            raise ollama.ResponseError("unable to allocate CUDA buffer", 500)
        return "ok"
    monkeypatch.setattr(llm.client, "chat", chat)
    llm.num_gpu = 99
    assert llm.chat(model="m", messages=[], options={"num_ctx": 4096}) == "ok"
    assert llm.chat(model="m", messages=[], options={"num_ctx": 4096}) == "ok"
    assert [("num_gpu" in options) for options in seen] == [True, False, False]


@pytest.mark.parametrize("error", [ModelUnavailable("Le modèle « m » n’est pas installé."), BudgetExceeded("Délai dépassé.")])
def test_a_failed_model_is_not_a_lack_of_evidence(monkeypatch, tmp_path, error):
    assistant = LiteraryAssistant(model="m", retriever=StubRetriever(make_index(tmp_path)))
    monkeypatch.setattr(assistant, "_call_model", lambda *args, **kwargs: raising(error)())
    answer = assistant.answer("Who arrested Josef?", work_ids=["trial"])
    assert classify(answer) == "model_unavailable"
    assert str(error) in answer.text and "could not find" not in answer.text


# HTTP contract --------------------------------------------------------------
@pytest.fixture
def shelf(monkeypatch):
    """One readable book, and one catalogue entry without its file, listed first."""
    assistant = FakeAssistant()
    assistant.index.works = {"ghost": SimpleNamespace(title="Metamorphosis", author="Kafka", language="en"), **assistant.index.works}
    monkeypatch.setattr(api_module, "get_assistant", lambda: assistant)
    return assistant, TestClient(api_module.api)


def test_a_book_without_text_is_listed_apart(shelf):
    body = shelf[1].get("/api/library").json()
    assert [work["id"] for work in body["works"]] == ["demo"]
    assert body["unavailable"] == [{"id": "ghost", "title": "Metamorphosis", "author": "Kafka"}]


def test_asking_a_book_without_text_is_a_clear_error(shelf):
    response = shelf[1].post("/api/chat", json={"question": "Qui est Gregor ?", "work_ids": ["ghost"]})
    assert response.status_code == 409
    assert "Metamorphosis" in response.json()["detail"] and "Importe le livre" in response.json()["detail"]


def test_the_counter_ignores_books_without_text(shelf, monkeypatch):
    seen = {}

    def recommend(*args, **kwargs):
        seen["ids"] = kwargs.get("eligible_work_ids", args[4] if len(args) > 4 else None)
        return []
    monkeypatch.setattr(api_module, "recommend_books_for_customer", recommend)
    assert shelf[1].post("/api/bookshop/recommend", json={"query": "un roman court"}).status_code == 200
    assert seen["ids"] == ["demo"]


def test_health_reports_the_model_and_the_index(shelf, monkeypatch):
    assistant, client = shelf
    assistant.llm = provider(monkeypatch, [SMALL], default_model="qwen3.5:9b", substitute=True)
    assistant.model = "qwen3.5:9b"
    assistant.hybrid_retriever = SimpleNamespace(
        graph=SimpleNamespace(available=False), semantic=SimpleNamespace(progress=(10, 40), model="qwen3-embedding:0.6b"))
    body = client.get("/api/health").json()
    assert body["model_available"] is True and body["model"] == SMALL[0] and SMALL[0] in body["model_message"]
    assert body["installed_models"] == [SMALL[0]]
    assert body["semantic"] is False and body["semantic_progress"] == {"embedded": 10, "total": 40}

    assistant.llm.substitute = False
    body = client.get("/api/health").json()
    assert body["model_available"] is False and "ollama pull qwen3.5:9b" in body["model_message"]


def test_the_chat_route_returns_a_model_failure_as_an_answer(shelf):
    assistant, client = shelf
    assistant.answer = lambda question, **kwargs: LiteraryAssistant._unavailable_answer(question, [], ModelUnavailable("Ollama ne répond pas."))
    response = client.post("/api/chat", json={"question": "Que dit le livre ?", "work_ids": ["demo"]})
    assert response.status_code == 200
    assert response.json()["answer_kind"] == "model_unavailable"
    assert response.json()["content"].startswith("Ollama ne répond pas.")


def test_an_answer_that_ends_late_is_still_delivered(shelf, monkeypatch):
    """The work is done: a 504 would only throw it away."""
    from security.budget import current_budget
    assistant, client = shelf
    normal = assistant.answer

    def slow(question, **kwargs):
        current_budget.get().seconds = 0
        return normal(question, **kwargs)
    assistant.answer = slow
    assert client.post("/api/chat", json={"question": "Que dit le livre ?", "work_ids": ["demo"]}).status_code == 200
