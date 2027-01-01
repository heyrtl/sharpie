import asyncio
import json

import pytest

import providers
import utils
from providers import PROVIDERS, resolve_model


class FakeResponse:
    def __init__(self, *, json_data=None, lines=None, status_code=200):
        self._json = json_data
        self._lines = lines or []
        self.status_code = status_code

    def json(self):
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            request = utils.httpx.Request("GET", "http://test")
            raise utils.httpx.HTTPStatusError(
                "error", request=request, response=self
            )

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeAsyncClient:
    """Configurable stand-in for httpx.AsyncClient."""

    get_handler = None
    stream_handler = None
    last_stream = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url, **kwargs):
        return FakeAsyncClient.get_handler(url, kwargs)

    def stream(self, method, url, **kwargs):
        FakeAsyncClient.last_stream = {"method": method, "url": url, **kwargs}
        return FakeAsyncClient.stream_handler(url, kwargs)


@pytest.fixture
def fake_client(monkeypatch):
    FakeAsyncClient.get_handler = None
    FakeAsyncClient.stream_handler = None
    FakeAsyncClient.last_stream = None
    monkeypatch.setattr(utils.httpx, "AsyncClient", FakeAsyncClient)
    return FakeAsyncClient


def _events(sse_text):
    return [
        json.loads(line[len("data: "):])
        for line in sse_text.splitlines()
        if line.startswith("data: ")
    ]


def _ollama_tags(url, kwargs):
    assert url.endswith("/api/tags")
    return FakeResponse(
        json_data={"models": [{"name": "qwen2.5:3b"}, {"name": "mistral:7b"}]}
    )


# ---------------------------------------------------------------------------
# Provider registry / resolution
# ---------------------------------------------------------------------------


def test_registry_includes_major_providers():
    expected = {
        "openai", "anthropic", "gemini", "deepseek", "groq",
        "mistral", "xai", "openrouter", "perplexity", "together",
    }
    assert expected.issubset(PROVIDERS.keys())
    for provider in PROVIDERS.values():
        assert provider.default_models, f"{provider.id} has no default models"
        assert provider.key_env


def test_resolve_model_routes_by_prefix():
    provider, model_id = resolve_model("anthropic/claude-sonnet-4-20250514")
    assert provider.id == "anthropic"
    assert provider.api == "anthropic"
    assert model_id == "claude-sonnet-4-20250514"

    provider, model_id = resolve_model("deepseek/deepseek-chat")
    assert provider.id == "deepseek"
    assert model_id == "deepseek-chat"

    # Model names containing slashes keep everything after the first segment.
    provider, model_id = resolve_model("openrouter/openai/gpt-4o-mini")
    assert provider.id == "openrouter"
    assert model_id == "openai/gpt-4o-mini"


def test_resolve_model_leaves_ollama_models_alone():
    assert resolve_model("qwen2.5:3b") is None
    assert resolve_model("hf.co/bartowski/MN-12B-Mag-Mell-R1-GGUF:Q5_K_M") is None
    assert resolve_model("unknown/model") is None
    assert resolve_model("openai/") is None


def test_provider_configuration_from_env(monkeypatch):
    anthropic = PROVIDERS["anthropic"]
    assert not anthropic.is_configured()

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    assert anthropic.is_configured()
    assert anthropic.api_key() == "sk-ant-test"
    assert anthropic.base_url_value() == "https://api.anthropic.com/v1"
    assert anthropic.models() == list(anthropic.default_models)

    monkeypatch.setenv("ANTHROPIC_MODELS", "claude-sonnet-4-20250514, claude-custom")
    assert anthropic.models() == ["claude-sonnet-4-20250514", "claude-custom"]

    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://proxy.example.test/v1/")
    assert anthropic.base_url_value() == "https://proxy.example.test/v1"


