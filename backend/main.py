from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from contextlib import asynccontextmanager
import httpx
import json
import os
from nanoid import generate

from database import init_db, save_prompt, get_prompt, update_response, create_fork
from models import (
    PromptRequest, 
    PromptSaveRequest, 
    PromptResponse, 
    PromptShareResponse,
    ForkRequest
)
from providers import PROVIDERS, resolve_model
from utils import (
    stream_ollama_response,
    stream_openai_response,
    stream_anthropic_response,
    format_prompt_for_ollama,
    fetch_ollama_models,
    list_provider_models,
)


async def build_provider_catalog(ollama_models, ollama_error=None):
    """Describe every model source (Ollama + configured cloud providers)."""
    catalog = [
        {
            "id": "ollama",
            "name": "Ollama",
            "configured": ollama_error is None,
            "models": list(ollama_models),
            "key_env": None,
            "error": ollama_error,
        }
    ]

    for provider in PROVIDERS.values():
        configured = provider.is_configured()
        models = []
        if configured:
            try:
                ids = await list_provider_models(provider)
            except Exception:
                ids = provider.models()
            models = [f"{provider.id}/{m}" for m in ids]
        catalog.append(
            {
                "id": provider.id,
                "name": provider.name,
                "configured": configured,
                "models": models,
                "key_env": provider.key_env,
            }
        )

    return catalog

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the database when the app starts up."""
    init_db()
    print("Database initialized")
    yield

# Initialize FastAPI app
app = FastAPI(
    title="Sharpie API",
    description="Self-hostable AI prompt playground",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration
allowed_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Health check
@app.get("/")
async def root():
    return {
        "service": "Sharpie API",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
async def health_check():
    """Check if Ollama is reachable and report provider configuration"""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    provider_status = {
        provider_id: ("configured" if provider.is_configured() else "not_configured")
        for provider_id, provider in PROVIDERS.items()
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ollama_host}/api/tags", timeout=5.0)
            return {
                "status": "healthy",
                "ollama": "connected",
                "openai": provider_status["openai"],
                "providers": provider_status,
                "models": response.json()
            }
    except Exception as e:
        return {
            "status": "degraded",
            "ollama": "disconnected",
            "openai": provider_status["openai"],
            "providers": provider_status,
            "error": str(e)
        }

@app.post("/api/generate")
async def generate_response(request: PromptRequest):
    """Stream AI response from Ollama or any configured cloud provider"""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")

    try:
        resolved = resolve_model(request.model)
        if resolved is not None:
            provider, model_id = resolved
            if not provider.is_configured():
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"{provider.name} is not configured. "
                        f"Set {provider.key_env} on the backend to use {provider.id}/ models."
                    ),
                )

            base_url = provider.base_url_value()
            api_key = provider.api_key()
            if provider.api == "anthropic":
                stream = stream_anthropic_response(
                    base_url,
                    api_key,
                    model_id,
                    request.system_prompt,
                    request.user_prompt,
                )
            else:
                stream = stream_openai_response(
                    base_url,
                    api_key,
                    model_id,
                    request.system_prompt,
                    request.user_prompt,
                )
        else:
            formatted_prompt = format_prompt_for_ollama(
                request.system_prompt,
                request.user_prompt
            )
            stream = stream_ollama_response(
                ollama_host,
                request.model,
                formatted_prompt
            )

        return StreamingResponse(
            stream,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")

@app.post("/api/prompts", response_model=PromptShareResponse)
async def create_prompt(request: PromptSaveRequest):
    """Save a prompt and return shareable ID"""
    try:
        prompt_id = generate(size=6)
        save_prompt(
            prompt_id=prompt_id,
            system_prompt=request.system_prompt,
            user_prompt=request.user_prompt,
            model=request.model,
            response=request.response or ""
        )
        
        return PromptShareResponse(
            id=prompt_id,
            url=f"/p/{prompt_id}"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save prompt: {str(e)}")

@app.get("/api/prompts/{prompt_id}", response_model=PromptResponse)
async def fetch_prompt(prompt_id: str):
    """Get a saved prompt by ID"""
    prompt = get_prompt(prompt_id)
    
    if not prompt:
        raise HTTPException(status_code=404, detail="Prompt not found")
    
    return PromptResponse(**prompt)

@app.post("/api/prompts/{prompt_id}/fork", response_model=PromptShareResponse)
async def fork_prompt(prompt_id: str, request: ForkRequest):
    """Create a fork of an existing prompt"""
    try:
        # Verify parent exists
        parent = get_prompt(prompt_id)
        if not parent:
            raise HTTPException(status_code=404, detail="Parent prompt not found")
        
        # Create new prompt
        fork_id = generate(size=6)
        save_prompt(
            prompt_id=fork_id,
            system_prompt=request.system_prompt,
            user_prompt=request.user_prompt,
            model=request.model,
            response=""
        )
        
        # Track fork relationship
        create_fork(fork_id, prompt_id)
        
        return PromptShareResponse(
            id=fork_id,
            url=f"/p/{fork_id}"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fork prompt: {str(e)}")

@app.get("/api/models")
async def list_models():
    """List Ollama models plus models from every configured cloud provider"""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_models = []
    ollama_error = None

    try:
        ollama_models = await fetch_ollama_models(ollama_host)
    except Exception as e:
        ollama_error = str(e)

    providers = await build_provider_catalog(ollama_models, ollama_error)
    models = [model for provider in providers for model in provider["models"]]

    if not models and ollama_error:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch models: Ollama: {ollama_error}",
        )

    return {"models": models, "providers": providers}