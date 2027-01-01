import io
import os
import stat

import pytest

import cli
import secret_store
from fakes import FakeResponse
from providers import PROVIDERS


def _ollama_tags(url, kwargs):
    assert url.endswith("/api/tags")
    return FakeResponse(json_data={"models": [{"name": "qwen2.5:3b"}]})


# ---------------------------------------------------------------------------
# Store basics
# ---------------------------------------------------------------------------


def test_set_list_remove_secret(tmp_path):
    path = secret_store.secrets_path()
    assert str(path).startswith(str(tmp_path))

    name = secret_store.set_secret("anthropic", "sk-ant-test-1234567890")
    assert name == "ANTHROPIC_API_KEY"
    assert path.exists()
    assert secret_store.load_secrets() == {"ANTHROPIC_API_KEY": "sk-ant-test-1234567890"}

    if os.name != "nt":
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600

    removed = secret_store.remove_secret("anthropic")
    assert removed == "ANTHROPIC_API_KEY"
    assert secret_store.load_secrets() == {}


def test_secret_store_resolves_aliases_and_setting_names():
    assert secret_store.resolve_name("anthropic") == "ANTHROPIC_API_KEY"
    assert secret_store.resolve_name("anthropic_api_key") == "ANTHROPIC_API_KEY"
    assert secret_store.resolve_name("DeepSeek") == "DEEPSEEK_API_KEY"
    assert secret_store.resolve_name("DEEPSEEK_MODELS") == "DEEPSEEK_MODELS"
    assert secret_store.resolve_name("GOOGLE_API_KEY") == "GOOGLE_API_KEY"
    assert secret_store.resolve_name("ANTHROPIC_MAX_TOKENS") == "ANTHROPIC_MAX_TOKENS"
    assert secret_store.resolve_name("bogus") is None
    assert secret_store.resolve_name("") is None


def test_set_secret_rejects_unknown_name_and_bad_values():
    with pytest.raises(ValueError):
        secret_store.set_secret("not_a_provider", "value")
    with pytest.raises(ValueError):
        secret_store.set_secret("anthropic", "   ")
    with pytest.raises(ValueError):
        secret_store.set_secret("anthropic", "line1\nline2")
    assert secret_store.load_secrets() == {}


def test_stored_secret_overrides_env(monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-env")
    assert secret_store.get_setting("DEEPSEEK_API_KEY") == "sk-env"

    secret_store.set_secret("deepseek", "sk-stored")
    assert secret_store.get_setting("DEEPSEEK_API_KEY") == "sk-stored"

    secret_store.remove_secret("deepseek")
    assert secret_store.get_setting("DEEPSEEK_API_KEY") == "sk-env"


def test_empty_stored_value_falls_back_to_env(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-env")
    secret_store.set_secret("GROQ_API_KEY", "gsk-stored")
    data = secret_store.read_secrets()
    data["GROQ_API_KEY"] = "   "
    secret_store._write(secret_store.secrets_path(), data)
    assert secret_store.get_setting("GROQ_API_KEY") == "gsk-env"


def test_secrets_path_prefers_explicit_override(monkeypatch, tmp_path):
    override = tmp_path / "custom" / "keys.json"
    monkeypatch.setenv("SHARPIE_SECRETS_FILE", str(override))
    assert secret_store.secrets_path() == override


def test_secrets_path_derives_from_database_path(monkeypatch, tmp_path):
    monkeypatch.delenv("SHARPIE_SECRETS_FILE", raising=False)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "data" / "sharpie.db"))
    assert secret_store.secrets_path() == (tmp_path / "data" / "secrets.json").resolve()


def test_secrets_path_defaults_to_user_config(monkeypatch, tmp_path):
    monkeypatch.delenv("SHARPIE_SECRETS_FILE", raising=False)
    monkeypatch.delenv("DATABASE_PATH", raising=False)
    monkeypatch.setattr(
        secret_store.Path, "home", classmethod(lambda cls: tmp_path)
    )
    assert secret_store.secrets_path() == tmp_path / ".config" / "sharpie" / "secrets.json"