def test_gemini_accepts_google_api_key_fallback(monkeypatch):
    gemini = PROVIDERS["gemini"]
    monkeypatch.setenv("GOOGLE_API_KEY", "google-key")
    assert gemini.is_configured()
    assert gemini.api_key() == "google-key"
    assert gemini.key_env == "GEMINI_API_KEY"


def test_openai_can_be_configured_by_custom_base_without_key(monkeypatch):
    openai = PROVIDERS["openai"]
    assert not openai.is_configured()

    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1234/v1")
    assert openai.is_configured()
    assert openai.api_key() == ""
    assert openai.base_url_value() == "http://localhost:1234/v1"


# ---------------------------------------------------------------------------
# Streaming parsers
# ---------------------------------------------------------------------------


def test_stream_openai_response(fake_client):
    lines = [
        "",
        ": keep-alive",
        'data: {"choices":[{"delta":{"role":"assistant"}}]}',
        'data: {"choices":[{"delta":{"content":"Hel"}}]}',
        'data: {"choices":[{"delta":{"content":"lo"}}]}',
        "data: [DONE]",
    ]
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(lines=lines)

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_openai_response(
                "https://api.example.test/v1",
                "sk-test",
                "gpt-4o-mini",
                "Be terse.",
                "Say hello",
            )
        ]

    chunks = asyncio.run(collect())

    assert fake_client.last_stream["url"] == (
        "https://api.example.test/v1/chat/completions"
    )
    payload = fake_client.last_stream["json"]
    assert payload["model"] == "gpt-4o-mini"
    assert payload["stream"] is True
    assert payload["messages"] == [
        {"role": "system", "content": "Be terse."},
        {"role": "user", "content": "Say hello"},
    ]
    assert fake_client.last_stream["headers"]["Authorization"] == "Bearer sk-test"

    events = _events("".join(chunks))
    assert "".join(e.get("text", "") for e in events) == "Hello"
    assert events[-1] == {"done": True}


def test_stream_openai_response_omits_empty_system_prompt(fake_client):
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"ok"}}]}', "data: [DONE]"]
    )

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_openai_response(
                "https://api.example.test/v1", "sk-test", "gpt-4o-mini", "", "Hi"
            )
        ]

    asyncio.run(collect())
    messages = fake_client.last_stream["json"]["messages"]
    assert messages == [{"role": "user", "content": "Hi"}]


def test_stream_openai_response_surfaces_provider_error(fake_client):
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"error": {"message": "Invalid API key"}}']
    )

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_openai_response(
                "https://api.example.test/v1", "sk-test", "gpt-4o-mini", "sys", "Hi"
            )
        ]

    events = _events("".join(asyncio.run(collect())))
    assert events == [{"error": "Invalid API key"}]


def test_stream_anthropic_response(monkeypatch, fake_client):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    lines = [
        "event: message_start",
        'data: {"type":"message_start","message":{"id":"msg_1"}}',
        "",
        "event: content_block_start",
        'data: {"type":"content_block_start","index":0}',
        "",
        "event: ping",
        'data: {"type":"ping"}',
        "",
        "event: content_block_delta",
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hel"}}',
        "",
        "event: content_block_delta",
        'data: {"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"lo"}}',
        "",
        "event: message_stop",
        'data: {"type":"message_stop"}',
    ]
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(lines=lines)

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_anthropic_response(
                "https://api.anthropic.com/v1",
                "sk-ant-test",
                "claude-sonnet-4-20250514",
                "Be terse.",
                "Say hello",
            )
        ]

    chunks = asyncio.run(collect())

    assert fake_client.last_stream["url"] == "https://api.anthropic.com/v1/messages"
    headers = fake_client.last_stream["headers"]
    assert headers["x-api-key"] == "sk-ant-test"
    assert headers["anthropic-version"] == "2023-06-01"
    payload = fake_client.last_stream["json"]
    assert payload["model"] == "claude-sonnet-4-20250514"
    assert payload["max_tokens"] == 4096
    assert payload["stream"] is True
    assert payload["system"] == "Be terse."
    assert payload["messages"] == [{"role": "user", "content": "Say hello"}]

    events = _events("".join(chunks))
    assert "".join(e.get("text", "") for e in events) == "Hello"
    assert events[-1] == {"done": True}


