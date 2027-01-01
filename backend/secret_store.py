"""Local secrets store for Sharpie.

Sharpie is self-hosted: cloud provider keys stay on the machine running the
backend. Keys can be stored with the ``secrets`` CLI (``python cli.py secrets
set ...``) in a local JSON file with owner-only permissions, or provided via
environment variables.

The store is read from disk on every lookup, so ``secrets set/remove`` takes
effect immediately without restarting the backend. Values stored in the
secrets file take precedence over environment variables.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Optional


class SecretStoreError(Exception):
    """Raised when the secrets file exists but cannot be read or parsed."""


EXTRA_SETTING_NAMES = ("ANTHROPIC_MAX_TOKENS", "ANTHROPIC_VERSION")


def allowed_names() -> List[str]:
    """Every provider setting that may be stored in the secrets file."""
    from providers import PROVIDERS

    names = set(EXTRA_SETTING_NAMES)
    for provider in PROVIDERS.values():
        names.update(provider.key_envs)
        names.add(provider.base_url_env)
        names.add(provider.models_env)
    return sorted(names)


def resolve_name(raw: str) -> Optional[str]:
    """Normalize a provider alias or setting name to its canonical name.

    Accepts exact setting names (``ANTHROPIC_API_KEY``), case-insensitive
    versions, and provider ids (``anthropic`` -> ``ANTHROPIC_API_KEY``).
    """
    if not raw or not raw.strip():
        return None
    candidate = raw.strip().upper()
    if candidate in allowed_names():
        return candidate

    from providers import PROVIDERS

    provider = PROVIDERS.get(raw.strip().lower())
    if provider is not None:
        return provider.key_env
    return None


def secrets_path() -> Path:
    """Location of the local secrets file.

    Precedence: ``SHARPIE_SECRETS_FILE``, then ``secrets.json`` next to the
    SQLite database (``/app/data`` in Docker), then ``~/.config/sharpie``.
    """
    override = os.getenv("SHARPIE_SECRETS_FILE", "").strip()
    if override:
        return Path(override).expanduser()

    db_path = os.getenv("DATABASE_PATH", "").strip()
    if db_path:
        return Path(db_path).expanduser().resolve().parent / "secrets.json"

    return Path.home() / ".config" / "sharpie" / "secrets.json"


def read_secrets() -> Dict[str, str]:
    """Read stored secrets, raising ``SecretStoreError`` on corrupt files."""
    path = secrets_path()
    if not path.exists():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SecretStoreError(f"Could not read secrets file {path}: {exc}") from exc
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise SecretStoreError(f"Secrets file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SecretStoreError(f"Secrets file {path} must contain a JSON object")
    return {
        key: value
        for key, value in data.items()
        if isinstance(key, str) and isinstance(value, str)
    }


def load_secrets() -> Dict[str, str]:
    """Tolerant read used at request time; corrupt/missing files mean none."""
    try:
        return read_secrets()
    except SecretStoreError:
        return {}


def get_setting(name: str, default: str = "") -> str:
    """Resolve a provider setting from the secrets file or environment.

    Stored secrets override environment variables so ``secrets set`` can
    rotate a key without touching the environment.
    """
    secret = load_secrets().get(name, "")
    if secret.strip():
        return secret.strip()
    return os.getenv(name, default) or ""


def _write(path: Path, data: Dict[str, str]) -> None:
    if not path.parent.exists():
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            # Only tighten directories we created ourselves.
            os.chmod(path.parent, 0o700)
        except OSError:
            pass

    fd, tmp_name = tempfile.mkstemp(prefix=".secrets-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        try:
            os.chmod(tmp_name, 0o600)
        except OSError:
            pass
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def validate_value(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError("Secret value cannot be empty")
    if any(ch in cleaned for ch in "\r\n"):
        raise ValueError("Secret value must be a single line")
    return cleaned


def set_secret(raw_name: str, value: str) -> str:
    """Store (or replace) a secret and return its canonical setting name."""
    name = resolve_name(raw_name)
    if name is None:
        raise ValueError(
            f"Unknown secret name {raw_name!r}. Try a provider id such as "
            f"'anthropic', 'deepseek', or a setting name like "
            f"'ANTHROPIC_API_KEY'."
        )
    cleaned = validate_value(value)
    path = secrets_path()
    data = read_secrets()
    data[name] = cleaned
    _write(path, data)
    return name


def remove_secret(raw_name: str) -> Optional[str]:
    """Remove a stored secret; returns its canonical name if it existed."""
    name = resolve_name(raw_name)
    if name is None:
        raise ValueError(f"Unknown secret name {raw_name!r}")
    path = secrets_path()
    data = read_secrets()
    if name not in data:
        return None
    del data[name]
    _write(path, data)
    return name


def mask_value(value: str) -> str:
    """Mask a secret for display, revealing at most the last 4 characters."""
    if len(value) < 12:
        return "****"
    return f"****{value[-4:]}"