def test_corrupt_secrets_file_is_tolerated_at_runtime(tmp_path):
    path = secret_store.secrets_path()
    path.write_text("{not json", encoding="utf-8")

    assert secret_store.load_secrets() == {}
    assert secret_store.get_setting("ANTHROPIC_API_KEY") == ""

    with pytest.raises(secret_store.SecretStoreError):
        secret_store.read_secrets()


def test_mask_value_hides_secret_bodies():
    assert secret_store.mask_value("sk-ant-super-secret-value-9876") == "****9876"
    assert secret_store.mask_value("short") == "****"
    assert secret_store.mask_value("12345678901") == "****"


# ---------------------------------------------------------------------------
# Provider integration
# ---------------------------------------------------------------------------


def test_provider_reads_stored_secret():
    provider = PROVIDERS["anthropic"]
    assert provider.is_configured() is False

    secret_store.set_secret("anthropic", "sk-ant-stored")
    assert provider.is_configured() is True
    assert provider.api_key() == "sk-ant-stored"

    secret_store.remove_secret("anthropic")
    assert provider.is_configured() is False


def test_gemini_reads_google_api_key_alias_from_secret_store():
    provider = PROVIDERS["gemini"]
    secret_store.set_secret("GOOGLE_API_KEY", "google-key-123456")
    assert provider.is_configured() is True
    assert provider.api_key() == "google-key-123456"


def test_provider_models_and_base_url_from_secret_store():
    provider = PROVIDERS["deepseek"]
    secret_store.set_secret("deepseek", "sk-ds-1234567890")
    secret_store.set_secret("DEEPSEEK_BASE_URL", "https://proxy.example/v1/")
    secret_store.set_secret("DEEPSEEK_MODELS", "deepseek-chat, my-model")

    assert provider.base_url_value() == "https://proxy.example/v1"
    assert provider.models() == ["deepseek-chat", "my-model"]


def test_models_endpoint_lists_provider_configured_by_stored_secret(
    client, fake_client
):
    secret_store.set_secret("anthropic", "sk-ant-stored")
    fake_client.get_handler = _ollama_tags

    res = client.get("/api/models")
    assert res.status_code == 200
    body = res.json()
    assert "anthropic/claude-sonnet-4-20250514" in body["models"]
    by_id = {p["id"]: p for p in body["providers"]}
    assert by_id["anthropic"]["configured"] is True
    assert by_id["deepseek"]["configured"] is False


def test_generate_uses_stored_secret(client, fake_client):
    secret_store.set_secret("anthropic", "sk-ant-stored-key")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=[
            'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hi"}}',
            'data: {"type":"message_stop"}',
        ]
    )

    res = client.post(
        "/api/generate",
        json={
            "system_prompt": "sys",
            "user_prompt": "hi",
            "model": "anthropic/claude-sonnet-4-20250514",
        },
    )

    assert res.status_code == 200
    assert fake_client.last_stream["headers"]["x-api-key"] == "sk-ant-stored-key"


def test_generate_uses_stored_base_url_and_key(client, fake_client):
    secret_store.set_secret("openai", "sk-local")
    secret_store.set_secret("OPENAI_BASE_URL", "http://localhost:1234/v1")
    fake_client.stream_handler = lambda url, kwargs: FakeResponse(
        lines=['data: {"choices":[{"delta":{"content":"Hi"}}]}', "data: [DONE]"]
    )

    res = client.post(
        "/api/generate",
        json={"system_prompt": "sys", "user_prompt": "hi", "model": "openai/local-llama"},
    )

    assert res.status_code == 200
    assert fake_client.last_stream["url"] == "http://localhost:1234/v1/chat/completions"
    assert fake_client.last_stream["json"]["model"] == "local-llama"
    assert fake_client.last_stream["headers"]["Authorization"] == "Bearer sk-local"


