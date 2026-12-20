"""Step 3 of RAG: store chunk vectors and find the ones closest to a question.

A tiny vector store: everything lives in memory and is saved to one JSON
file. Fine for learning and for a few thousand chunks; swap for Chroma,
Qdrant or pgvector when you need more.
"""

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


class VectorStore:
    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.embed_model = ""  # which model made the vectors, e.g. "ollama:nomic-embed-text"
        self.documents: dict[str, dict] = {}  # doc_id -> {id, name, num_chunks, created_at}
        self.chunks: list[dict] = []  # {doc_id, doc_name, text, embedding}
        self.load()

    # ---- persistence ------------------------------------------------------

    def load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text())
        self.embed_model = data.get("embed_model", "")
        self.documents = data.get("documents", {})
        self.chunks = data.get("chunks", [])

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"embed_model": self.embed_model, "documents": self.documents, "chunks": self.chunks}
        self.path.write_text(json.dumps(data))

    # ---- write ------------------------------------------------------------

    def add_document(self, name: str, texts: list[str], embeddings: list[list[float]], embed_model: str) -> dict:
        with self.lock:
            self.check_embed_model(embed_model)
            self.embed_model = embed_model

            doc_id = uuid.uuid4().hex[:12]
            document = {
                "id": doc_id,
                "name": name,
                "num_chunks": len(texts),
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            self.documents[doc_id] = document
            for text, embedding in zip(texts, embeddings):
                self.chunks.append({"doc_id": doc_id, "doc_name": name, "text": text, "embedding": embedding})
            self.save()
            return document

    def delete_document(self, doc_id: str) -> bool:
        with self.lock:
            if doc_id not in self.documents:
                return False
            del self.documents[doc_id]
            self.chunks = [c for c in self.chunks if c["doc_id"] != doc_id]
            if not self.chunks:
                self.embed_model = ""
            self.save()
            return True

    def replace_embeddings(self, embeddings: list[list[float]], embed_model: str) -> None:
        """Used by re-index: same chunks, vectors from a new embedding model."""
        with self.lock:
            for chunk, embedding in zip(self.chunks, embeddings):
                chunk["embedding"] = embedding
            self.embed_model = embed_model
            self.save()

    # ---- read -------------------------------------------------------------

    def search(self, query_embedding: list[float], top_k: int, embed_model: str) -> list[dict]:
        """Return the `top_k` chunks most similar to the query (cosine similarity)."""
        with self.lock:
            if not self.chunks:
                return []
            self.check_embed_model(embed_model)

            matrix = np.array([c["embedding"] for c in self.chunks])  # (num_chunks, dim)
            query = np.array(query_embedding)  # (dim,)

            # cosine similarity = dot product of length-normalised vectors
            scores = matrix @ query / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(query) + 1e-10)
            best = np.argsort(scores)[::-1][:top_k]

            return [
                {
                    "doc_id": self.chunks[i]["doc_id"],
                    "doc_name": self.chunks[i]["doc_name"],
                    "text": self.chunks[i]["text"],
                    "score": round(float(scores[i]), 4),
                }
                for i in best
            ]

    def all_texts(self) -> list[str]:
        return [c["text"] for c in self.chunks]

    def check_embed_model(self, embed_model: str) -> None:
        if self.chunks and self.embed_model and self.embed_model != embed_model:
            raise ValueError(
                f"Index was built with '{self.embed_model}' but the backend now uses "
                f"'{embed_model}'. Re-index the documents (POST /reindex)."
            )
