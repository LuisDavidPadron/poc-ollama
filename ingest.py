# ingest.py
import chromadb
from chromadb.utils import embedding_functions
from pathlib import Path
import json

embedder = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)
client = chromadb.PersistentClient(path="./chroma_db")
col = client.get_or_create_collection("site", embedding_function=embedder)

docs = json.loads(Path("site_chunks.json").read_text())  # [{'id', 'text', 'url'}...]
col.upsert(
    ids=[d["id"] for d in docs],
    documents=[d["text"] for d in docs],
    metadatas=[{"url": d["url"], "title": d.get("title","")} for d in docs],
)
print("Index listo")