def test_health_reports_provider_enabled_by_stored_secret(client, fake_client):
    secret_store.set_secret("deepseek", "sk-ds-1234567890")
    fake_client.get_handler = _ollama_tags

    body = client.get("/health").json()
    assert body["providers"]["deepseek"] == "configured"
    assert body["providers"]["openai"] == "not_configured"


def test_anthropic_max_tokens_can_come_from_secret_store(monkeypatch):
    import asyncio
    import utils

    captured = {}

    class CaptureClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def stream(self, method, url, **kwargs):
            captured.update(kwargs)
            return FakeResponse(lines=['data: {"type":"message_stop"}'])

    monkeypatch.setattr(utils.httpx, "AsyncClient", CaptureClient)
    secret_store.set_secret("ANTHROPIC_MAX_TOKENS", "1234")

    async def collect():
        return [
            chunk
            async for chunk in utils.stream_anthropic_response(
                "https://api.anthropic.com/v1", "key", "claude", "sys", "hi"
            )
        ]

    asyncio.run(collect())
    assert captured["json"]["max_tokens"] == 1234


# ---------------------------------------------------------------------------
# CLI: python cli.py secrets ...
# ---------------------------------------------------------------------------


def test_cli_secrets_set_prompts_hidden(monkeypatch, capsys):
    monkeypatch.setattr(
        cli.getpass, "getpass", lambda prompt="": "sk-ant-cli-secret-12345"
    )

    assert cli.main(["secrets", "set", "anthropic"]) == 0

    out = capsys.readouterr().out
    assert "Stored ANTHROPIC_API_KEY" in out
    assert "sk-ant-cli-secret-12345" not in out
    assert secret_store.load_secrets()["ANTHROPIC_API_KEY"] == "sk-ant-cli-secret-12345"


def test_cli_secrets_set_reads_from_stdin(monkeypatch, capsys):
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO("sk-ds-from-stdin\n"))

    assert cli.main(["secrets", "set", "deepseek", "--stdin"]) == 0

    assert secret_store.load_secrets()["DEEPSEEK_API_KEY"] == "sk-ds-from-stdin"


def test_cli_secrets_list_masks_values(monkeypatch, capsys):
    secret_store.set_secret("anthropic", "sk-ant-super-secret-value-9876")

    assert cli.main(["secrets", "list"]) == 0

    out = capsys.readouterr().out
    assert "ANTHROPIC_API_KEY" in out
    assert "****9876" in out
    assert "super-secret" not in out


def test_cli_secrets_list_when_empty(capsys):
    assert cli.main(["secrets", "list"]) == 0
    out = capsys.readouterr().out
    assert "No secrets stored" in out
    assert "secrets set" in out


def test_cli_secrets_remove(monkeypatch, capsys):
    secret_store.set_secret("mistral", "mistral-key-123456")

    assert cli.main(["secrets", "remove", "mistral"]) == 0
    assert secret_store.load_secrets() == {}
    capsys.readouterr()

    # Removing again reports nothing stored.
    assert cli.main(["secrets", "rm", "mistral"]) == 1
    assert "No stored secret" in capsys.readouterr().out


def test_cli_secrets_set_unknown_name(capsys):
    assert cli.main(["secrets", "set", "nope"]) == 1
    err = capsys.readouterr().err
    assert "unknown secret" in err
    assert "ANTHROPIC_API_KEY" in err


def test_cli_secrets_path(capsys):
    assert cli.main(["secrets", "path"]) == 0
    assert capsys.readouterr().out.strip() == str(secret_store.secrets_path())


def test_cli_secrets_list_reports_corrupt_file(capsys):
    path = secret_store.secrets_path()
    path.write_text("not-json", encoding="utf-8")

    assert cli.main(["secrets", "list"]) == 1
    assert "not valid JSON" in capsys.readouterr().err
