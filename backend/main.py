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
from utils import (
    stream_ollama_response,
    stream_openai_response,
    format_prompt_for_ollama,
    is_remote_model,
    get_openai_config,
    fetch_ollama_models,
    fetch_openai_models,
    REMOTE_MODEL_PREFIX,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the database when the app starts up."""
    init_db()
    print("✅ Database initialized")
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
    openai_base_url, _, _ = get_openai_config()
    openai_status = "configured" if openai_base_url else "not_configured"

    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{ollama_host}/api/tags", timeout=5.0)
            return {
                "status": "healthy",
                "ollama": "connected",
                "openai": openai_status,
                "models": response.json()
            }
    except Exception as e:
        return {
            "status": "degraded",
            "ollama": "disconnected",
            "openai": openai_status,
            "error": str(e)
        }

@app.post("/api/generate")
async def generate_response(request: PromptRequest):
    """Stream AI response from Ollama or a configured OpenAI-compatible provider"""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")

    try:
        if is_remote_model(request.model):
            base_url, api_key, _ = get_openai_config()
            if not base_url:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "OpenAI-compatible provider is not configured. "
                        "Set OPENAI_BASE_URL on the backend to use remote models."
                    ),
                )
            model_id = request.model[len(REMOTE_MODEL_PREFIX):]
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
    """List Ollama models plus any configured OpenAI-compatible models"""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    models = []
    errors = []

    try:
        models.extend(await fetch_ollama_models(ollama_host))
    except Exception as e:
        errors.append(f"Ollama: {e}")

    if get_openai_config()[0]:
        try:
            models.extend(await fetch_openai_models())
        except Exception as e:
            errors.append(f"OpenAI-compatible: {e}")

    if not models and errors:
        raise HTTPException(status_code=502, detail=f"Failed to fetch models: {'; '.join(errors)}")

    return {"models": models}