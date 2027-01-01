import json
import os
from typing import AsyncGenerator, List, Tuple

import httpx

# Models exposed by the OpenAI-compatible provider use this prefix so they
# can't collide with Ollama model names (e.g. "qwen2.5:3b").
REMOTE_MODEL_PREFIX = "openai/"


def format_prompt_for_ollama(system_prompt: str, user_prompt: str) -> str:
    """Format system and user prompts for Ollama"""
    formatted = f"System: {system_prompt}\n\nUser: {user_prompt}"
    return formatted


def is_remote_model(model: str) -> bool:
    """Whether the model should be routed to the OpenAI-compatible provider."""
    return model.startswith(REMOTE_MODEL_PREFIX)


def get_openai_config() -> Tuple[str, str, List[str]]:
    """Return (base_url, api_key, model_overrides) for the OpenAI-compatible provider."""
    base_url = os.getenv("OPENAI_BASE_URL", "").strip().rstrip("/")
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    models_override = [
        m.strip() for m in os.getenv("OPENAI_MODELS", "").split(",") if m.strip()
    ]
    return base_url, api_key, models_override


def _openai_headers(api_key: str) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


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
                                yield f"data: {json.dumps({'text': data['response']})}\n\n"
                            
                            if data.get('done', False):
                                # Send completion signal
                                yield f"data: {json.dumps({'done': True})}\n\n"
                                break
                                
                        except json.JSONDecodeError:
                            continue
                            
    except httpx.HTTPError as e:
        error_msg = f"Ollama request failed: {str(e)}"
        yield f"data: {json.dumps({'error': error_msg})}\n\n"
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        yield f"data: {json.dumps({'error': error_msg})}\n\n"


async def stream_openai_response(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
) -> AsyncGenerator[str, None]:
    """Stream a chat completion from an OpenAI-compatible API."""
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
                        yield f"data: {json.dumps({'error': message})}\n\n"
                        return

                    choices = data.get("choices") or []
                    if not choices:
                        continue
                    content = (choices[0].get("delta") or {}).get("content")
                    if content:
                        yield f"data: {json.dumps({'text': content})}\n\n"

                yield f"data: {json.dumps({'done': True})}\n\n"

    except httpx.HTTPStatusError as e:
        error_msg = f"Provider request failed: HTTP {e.response.status_code}"
        yield f"data: {json.dumps({'error': error_msg})}\n\n"
    except httpx.HTTPError as e:
        error_msg = f"Provider request failed: {str(e)}"
        yield f"data: {json.dumps({'error': error_msg})}\n\n"
    except Exception as e:
        error_msg = f"Unexpected error: {str(e)}"
        yield f"data: {json.dumps({'error': error_msg})}\n\n"


async def fetch_ollama_models(ollama_host: str, timeout: float = 5.0) -> List[str]:
    """Return model names available from the Ollama instance."""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{ollama_host}/api/tags", timeout=timeout)
        response.raise_for_status()
        data = response.json()
        return [m["name"] for m in data.get("models", []) if m.get("name")]


async def fetch_openai_models(timeout: float = 5.0) -> List[str]:
    """Return prefixed model names from the OpenAI-compatible provider."""
    base_url, api_key, overrides = get_openai_config()
    if not base_url:
        return []
    if overrides:
        return [f"{REMOTE_MODEL_PREFIX}{m}" for m in overrides]

    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{base_url}/models",
            headers=_openai_headers(api_key),
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        return [
            f"{REMOTE_MODEL_PREFIX}{m['id']}"
            for m in data.get("data", [])
            if m.get("id")
        ]
