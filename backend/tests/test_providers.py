import asyncio
import json

import pytest

import utils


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


@pytest.fixture
def openai_env(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.test/v1/")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("OPENAI_MODELS", raising=False)


def _events(sse_text):
    return [
        json.loads(line[len("data: "):])
        for line in sse_text.splitlines()
        if line.startswith("data: ")
    ]


def test_get_openai_config_strips_values(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", " https://api.example.test/v1/ ")
    monkeypatch.setenv("OPENAI_API_KEY", " sk-test ")
    monkeypatch.setenv("OPENAI_MODELS", "gpt-4o-mini, llama-3.1-8b ,,")

    base_url, api_key, models = utils.get_openai_config()
    assert base_url == "https://api.example.test/v1"
    assert api_key == "sk-test"
    assert models == ["gpt-4o-mini", "llama-3.1-8b"]


def test_is_remote_model():
    assert utils.is_remote_model("openai/gpt-4o-mini")
    assert not utils.is_remote_model("qwen2.5:3b")


def test_fetch_openai_models_uses_override(monkeypatch, fake_client):
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.test/v1")
    monkeypatch.setenv("OPENAI_MODELS", "gpt-4o-mini,llama-3.1-8b")

    def unexpected_get(url, kwargs):
        raise AssertionError("network should not be used when OPENAI_MODELS is set")

    fake_client.get_handler = unexpected_get
    models = asyncio.run(utils.fetch_openai_models())
    assert models == ["openai/gpt-4o-mini", "openai/llama-3.1-8b"]


def test_fetch_openai_models_from_endpoint(openai_env, fake_client):
    seen = {}

    def get_handler(url, kwargs):
        seen["url"] = url
        seen["headers"] = kwargs.get("headers", {})
        return FakeResponse(
            json_data={"data": [{"id": "gpt-4o-mini"}, {"id": "gpt-4o"}]}
        )

    fake_client.get_handler = get_handler
    models = asyncio.run(utils.fetch_openai_models())

    assert seen["url"] == "https://api.example.test/v1/models"
    assert seen["headers"]["Authorization"] == "Bearer sk-test"
    assert models == ["openai/gpt-4o-mini", "openai/gpt-4o"]


def test_stream_openai_response(openai_env, fake_client):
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


def test_stream_openai_response_omits_empty_system_prompt(openai_env, fake_client):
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


def test_stream_openai_response_surfaces_provider_error(openai_env, fake_client):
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


def test_models_endpoint_merges_providers(client, fake_client, openai_env, monkeypatch):
    monkeypatch.setenv("OPENAI_MODELS", "gpt-4o-mini,llama-3.1-8b")

    def get_handler(url, kwargs):
        if url.endswith("/api/tags"):
            return FakeResponse(
                json_data={"models": [{"name": "qwen2.5:3b"}, {"name": "mistral:7b"}]}
            )
        raise AssertionError(f"unexpected GET {url}")

    fake_client.get_handler = get_handler

    res = client.get("/api/models")
    assert res.status_code == 200
    assert res.json()["models"] == [
        "qwen2.5:3b",
        "mistral:7b",
        "openai/gpt-4o-mini",
        "openai/llama-3.1-8b",
    ]


def test_models_endpoint_works_when_only_remote_available(
    client, fake_client, openai_env, monkeypatch
):
    monkeypatch.setenv("OPENAI_MODELS", "gpt-4o-mini")

    def get_handler(url, kwargs):
        raise utils.httpx.ConnectError("ollama down")

    fake_client.get_handler = get_handler

    res = client.get("/api/models")
    assert res.status_code == 200
    assert res.json()["models"] == ["openai/gpt-4o-mini"]


def test_generate_routes_remote_model_to_provider(client, fake_client, openai_env):
    lines = [
        'data: {"choices":[{"delta":{"content":"Hi"}}]}',
        "data: [DONE]",
    ]
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(lines=lines)

    res = client.post(
        "/api/generate",
        json={
            "system_prompt": "Be terse.",
            "user_prompt": "Say hi",
            "model": "openai/gpt-4o-mini",
        },
    )

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == (
        "https://api.example.test/v1/chat/completions"
    )
    assert fake_client.last_stream["json"]["model"] == "gpt-4o-mini"
    events = _events(res.text)
    assert "".join(e.get("text", "") for e in events) == "Hi"
    assert events[-1] == {"done": True}


def test_generate_remote_model_without_provider_config_returns_400(
    client, monkeypatch
):
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    res = client.post(
        "/api/generate",
        json={
            "system_prompt": "Be terse.",
            "user_prompt": "Say hi",
            "model": "openai/gpt-4o-mini",
        },
    )
    assert res.status_code == 400
    assert "not configured" in res.json()["detail"].lower()
