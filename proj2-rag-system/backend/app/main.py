"""FastAPI routes. The RAG logic itself lives in app/rag/."""

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langfuse import get_client as get_langfuse
from pydantic import BaseModel, Field

from app import config
from app.rag import pipeline
from app.rag.llm import PROVIDERS, get_client, list_chat_models
from app.rag.vector_store import VectorStore

@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    get_langfuse().shutdown()  # send any buffered traces to Langfuse before exit


app = FastAPI(title="RAG System", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

store = VectorStore(config.INDEX_FILE)


class QueryRequest(BaseModel):
    question: str = Field(min_length=1)
    provider: str = config.DEFAULT_PROVIDER
    model: str | None = None  # None -> provider's default model
    top_k: int = Field(default=config.TOP_K, ge=1, le=20)
    mode: str = "rag"  # rag | hybrid | llm  (see pipeline.MODES)


# ---- info --------------------------------------------------------------------


@app.get("/health")
def health():
    return {"status": "ok", "documents": len(store.documents), "chunks": len(store.chunks)}


@app.get("/config")
def get_config():
    """What the frontend needs to draw its settings panel."""
    return {
        "providers": {
            "ollama": {"available": True, "default_model": config.DEFAULT_MODELS["ollama"]},
            "openai": {"available": bool(config.OPENAI_API_KEY), "default_model": config.DEFAULT_MODELS["openai"]},
        },
        "default_provider": config.DEFAULT_PROVIDER,
        "embed_model": pipeline.current_embed_model(),
        "index_embed_model": store.embed_model,
        "top_k": config.TOP_K,
    }


@app.get("/models/{provider}")
def models(provider: str):
    if provider not in PROVIDERS:
        raise HTTPException(404, f"Unknown provider '{provider}'")
    try:
        return {"provider": provider, "models": list_chat_models(provider)}
    except Exception as e:
        raise HTTPException(502, f"Could not list {provider} models: {e}")


# ---- documents ---------------------------------------------------------------


@app.get("/documents")
def list_documents():
    return sorted(store.documents.values(), key=lambda d: d["created_at"], reverse=True)


@app.post("/documents")
async def upload_documents(files: list[UploadFile]):
    added, errors = [], []
    for file in files:
        try:
            data = await file.read()
            added.append(pipeline.ingest_document(store, file.filename, data))
        except Exception as e:
            errors.append({"file": file.filename, "error": str(e)})
    return {"added": added, "errors": errors}


@app.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    if not store.delete_document(doc_id):
        raise HTTPException(404, "Document not found")
    return {"deleted": doc_id}


@app.post("/reindex")
def reindex():
    try:
        count = pipeline.reindex(store)
    except Exception as e:
        raise HTTPException(502, f"Re-index failed: {e}")
    return {"reindexed_chunks": count, "embed_model": store.embed_model}


# ---- query -------------------------------------------------------------------


@app.post("/query")
def query(req: QueryRequest):
    """Stream the answer as newline-delimited JSON:

    {"type": "sources", "sources": [...]}
    {"type": "token", "content": "..."}   (many)
    {"type": "done"}                      or {"type": "error", "error": "..."}
    """
    model = req.model or config.DEFAULT_MODELS.get(req.provider)
    try:
        get_client(req.provider)  # fail fast on unknown provider / missing API key
        sources, tokens = pipeline.answer(store, req.question, req.provider, model, req.top_k, req.mode)
    except Exception as e:
        raise HTTPException(400, str(e))

    def stream():
        yield json.dumps({"type": "sources", "sources": sources, "provider": req.provider, "model": model}) + "\n"
        try:
            for token in tokens:
                yield json.dumps({"type": "token", "content": token}) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
        except Exception as e:
            yield json.dumps({"type": "error", "error": str(e)}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson")
