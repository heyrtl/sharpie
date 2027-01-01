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


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
