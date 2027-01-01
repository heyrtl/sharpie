"""Cloud model provider registry for Sharpie.

Each provider exposes models through a prefix: for example
``anthropic/claude-sonnet-4-20250514`` or ``deepseek/deepseek-chat``.
Models without a known provider prefix are routed to Ollama.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from secret_store import get_setting


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    api: str  # "openai" (chat completions) or "anthropic" (messages)
    base_url: str
    key_envs: Tuple[str, ...]
    base_url_env: str
    models_env: str
    default_models: Tuple[str, ...] = ()

    @property
    def key_env(self) -> str:
        """Primary environment variable shown to users for the API key."""
        return self.key_envs[0]

    def api_key(self) -> str:
        for env_name in self.key_envs:
            value = get_setting(env_name).strip()
            if value:
                return value
        return ""

    def has_base_override(self) -> bool:
        return bool(get_setting(self.base_url_env).strip())

    def base_url_value(self) -> str:
        override = get_setting(self.base_url_env).strip()
        return (override or self.base_url).rstrip("/")

    def is_configured(self) -> bool:
        # A custom base URL is enough for local/proxied servers that need no key.
        return bool(self.api_key()) or self.has_base_override()

    def model_override(self) -> Optional[List[str]]:
        raw = get_setting(self.models_env).strip()
        if not raw:
            return None
        models = [m.strip() for m in raw.split(",") if m.strip()]
        return models or None

    def models(self) -> List[str]:
        override = self.model_override()
        if override is not None:
            return override
        return list(self.default_models)


PROVIDERS: Dict[str, Provider] = {
    "openai": Provider(
        id="openai",
        name="OpenAI",
        api="openai",
        base_url="https://api.openai.com/v1",
        key_envs=("OPENAI_API_KEY",),
        base_url_env="OPENAI_BASE_URL",
        models_env="OPENAI_MODELS",
        default_models=(
            "gpt-4o-mini",
            "gpt-4o",
            "gpt-4.1-mini",
            "gpt-4.1",
            "o4-mini",
            "o3-mini",
        ),
    ),
    "anthropic": Provider(
        id="anthropic",
        name="Anthropic Claude",
        api="anthropic",
        base_url="https://api.anthropic.com/v1",
        key_envs=("ANTHROPIC_API_KEY",),
        base_url_env="ANTHROPIC_BASE_URL",
        models_env="ANTHROPIC_MODELS",
        default_models=(
            "claude-sonnet-4-20250514",
            "claude-opus-4-20250514",
            "claude-3-7-sonnet-latest",
            "claude-3-5-haiku-latest",
        ),
    ),
    "gemini": Provider(
        id="gemini",
        name="Google Gemini",
        api="openai",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        key_envs=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        base_url_env="GEMINI_BASE_URL",
        models_env="GEMINI_MODELS",
        default_models=(
            "gemini-2.5-pro",
            "gemini-2.5-flash",
            "gemini-2.0-flash",
        ),
    ),
    "deepseek": Provider(
        id="deepseek",
        name="DeepSeek",
        api="openai",
        base_url="https://api.deepseek.com/v1",
        key_envs=("DEEPSEEK_API_KEY",),
        base_url_env="DEEPSEEK_BASE_URL",
        models_env="DEEPSEEK_MODELS",
        default_models=(
            "deepseek-chat",
            "deepseek-reasoner",
        ),
    ),
    "groq": Provider(
        id="groq",
        name="Groq",
        api="openai",
        base_url="https://api.groq.com/openai/v1",
        key_envs=("GROQ_API_KEY",),
        base_url_env="GROQ_BASE_URL",
        models_env="GROQ_MODELS",
        default_models=(
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "gemma2-9b-it",
            "deepseek-r1-distill-llama-70b",
        ),
    ),
    "mistral": Provider(
        id="mistral",
        name="Mistral AI",
        api="openai",
        base_url="https://api.mistral.ai/v1",
        key_envs=("MISTRAL_API_KEY",),
        base_url_env="MISTRAL_BASE_URL",
        models_env="MISTRAL_MODELS",
        default_models=(
            "mistral-large-latest",
            "mistral-small-latest",
            "codestral-latest",
            "open-mistral-nemo",
        ),
    ),
    "xai": Provider(
        id="xai",
        name="xAI Grok",
        api="openai",
        base_url="https://api.x.ai/v1",
        key_envs=("XAI_API_KEY",),
        base_url_env="XAI_BASE_URL",
        models_env="XAI_MODELS",
        default_models=(
            "grok-3",
            "grok-3-mini",
            "grok-2-latest",
        ),
    ),
    "openrouter": Provider(
        id="openrouter",
        name="OpenRouter",
        api="openai",
        base_url="https://openrouter.ai/api/v1",
        key_envs=("OPENROUTER_API_KEY",),
        base_url_env="OPENROUTER_BASE_URL",
        models_env="OPENROUTER_MODELS",
        default_models=(
            "openai/gpt-4o-mini",
            "anthropic/claude-3.5-sonnet",
            "google/gemini-2.0-flash-001",
            "deepseek/deepseek-chat",
            "meta-llama/llama-3.3-70b-instruct",
        ),
    ),
    "perplexity": Provider(
        id="perplexity",
        name="Perplexity",
        api="openai",
        base_url="https://api.perplexity.ai",
        key_envs=("PERPLEXITY_API_KEY",),
        base_url_env="PERPLEXITY_BASE_URL",
        models_env="PERPLEXITY_MODELS",
        default_models=(
            "sonar",
            "sonar-pro",
            "sonar-reasoning",
        ),
    ),
    "together": Provider(
        id="together",
        name="Together AI",
        api="openai",
        base_url="https://api.together.xyz/v1",
        key_envs=("TOGETHER_API_KEY",),
        base_url_env="TOGETHER_BASE_URL",
        models_env="TOGETHER_MODELS",
        default_models=(
            "meta-llama/Llama-3.3-70B-Instruct-Turbo",
            "Qwen/Qwen2.5-72B-Instruct-Turbo",
            "deepseek-ai/DeepSeek-R1",
        ),
    ),
}


def resolve_model(model: str) -> Optional[Tuple[Provider, str]]:
    """Resolve a prefixed model name to (provider, model_id).

    Returns None for models that should be handled by Ollama.
    """
    if "/" not in model:
        return None
    prefix, rest = model.split("/", 1)
    provider = PROVIDERS.get(prefix)
    if provider is None or not rest:
        return None
    return provider, rest