def test_stream_anthropic_response_omits_empty_system_prompt(fake_client):
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"type":"content_block_delta","delta":{"text":"ok"}}']
    )

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_anthropic_response(
                "https://api.anthropic.com/v1", "k", "claude", "", "Hi"
            )
        ]

    asyncio.run(collect())
    payload = fake_client.last_stream["json"]
    assert "system" not in payload


def test_stream_anthropic_response_surfaces_error_event(fake_client):
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"type":"error","error":{"type":"overloaded_error","message":"Overloaded"}}']
    )

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_anthropic_response(
                "https://api.anthropic.com/v1", "k", "claude", "sys", "Hi"
            )
        ]

    events = _events("".join(asyncio.run(collect())))
    assert events == [{"error": "Overloaded"}]


def test_stream_anthropic_http_error(fake_client):
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=[], status_code=401
    )

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_anthropic_response(
                "https://api.anthropic.com/v1", "bad", "claude", "sys", "Hi"
            )
        ]

    events = _events("".join(asyncio.run(collect())))
    assert events == [{"error": "Anthropic request failed: HTTP 401"}]


# ---------------------------------------------------------------------------
# /api/models
# ---------------------------------------------------------------------------


def test_models_endpoint_lists_configured_providers(
    client, fake_client, monkeypatch
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")
    fake_client.get_handler = _ollama_tags

    res = client.get("/api/models")
    assert res.status_code == 200
    body = res.json()

    models = body["models"]
    assert "qwen2.5:3b" in models
    assert "mistral:7b" in models
    assert "anthropic/claude-sonnet-4-20250514" in models
    assert "deepseek/deepseek-chat" in models
    assert "deepseek/deepseek-reasoner" in models
    # Unconfigured providers expose no models.
    assert not any(m.startswith("openai/") for m in models)

    by_id = {p["id"]: p for p in body["providers"]}
    assert by_id["ollama"]["configured"] is True
    assert by_id["anthropic"]["configured"] is True
    assert "anthropic/claude-sonnet-4-20250514" in by_id["anthropic"]["models"]
    assert by_id["openai"]["configured"] is False
    assert by_id["openai"]["key_env"] == "OPENAI_API_KEY"
    assert by_id["gemini"]["key_env"] == "GEMINI_API_KEY"


def test_models_endpoint_uses_model_overrides(client, fake_client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-test")
    monkeypatch.setenv("GROQ_MODELS", "llama-3.3-70b-versatile,my-custom-model")
    fake_client.get_handler = _ollama_tags

    body = client.get("/api/models").json()
    assert "groq/llama-3.3-70b-versatile" in body["models"]
    assert "groq/my-custom-model" in body["models"]


def test_models_endpoint_discovers_openai_compatible_local_models(
    client, fake_client, monkeypatch
):
    monkeypatch.setenv("OPENAI_BASE_URL", "http://lmstudio.local/v1")

    def get_handler(url, kwargs):
        if url == "http://lmstudio.local/v1/models":
            return FakeResponse(
                json_data={"data": [{"id": "local-llama"}, {"id": "local-qwen"}]}
            )
        return _ollama_tags(url, kwargs)

    fake_client.get_handler = get_handler

    body = client.get("/api/models").json()
    assert "openai/local-llama" in body["models"]
    assert "openai/local-qwen" in body["models"]
    assert not any("gpt-4o" in m for m in body["models"])


def test_models_endpoint_works_when_only_cloud_providers_available(
    client, fake_client, monkeypatch
):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")

    def get_handler(url, kwargs):
        raise utils.httpx.ConnectError("ollama down")

    fake_client.get_handler = get_handler

    res = client.get("/api/models")
    assert res.status_code == 200
    body = res.json()
    assert "deepseek/deepseek-chat" in body["models"]
    by_id = {p["id"]: p for p in body["providers"]}
    assert by_id["ollama"]["configured"] is False
    assert by_id["ollama"]["models"] == []


def test_models_endpoint_502_when_nothing_is_available(client, fake_client):
    def get_handler(url, kwargs):
        raise utils.httpx.ConnectError("ollama down")

    fake_client.get_handler = get_handler

    res = client.get("/api/models")
    assert res.status_code == 502


# ---------------------------------------------------------------------------
# /api/generate routing
# ---------------------------------------------------------------------------


def _post_generate(client, model):
    return client.post(
        "/api/generate",
        json={"system_prompt": "Be terse.", "user_prompt": "Say hi", "model": model},
    )


def test_generate_routes_anthropic_model(client, fake_client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    lines = [
        'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hi"}}',
        'data: {"type":"message_stop"}',
    ]
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(lines=lines)

    res = _post_generate(client, "anthropic/claude-sonnet-4-20250514")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "https://api.anthropic.com/v1/messages"
    assert fake_client.last_stream["headers"]["x-api-key"] == "sk-ant-test"
    assert fake_client.last_stream["json"]["model"] == "claude-sonnet-4-20250514"
    events = _events(res.text)
    assert "".join(e.get("text", "") for e in events) == "Hi"
    assert events[-1] == {"done": True}


def test_generate_routes_deepseek_model(client, fake_client, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=[
            'data: {"choices":[{"delta":{"content":"Hi"}}]}',
            "data: [DONE]",
        ]
    )

    res = _post_generate(client, "deepseek/deepseek-chat")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "https://api.deepseek.com/v1/chat/completions"
    assert fake_client.last_stream["headers"]["Authorization"] == "Bearer sk-deepseek"
    assert fake_client.last_stream["json"]["model"] == "deepseek-chat"
    assert _events(res.text)[-1] == {"done": True}


def test_generate_routes_gemini_model(client, fake_client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-key")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"Hi"}}]}', "data: [DONE]"]
    )

    res = _post_generate(client, "gemini/gemini-2.5-flash")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    )
    assert fake_client.last_stream["headers"]["Authorization"] == "Bearer gemini-key"
    assert fake_client.last_stream["json"]["model"] == "gemini-2.5-flash"


def test_generate_routes_openrouter_nested_model_id(client, fake_client, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"Hi"}}]}', "data: [DONE]"]
    )

    res = _post_generate(client, "openrouter/openai/gpt-4o-mini")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert fake_client.last_stream["json"]["model"] == "openai/gpt-4o-mini"


def test_generate_openai_uses_custom_base_when_configured(
    client, fake_client, monkeypatch
):
    monkeypatch.setenv("OPENAI_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "local-key")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"Hi"}}]}', "data: [DONE]"]
    )

    res = _post_generate(client, "openai/local-llama")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "http://localhost:1234/v1/chat/completions"
    assert fake_client.last_stream["headers"]["Authorization"] == "Bearer local-key"
    assert fake_client.last_stream["json"]["model"] == "local-llama"


def test_generate_openai_uses_default_base_with_api_key(
    client, fake_client, monkeypatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"Hi"}}]}', "data: [DONE]"]
    )

    res = _post_generate(client, "openai/gpt-4o-mini")

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "https://api.openai.com/v1/chat/completions"
    assert fake_client.last_stream["json"]["model"] == "gpt-4o-mini"


def test_generate_unconfigured_provider_returns_400_with_env_hint(client):
    res = _post_generate(client, "anthropic/claude-sonnet-4-20250514")
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "Anthropic Claude" in detail
    assert "ANTHROPIC_API_KEY" in detail
