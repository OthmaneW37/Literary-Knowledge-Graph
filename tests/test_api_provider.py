import json

import httpx
import pytest

from llm.api_provider import ApiProvider, ApiSettings, RoutedProvider, current_backend

SETTINGS = ApiSettings(base_url="https://api.example.test/v1", api_key="test-key", model="small-model")


def _provider(handler):
    return ApiProvider(SETTINGS, client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_engine_calls_become_chat_completions_with_the_api_model():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"role": "assistant", "content": '{"answer": "ok"}'}}]})

    schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
    response = _provider(handler).chat(
        model="qwen3.5:9b", messages=[{"role": "user", "content": "Bonjour"}], format=schema, think=False,
        options={"temperature": 0.1, "num_predict": 300, "num_ctx": 8192}, keep_alive="10m")

    assert response["message"]["content"] == '{"answer": "ok"}'
    assert seen["url"] == "https://api.example.test/v1/chat/completions"
    assert seen["auth"] == "Bearer test-key"
    body = seen["body"]
    assert body["model"] == "small-model"  # never the local model name
    assert body["max_tokens"] == 300 and body["temperature"] == 0.1
    assert body["response_format"]["json_schema"]["schema"] == schema
    assert "keep_alive" not in body and "think" not in body and "options" not in body


def test_api_errors_are_explained_without_the_key():
    provider = _provider(lambda request: httpx.Response(401, json={"error": "bad key"}))
    with pytest.raises(RuntimeError) as error:
        provider.chat(model="m", messages=[{"role": "user", "content": "x"}])
    assert "LLM_API_KEY" in str(error.value) and "test-key" not in str(error.value)


class _Local:
    name = "ollama"

    def chat(self, **kwargs):
        return {"message": {"content": "local"}}

    def embed(self, **kwargs):
        return {"embeddings": [[1.0]]}


def test_each_request_chooses_local_or_api_and_embeddings_stay_local():
    remote = _provider(lambda request: httpx.Response(200, json={"choices": [{"message": {"content": "api"}}]}))
    routed = RoutedProvider(_Local(), remote)

    assert routed.chat(messages=[])["message"]["content"] == "local"
    token = current_backend.set("api")
    try:
        assert routed.chat(messages=[])["message"]["content"] == "api"
        assert routed.active_model("qwen3.5:9b") == "small-model (API)"
        assert routed.embed(input=["x"]) == {"embeddings": [[1.0]]}
    finally:
        current_backend.reset(token)
    assert routed.active_model("qwen3.5:9b") == "qwen3.5:9b"


def test_without_a_key_no_api_is_offered(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert ApiSettings.from_env() is None
    monkeypatch.setenv("LLM_API_KEY", "k")
    assert ApiSettings.from_env().host == "api.mistral.ai"
