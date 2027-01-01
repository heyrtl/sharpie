import json

import pytest

import utils


@pytest.fixture
def prompt_payload():
    return {
        "system_prompt": "You are a helpful assistant.",
        "user_prompt": "Say hello",
        "model": "qwen2.5:3b",
        "response": "Hello!",
    }


def test_root(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["service"] == "Sharpie API"


def test_create_and_fetch_prompt(client, prompt_payload):
    created = client.post("/api/prompts", json=prompt_payload)
    assert created.status_code == 200
    body = created.json()
    assert len(body["id"]) == 6
    assert body["url"] == f"/p/{body['id']}"

    fetched = client.get(f"/api/prompts/{body['id']}")
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["system_prompt"] == prompt_payload["system_prompt"]
    assert data["user_prompt"] == prompt_payload["user_prompt"]
    assert data["response"] == "Hello!"
    assert data["hits"] == 1

    # A second fetch increments the hit counter.
    again = client.get(f"/api/prompts/{body['id']}").json()
    assert again["hits"] == 2


def test_fetch_missing_prompt_returns_404(client):
    res = client.get("/api/prompts/doesnotexist")
    assert res.status_code == 404


def test_fork_prompt_creates_independent_copy(client, prompt_payload):
    parent_id = client.post("/api/prompts", json=prompt_payload).json()["id"]

    fork_body = {
        "parent_id": parent_id,
        "system_prompt": "Be terse.",
        "user_prompt": "Say hi",
        "model": prompt_payload["model"],
    }
    forked = client.post(f"/api/prompts/{parent_id}/fork", json=fork_body)
    assert forked.status_code == 200
    fork_id = forked.json()["id"]
    assert fork_id != parent_id

    fork_data = client.get(f"/api/prompts/{fork_id}").json()
    assert fork_data["system_prompt"] == "Be terse."
    assert fork_data["response"] == ""

    parent_data = client.get(f"/api/prompts/{parent_id}").json()
    assert parent_data["system_prompt"] == prompt_payload["system_prompt"]


def test_fork_missing_parent_returns_404(client, prompt_payload):
    res = client.post(
        "/api/prompts/nope/fork",
        json={
            "parent_id": "nope",
            "system_prompt": prompt_payload["system_prompt"],
            "user_prompt": prompt_payload["user_prompt"],
            "model": prompt_payload["model"],
        },
    )
    assert res.status_code == 404


def test_generate_validation_error(client):
    res = client.post("/api/generate", json={"system_prompt": "hi"})
    assert res.status_code == 422


class _FakeStreamResponse:
    def __init__(self, lines):
        self._lines = lines

    def raise_for_status(self):
        return None

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _FakeAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    def stream(self, method, url, json=None):
        assert url.endswith("/api/generate")
        assert json["stream"] is True
        return _FakeStreamResponse(
            [
                '{"response": "Hel", "done": false}',
                "",
                '{"response": "lo", "done": false}',
                '{"response": "", "done": true}',
            ]
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def test_generate_streams_sse_events(client, monkeypatch, prompt_payload):
    monkeypatch.setattr(utils.httpx, "AsyncClient", _FakeAsyncClient)

    res = client.post(
        "/api/generate",
        json={
            "system_prompt": prompt_payload["system_prompt"],
            "user_prompt": prompt_payload["user_prompt"],
            "model": prompt_payload["model"],
        },
    )
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")

    events = [
        json.loads(line[len("data: "):])
        for line in res.text.splitlines()
        if line.startswith("data: ")
    ]
    assert "".join(e.get("text", "") for e in events) == "Hello"
    assert events[-1] == {"done": True}


class _FailingAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    def stream(self, *args, **kwargs):
        raise utils.httpx.ConnectError("connection refused")

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


def test_generate_reports_ollama_errors_as_sse(client, monkeypatch, prompt_payload):
    monkeypatch.setattr(utils.httpx, "AsyncClient", _FailingAsyncClient)

    res = client.post(
        "/api/generate",
        json={
            "system_prompt": prompt_payload["system_prompt"],
            "user_prompt": prompt_payload["user_prompt"],
            "model": prompt_payload["model"],
        },
    )
    assert res.status_code == 200
    events = [
        json.loads(line[len("data: "):])
        for line in res.text.splitlines()
        if line.startswith("data: ")
    ]
    assert "error" in events[0]
