import json
from typing import AsyncGenerator, List

import httpx

from secret_store import get_setting


def format_prompt_for_ollama(system_prompt: str, user_prompt: str) -> str:
    """Format system and user prompts for Ollama"""
    formatted = f"System: {system_prompt}\n\nUser: {user_prompt}"
    return formatted


def _openai_headers(api_key: str) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _sse_text(text: str) -> str:
    return f"data: {json.dumps({'text': text})}\n\n"


def _sse_error(message: str) -> str:
    return f"data: {json.dumps({'error': message})}\n\n"


def _sse_done() -> str:
    return f"data: {json.dumps({'done': True})}\n\n"


async def stream_ollama_response(
    ollama_host: str,
    model: str,
    prompt: str
) -> AsyncGenerator[str, None]:
    """Stream response from Ollama API"""
    
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": True
    }
    
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                'POST',
                f"{ollama_host}/api/generate",
                json=payload
            ) as response:
                response.raise_for_status()
                
                async for line in response.aiter_lines():
                    if line.strip():
                        try:
                            data = json.loads(line)
                            
                            if 'response' in data:
                                # Send text chunk
                                yield _sse_text(data['response'])
                            
                            if data.get('done', False):
                                # Send completion signal
                                yield _sse_done()
                                break
                                
                        except json.JSONDecodeError:
                            continue
                            
    except httpx.HTTPError as e:
        yield _sse_error(f"Ollama request failed: {str(e)}")
    except Exception as e:
        yield _sse_error(f"Unexpected error: {str(e)}")


async def stream_openai_response(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> AsyncGenerator[str, None]:
    """Stream a chat completion from an OpenAI-compatible API.

    Works with OpenAI, DeepSeek, Gemini (OpenAI compatibility layer), Groq,
    Mistral, xAI, OpenRouter, Perplexity, Together, LM Studio, vLLM, etc.
    """
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_prompt})

    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
    }
    url = f"{base_url.rstrip('/')}/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                url,
                json=payload,
                headers=_openai_headers(api_key),
            ) as response:
                response.raise_for_status()

                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line or not line.startswith("data:"):
                        continue

                    data_str = line[len("data:"):].strip()
                    if data_str == "[DONE]":
                        break

                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    if data.get("error"):
                        err = data["error"]
                        message = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                        yield _sse_error(message)
                        return

                    choices = data.get("choices") or []
                    if not choices:
                        continue
                    content = (choices[0].get("delta") or {}).get("content")
                    if content:
                        yield _sse_text(content)

                yield _sse_done()

    except httpx.HTTPStatusError as e:
        yield _sse_error(f"Provider request failed: HTTP {e.response.status_code}")
    except httpx.HTTPError as e:
        yield _sse_error(f"Provider request failed: {str(e)}")
    except Exception as e:
        yield _sse_error(f"Unexpected error: {str(e)}")


async def stream_anthropic_response(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> AsyncGenerator[str, None]:
    """Stream a response from the Anthropic Messages API."""
    try:
        max_tokens = int(get_setting("ANTHROPIC_MAX_TOKENS", "4096").strip() or "4096")
    except ValueError:
        max_tokens = 4096

    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user_prompt}],
        "stream": True,
    }
    if system_prompt:
        payload["system"] = system_prompt

    url = f"{base_url.rstrip('/')}/messages"
    headers = {
        "content-type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": get_setting("ANTHROPIC_VERSION", "2023-06-01").strip()
        or "2023-06-01",
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                url,
                json=payload,
                headers=headers,
            ) as response:
                response.raise_for_status()

                async for raw_line in response.aiter_lines():
                    line = raw_line.strip()
                    if not line.startswith("data:"):
                        continue

                    data_str = line[len("data:"):].strip()
                    if not data_str or data_str == "[DONE]":
                        continue

                    try:
                        data = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue

                    event_type = data.get("type")

                    if event_type == "error":
                        err = data.get("error") or {}
                        if isinstance(err, dict):
                            message = err.get("message") or str(err)
                        else:
                            message = str(err)
                        yield _sse_error(message)
                        return

                    if event_type == "content_block_delta":
                        delta = data.get("delta") or {}
                        text = delta.get("text")
                        if text:
                            yield _sse_text(text)
                    elif event_type == "message_stop":
                        break

                yield _sse_done()

    except httpx.HTTPStatusError as e:
        yield _sse_error(f"Anthropic request failed: HTTP {e.response.status_code}")
    except httpx.HTTPError as e:
        yield _sse_error(f"Anthropic request failed: {str(e)}")
    except Exception as e:
        yield _sse_error(f"Unexpected error: {str(e)}")


async def fetch_ollama_models(ollama_host: str, timeout: float = 5.0) -> List[str]:
    """Return model names available from the Ollama instance."""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{ollama_host}/api/tags", timeout=timeout)
        response.raise_for_status()
        data = response.json()
        return [m["name"] for m in data.get("models", []) if m.get("name")]


async def fetch_openai_compatible_models(
    base_url: str, api_key: str, timeout: float = 5.0
) -> List[str]:
    """Discover models from an OpenAI-compatible ``GET /models`` endpoint."""
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{base_url.rstrip('/')}/models",
            headers=_openai_headers(api_key),
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        return [m["id"] for m in data.get("data", []) if m.get("id")]


async def list_provider_models(provider) -> List[str]:
    """Return the raw model ids for a configured provider.

    Uses ``<PROVIDER>_MODELS`` when set, otherwise curated defaults. For the
    ``openai`` prefix pointing at a custom base URL (LM Studio, vLLM, ...),
    the endpoint's ``/models`` list is discovered dynamically when possible.
    """
    override = provider.model_override()
    if override is not None:
        return override

    if provider.id == "openai" and provider.has_base_override():
        try:
            discovered = await fetch_openai_compatible_models(
                provider.base_url_value(), provider.api_key()
            )
            if discovered:
                return discovered
        except Exception:
            pass

    return provider.models()
