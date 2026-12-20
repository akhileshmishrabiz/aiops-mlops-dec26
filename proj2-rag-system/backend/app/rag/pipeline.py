"""The whole RAG flow in a few readable functions.

    INGEST:  file -> text -> chunks -> embeddings -> vector store
    QUERY:   question -> embedding -> top-k chunks -> prompt -> LLM -> answer
"""

from collections.abc import Iterator

from langfuse import get_client as get_langfuse, observe, propagate_attributes

from app import config
from app.rag.chunker import split_into_chunks
from app.rag.llm import embed_texts, stream_chat
from app.rag.loader import load_text
from app.rag.vector_store import VectorStore

# Where the answer may come from. The only difference between modes is the
# system prompt (and "llm" skips retrieval entirely).
#   rag    -> only the retrieved document chunks
#   hybrid -> document chunks first, the model's own (trained) knowledge as fallback
#   llm    -> only the model's own knowledge, no retrieval
MODES = ("rag", "hybrid", "llm")

SYSTEM_PROMPTS = {
    "rag": """You are a helpful assistant that answers questions using ONLY the context below.
- If the answer is not in the context, say you don't know based on the documents.
- Cite sources like [1], [2] that match the numbered context passages.
- Be concise.""",
    "hybrid": """You are a helpful assistant. You are given context passages from the user's documents.
- If the context answers the question, use it and cite sources like [1], [2].
- If the context is missing or not relevant, answer from your own general knowledge
  and start that part with "(From general knowledge)".
- Be concise.""",
    "llm": """You are a helpful assistant. Answer from your own knowledge. Be concise.""",
}


def current_embed_model() -> str:
    return f"{config.EMBED_PROVIDER}:{config.EMBED_MODEL}"


# ---- INGEST ------------------------------------------------------------------


@observe(name="rag-ingest", as_type="chain", capture_input=False)
def ingest_document(store: VectorStore, filename: str, data: bytes) -> dict:
    """Load a file, chunk it, embed the chunks and save them."""
    with propagate_attributes(trace_name="rag-ingest", tags=["ingest"]):
        get_langfuse().update_current_span(
            input={"filename": filename, "bytes": len(data)},
            metadata={"chunk_size": config.CHUNK_SIZE, "chunk_overlap": config.CHUNK_OVERLAP},
        )
        text = load_text(filename, data)
        chunks = split_into_chunks(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
        if not chunks:
            raise ValueError(f"No text found in '{filename}'")

        embeddings = embed_texts(chunks)
        return store.add_document(filename, chunks, embeddings, current_embed_model())


@observe(name="rag-reindex", as_type="chain", capture_input=False)
def reindex(store: VectorStore) -> int:
    """Re-embed every stored chunk with the current embedding model."""
    texts = store.all_texts()
    if texts:
        store.replace_embeddings(embed_texts(texts), current_embed_model())
    return len(texts)


# ---- QUERY -------------------------------------------------------------------


@observe(name="retrieve", as_type="retriever", capture_input=False)
def retrieve(store: VectorStore, question: str, top_k: int) -> list[dict]:
    """Find the chunks most relevant to the question."""
    get_langfuse().update_current_span(input={"question": question, "top_k": top_k})
    [question_embedding] = embed_texts([question])
    return store.search(question_embedding, top_k, current_embed_model())


@observe(name="build-prompt")
def build_messages(question: str, sources: list[dict], mode: str = "rag") -> list[dict]:
    """Put the retrieved chunks (if any) and the question into a chat prompt."""
    system = {"role": "system", "content": SYSTEM_PROMPTS[mode]}

    if mode == "llm":
        return [system, {"role": "user", "content": question}]

    context = "\n\n".join(
        f"[{i}] (from {source['doc_name']})\n{source['text']}"
        for i, source in enumerate(sources, start=1)
    ) or "(no documents available)"
    return [system, {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"}]


@observe(name="rag-query", as_type="chain", capture_input=False, capture_output=False)
def answer(
    store: VectorStore, question: str, provider: str, model: str, top_k: int, mode: str = "rag"
) -> tuple[list[dict], Iterator[str]]:
    """Retrieve sources (unless mode is "llm"), then return (sources, streaming answer).

    Tracing: this is the root of a query trace. retrieve -> embed, build-prompt and
    llm-chat show up as its children. The llm-chat generation stays open until the
    answer has finished streaming to the browser.
    """
    if mode not in MODES:
        raise ValueError(f"Unknown mode '{mode}'. Use one of: {MODES}")

    with propagate_attributes(
        trace_name="rag-query",
        tags=[provider, mode],
        metadata={"provider": provider, "model": model, "mode": mode, "top_k": str(top_k)},
    ):
        langfuse = get_langfuse()
        langfuse.update_current_span(
            input={"question": question, "provider": provider, "model": model, "mode": mode, "top_k": top_k}
        )

        sources = [] if mode == "llm" else retrieve(store, question, top_k)
        langfuse.update_current_span(
            output={"sources": [f"{s['doc_name']} (score {s.get('score', 0):.3f})" for s in sources]}
        )
        if mode == "rag" and not sources:
            return [], iter(["No documents indexed yet. Upload some documents first."])

        messages = build_messages(question, sources, mode)
        return sources, stream_chat(provider, model, messages)
