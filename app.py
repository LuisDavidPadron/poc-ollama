import os

# Configure Ollama client to use internal port BEFORE importing ollama
# Ollama service runs on 11435 internally, FastAPI on 11434
if "OLLAMA_HOST" not in os.environ:
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11435"

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from ollama import chat

app = FastAPI(title="Ollama API", version="1.0.0")

# Get default model from environment variable
DEFAULT_MODEL = os.getenv("MODEL", "gemma:2b")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: Optional[str] = None
    messages: List[Message]
    stream: Optional[bool] = False


class ChatResponse(BaseModel):
    model: str
    message: dict
    done: bool = True


@app.get("/")
async def root():
    return {
        "message": "Ollama API is running",
        "default_model": DEFAULT_MODEL,
        "endpoints": {
            "/chat": "POST - Send chat messages",
            "/models": "GET - List available models",
            "/health": "GET - Health check"
        }
    }


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ollama-api"}


@app.get("/models")
async def list_models():
    """List available Ollama models"""
    try:
        from ollama import list as ollama_list
        models = ollama_list()
        return {"models": [{"name": m["model"]} for m in models.get("models", [])]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing models: {str(e)}")


@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Chat endpoint compatible with Ollama API format
    """
    try:
        # Use provided model or default
        model = request.model or DEFAULT_MODEL
        
        # Convert messages to the format expected by ollama
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        # Call Ollama
        response = chat(model=model, messages=messages)
        
        # Return response in Ollama API format
        return {
            "model": model,
            "message": {
                "role": response.message.role,
                "content": response.message.content
            },
            "done": True
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing chat: {str(e)}")


@app.post("/api/chat")
async def api_chat(request: ChatRequest):
    """Alternative endpoint for chat"""
    return await chat_endpoint(request)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=11434)

