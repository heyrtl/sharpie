import os
import sys
import tempfile
from pathlib import Path

import pytest

# Point the app at a throwaway database before any app module is imported.
_TMP_DIR = tempfile.mkdtemp(prefix="sharpie-test-")
os.environ["DATABASE_PATH"] = os.path.join(_TMP_DIR, "sharpie.db")
os.environ["OLLAMA_HOST"] = "http://ollama.invalid"

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
import utils  # noqa: E402
from fakes import FakeAsyncClient  # noqa: E402


_PROVIDER_ENV_VARS = (
    "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODELS",
    "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "ANTHROPIC_MODELS",
    "ANTHROPIC_MAX_TOKENS", "ANTHROPIC_VERSION",
    "GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_BASE_URL", "GEMINI_MODELS",
    "DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL", "DEEPSEEK_MODELS",
    "GROQ_API_KEY", "GROQ_BASE_URL", "GROQ_MODELS",
    "MISTRAL_API_KEY", "MISTRAL_BASE_URL", "MISTRAL_MODELS",
    "XAI_API_KEY", "XAI_BASE_URL", "XAI_MODELS",
    "OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "OPENROUTER_MODELS",
    "PERPLEXITY_API_KEY", "PERPLEXITY_BASE_URL", "PERPLEXITY_MODELS",
    "TOGETHER_API_KEY", "TOGETHER_BASE_URL", "TOGETHER_MODELS",
)


@pytest.fixture(autouse=True)
def _clean_provider_env(monkeypatch):
    """Keep tests independent from API keys that may exist on the host."""
    for var in _PROVIDER_ENV_VARS:
        monkeypatch.delenv(var, raising=False)


@pytest.fixture(autouse=True)
def _isolated_secrets_file(monkeypatch, tmp_path):
    """Never let tests read or write the host's secrets file."""
    monkeypatch.setenv("SHARPIE_SECRETS_FILE", str(tmp_path / "secrets.json"))


@pytest.fixture
def fake_client(monkeypatch):
    FakeAsyncClient.get_handler = None
    FakeAsyncClient.stream_handler = None
    FakeAsyncClient.last_stream = None
    monkeypatch.setattr(utils.httpx, "AsyncClient", FakeAsyncClient)
    return FakeAsyncClient


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
