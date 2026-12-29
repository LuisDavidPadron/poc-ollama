import os
from contextlib import asynccontextmanager

# Ollama escucha en el puerto interno 11435 y FastAPI en el 11434.
os.environ.setdefault("OLLAMA_HOST", "127.0.0.1:11435")

import ollama
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from retrieval import Passage, Retriever, load_chunks

MODEL = os.getenv("CHAT_MODEL", "poc-sitebot")
DEFAULT_K = 3
MAX_K = 5
MAX_NEW_TOKENS = 150
DEBUG_CONTEXT = os.getenv("DEBUG_CONTEXT", "false").lower() == "true"
FALLBACK = "Para más información visita example.com/ciclopuente"

SYSTEM = f"""Eres el asistente de Ciclopuente, un servicio ficticio de arriendo de bicicletas eléctricas.

INSTRUCCIONES:
1. Lee el CONTEXTO proporcionado cuidadosamente.
2. Responde usando la información del contexto, aunque la pregunta use otras palabras. Razona sobre los datos disponibles; por ejemplo, una pregunta de sí o no se responde con la regla que aparece en el contexto.
3. Mantén la respuesta corta (1-3 oraciones) y en español.
4. No inventes información.
5. Si la pregunta no es sobre Ciclopuente o el contexto no habla de ese tema, responde únicamente: "{FALLBACK}"
"""


class Message(BaseModel):
    role: str
    content: str = Field(max_length=1000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=20)
    k: int = Field(default=DEFAULT_K, ge=1, le=MAX_K)


class Source(BaseModel):
    id: str
    title: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    debug_context: str | None = None


def build_context(passages: list[Passage]) -> str:
    if not passages:
        return "(sin contexto recuperado)"
    return "\n".join(f"- {p.title} {p.text}" for p in passages)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.retriever = Retriever(load_chunks())
    yield


app = FastAPI(title="RAG Ciclopuente", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.getenv("CORS_ORIGINS", "*").split(",") if o],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.get("/")
def root():
    return {
        "message": "RAG Ciclopuente en funcionamiento",
        "model": MODEL,
        "documents": len(app.state.retriever.chunks),
        "endpoints": {
            "/chat-with-context": "POST - Responde una pregunta usando los documentos",
            "/models": "GET - Lista los modelos instalados",
            "/health": "GET - Estado del servicio",
        },
    }


@app.get("/health")
def health():
    return {"status": "healthy", "service": "rag-ciclopuente"}


@app.get("/models")
def list_models():
    try:
        models = ollama.list()
    except Exception as e:
        raise HTTPException(status_code=503, detail="Ollama no está disponible") from e
    return {"models": [{"name": m.model} for m in models.models]}


@app.post("/chat-with-context", response_model=ChatResponse, response_model_exclude_none=True)
@app.post("/chat", response_model=ChatResponse, response_model_exclude_none=True)
@app.post("/api/chat", response_model=ChatResponse, response_model_exclude_none=True)
def chat_with_context(req: ChatRequest, request: Request):
    question = req.messages[-1].content.strip()
    if not question:
        raise HTTPException(status_code=422, detail="La pregunta está vacía")

    passages = request.app.state.retriever.search(question, k=req.k)
    context = build_context(passages)
    prompt = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"CONTEXTO:\n{context}\n\nPREGUNTA: {question}"},
    ]
    try:
        out = ollama.chat(model=MODEL, messages=prompt, options={"num_predict": MAX_NEW_TOKENS})
    except Exception as e:
        raise HTTPException(status_code=503, detail="No se pudo generar la respuesta") from e

    answer = out.message.content.strip()
    if answer.strip('" .') == FALLBACK:
        passages = []
    return ChatResponse(
        answer=answer,
        sources=[Source(id=p.id, title=p.title, url=p.url) for p in passages],
        debug_context=context if DEBUG_CONTEXT else None,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=11434)
