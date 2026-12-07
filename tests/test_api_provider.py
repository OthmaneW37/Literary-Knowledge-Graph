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
    monkeypatch.delenv("LLM_API_BASE_URL", raising=False)  # a local .env may name another API
    assert ApiSettings.from_env().host == "api.mistral.ai"


def test_reasoning_models_get_room_to_think_before_answering():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "[1, 2]"}}]})

    settings = ApiSettings(base_url="https://api.example.test/v1", api_key="k", model="gpt-oss",
                           reasoning_effort="low", reasoning_reserve=1024)
    provider = ApiProvider(settings, client=httpx.Client(transport=httpx.MockTransport(handler)))
    provider.chat(model="m", messages=[{"role": "user", "content": "rank"}], options={"num_predict": 80})

    # An 80-token ranking budget would be eaten by hidden reasoning.
    assert seen["body"]["reasoning_effort"] == "low"
    assert seen["body"]["max_tokens"] == 80 + 1024


def test_rate_limits_are_retried_as_the_provider_asks(monkeypatch):
    calls = []
    monkeypatch.setattr("llm.api_provider.time.sleep", lambda seconds: calls.append(("sleep", seconds)))

    def handler(request):
        calls.append("call")
        if calls.count("call") < 3:
            return httpx.Response(429, headers={"retry-after": "0.7"}, json={"error": "slow down"})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    response = _provider(handler).chat(model="m", messages=[{"role": "user", "content": "x"}])

    assert response["message"]["content"] == "ok"
    assert calls == ["call", ("sleep", 0.7), "call", ("sleep", 0.7), "call"]


def test_persistent_rate_limit_gives_up_with_a_clear_message(monkeypatch):
    monkeypatch.setattr("llm.api_provider.time.sleep", lambda seconds: None)
    provider = _provider(lambda request: httpx.Response(429, headers={"retry-after": "1"}))
    with pytest.raises(RuntimeError, match="limite"):
        provider.chat(model="m", messages=[{"role": "user", "content": "x"}])


def test_settings_read_reasoning_options_from_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("LLM_API_REASONING_EFFORT", "LOW")
    monkeypatch.setenv("LLM_API_REASONING_RESERVE", "512")
    settings = ApiSettings.from_env()
    assert settings.reasoning_effort == "low" and settings.reasoning_reserve == 512
