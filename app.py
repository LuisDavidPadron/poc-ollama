import os

# Configure Ollama client to use internal port BEFORE importing ollama
# Ollama service runs on 11435 internally, FastAPI on 11434
if "OLLAMA_HOST" not in os.environ:
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11435"

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from ollama import chat
import chromadb
from chromadb.utils import embedding_functions

SYSTEM = """Eres el asistente oficial de Compraquí, la solución de pagos de BancoEstado.

INSTRUCCIONES:
1. Lee el CONTEXTO proporcionado cuidadosamente.
2. RESPONDE usando la información del contexto.
3. Mantén la respuesta corta (1-3 oraciones).
4. No inventes información.
5. Si el contexto no contiene la respuesta, responde: "Para más información visita www.compraqui.cl"
"""

embedder = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)
client = chromadb.PersistentClient(path="./chroma_db")
col = client.get_or_create_collection("site", embedding_function=embedder)


app = FastAPI(title="Ollama API", version="1.0.0")

# Get default model from environment variable
DEFAULT_MODEL = os.getenv("MODEL", "gemma:2b")


class Message(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: Optional[str] = "poc-sitebot"
    messages: List[Message]
    stream: Optional[bool] = False
    k: int = 2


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

@app.post("/chat-with-context")
def chat_route(req: ChatRequest):
    user_msg = req.messages[-1].content if req.messages else ""
    try:
        res = col.query(query_texts=[user_msg], n_results=req.k)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en retrieval: {e}")

    ctx = []
    for txt, meta in zip(res["documents"][0], res["metadatas"][0]):
        ctx.append(f"- {txt[:300]} (fuente: {meta.get('url','')})")
    context_block = "\n".join(ctx) or "(sin contexto recuperado)"

    prompt = [
        {"role": "system", "content": SYSTEM},
        {"role": "system", "content": f"Contexto:\n{context_block}"},
        {"role": "user", "content": user_msg},
    ]
    try:
        out = chat(model=req.model, messages=prompt, options={"num_predict": 150})
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ollama error: {e}")

    return {
        "answer": out.message.content,
        "sources": [m.get("url") for m in res["metadatas"][0] if m.get("url")],
        "debug_context": context_block,
    }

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

