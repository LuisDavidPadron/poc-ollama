"""Indexación y búsqueda de los documentos usados como contexto."""

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parent
CHUNKS_PATH = Path(os.getenv("CHUNKS_PATH", ROOT / "site_chunks.json"))
DB_PATH = os.getenv("CHROMA_PATH", str(ROOT / "chroma_db"))
EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
BASELINE_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION = "site"


@dataclass
class Passage:
    id: str
    title: str
    text: str
    url: str
    distance: float


def load_chunks(path: Path = CHUNKS_PATH) -> list[dict]:
    chunks = json.loads(Path(path).read_text(encoding="utf-8"))
    ids = [c["id"] for c in chunks]
    if len(ids) != len(set(ids)):
        raise ValueError(f"Hay identificadores repetidos en {path}")
    for c in chunks:
        for field in ("id", "title", "text", "url"):
            if not c.get(field):
                raise ValueError(f"Falta '{field}' en {c.get('id')}")
    return chunks


class Retriever:
    """Busca documentos por similitud.

    Con baseline=True reproduce la configuración anterior (solo el texto y
    all-MiniLM-L6-v2) para poder comparar resultados.
    """

    def __init__(self, chunks: list[dict], path: str | None = DB_PATH, baseline: bool = False):
        self.baseline = baseline
        self.model = SentenceTransformer(BASELINE_MODEL if baseline else EMBEDDING_MODEL)
        self.chunks = {c["id"]: c for c in chunks}

        settings = Settings(anonymized_telemetry=False)
        client = (
            chromadb.PersistentClient(path=path, settings=settings)
            if path
            else chromadb.EphemeralClient(settings=settings)
        )
        name = COLLECTION if path else ("baseline" if baseline else "current")
        fingerprint = hashlib.sha256(
            json.dumps([chunks, baseline, EMBEDDING_MODEL], ensure_ascii=False).encode()
        ).hexdigest()

        existing = {getattr(c, "name", c) for c in client.list_collections()}
        if name in existing:
            collection = client.get_collection(name)
            if (collection.metadata or {}).get("fingerprint") == fingerprint:
                self.collection = collection
                return
            client.delete_collection(name)

        self.collection = client.create_collection(
            name, metadata={"fingerprint": fingerprint, "hnsw:space": "cosine"}
        )
        passages = [self._passage(c) for c in chunks]
        self.collection.add(
            ids=[c["id"] for c in chunks],
            embeddings=self._embed(passages),
            documents=[c["text"] for c in chunks],
            metadatas=[{"title": c["title"], "url": c["url"]} for c in chunks],
        )

    def _passage(self, chunk: dict) -> str:
        if self.baseline:
            return chunk["text"]
        parts = [chunk["title"], chunk["text"], *chunk.get("aliases", [])]
        return "passage: " + " ".join(parts)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    def search(self, question: str, k: int = 2) -> list[Passage]:
        query = question if self.baseline else f"query: {question}"
        result = self.collection.query(
            query_embeddings=self._embed([query]),
            n_results=min(k, len(self.chunks)),
            include=["distances"],
        )
        return [
            Passage(
                id=chunk_id,
                title=self.chunks[chunk_id]["title"],
                text=self.chunks[chunk_id]["text"],
                url=self.chunks[chunk_id]["url"],
                distance=distance,
            )
            for chunk_id, distance in zip(result["ids"][0], result["distances"][0])
        ]
