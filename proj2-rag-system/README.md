# RAG System (FastAPI + React)

Upload documents, ask questions about them, and get answers from an LLM with cited sources.
You can switch between a **local LLM (Ollama)** and **OpenAI** from the UI, per question.

```
INGEST:  file ─► text ─► chunks ─► embeddings ─► vector store (data/index.json)
QUERY:   question ─► embedding ─► top-k similar chunks ─► prompt ─► LLM ─► streamed answer + sources
```

## Project layout

```
proj2-rag-system/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI routes
│   │   ├── config.py          # settings from .env
│   │   └── rag/               # ← the RAG logic, one small file per step
│   │       ├── loader.py      # 1. file -> text (PDF, TXT, MD, CSV, JSON, YAML)
│   │       ├── chunker.py     # 2. text -> overlapping chunks
│   │       ├── llm.py         #    embeddings + chat for Ollama / OpenAI
│   │       ├── vector_store.py# 3. store vectors, cosine-similarity search
│   │       └── pipeline.py    # 4. ingest_document(), retrieve(), build_messages(), answer()
│   ├── requirements.txt
│   └── .env.example
├── frontend/                  # React (Vite) UI
│   └── src/
│       ├── api.js             # calls to the backend
│       ├── App.jsx
│       └── components/        # ModelPicker, Documents, Chat
└── docker-compose.yml
```

Start reading at `backend/app/rag/pipeline.py`. It shows the whole flow in about 80 lines.

## How switching models works

Ollama has an OpenAI-compatible API (`/v1`), so the backend uses the `openai` Python library for **both**
providers. Only the base URL and API key change (`rag/llm.py → get_client()`).

- **Chat model**: chosen in the UI for each question (Local/OpenAI toggle + model dropdown).
- **Embedding model**: set once in `backend/.env` (`EMBED_PROVIDER`, `EMBED_MODEL`). All documents must be
  embedded with the same model. If you change it, click **Re-index all** in the UI.

So you can embed locally for free and still answer with GPT, or the other way round.

## Run locally (dev)

Prereqs: Python 3.11+, Node 18+, [Ollama](https://ollama.com).

```bash
# 1. Local models
ollama serve                      # if not already running
ollama pull llama3.2              # chat model
ollama pull nomic-embed-text      # embedding model

# 2. Backend  → http://localhost:8000/docs
cd backend
cp .env.example .env              # add OPENAI_API_KEY here to enable OpenAI
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 3. Frontend → http://localhost:5173
cd frontend
npm install
npm run dev
```

## Run with Docker

```bash
cp backend/.env.example backend/.env     # optional: add OPENAI_API_KEY
docker compose up -d --build
docker logs -f rag-model-puller          # first run: wait for both models to download
```

Open http://localhost:3000. The API is at http://localhost:8000/docs.

> This uses the same ports as `proj1` (11434, 8000, 3000) and a native `ollama serve`.
> Stop those first.
>
> The Ollama container mounts `~/.ollama`, so it shares models with your native Ollama.
> Models you already pulled are not downloaded again.

## Using OpenAI

1. Put your key in `backend/.env`: `OPENAI_API_KEY=sk-...`
2. Restart the backend. The **OpenAI** button in the UI becomes active.
3. Optional: use OpenAI embeddings too, with `EMBED_PROVIDER=openai` and `EMBED_MODEL=text-embedding-3-small`,
   then click **Re-index all**.

## API

| Method | Path                 | What it does                                         |
|--------|----------------------|------------------------------------------------------|
| GET    | `/health`            | Status + number of documents/chunks                  |
| GET    | `/config`            | Providers, default models, embedding model           |
| GET    | `/models/{provider}` | Chat models available on `ollama` or `openai`        |
| GET    | `/documents`         | List indexed documents                               |
| POST   | `/documents`         | Upload files (multipart field `files`)               |
| DELETE | `/documents/{id}`    | Remove a document and its chunks                     |
| POST   | `/reindex`           | Re-embed all chunks with the current embedding model |
| POST   | `/query`             | Ask a question (streams NDJSON: sources, tokens, done) |

```bash
curl -F files=@runbook.md localhost:8000/documents

curl -N localhost:8000/query -H 'content-type: application/json' \
  -d '{"question": "How often are backups taken?", "provider": "ollama", "model": "llama3.2", "top_k": 4}'
```

## Tuning (backend/.env)

| Variable        | Default | Effect                                              |
|-----------------|---------|-----------------------------------------------------|
| `CHUNK_SIZE`    | 800     | Characters per chunk. Changes apply to new uploads. |
| `CHUNK_OVERLAP` | 150     | Characters shared between neighbouring chunks       |
| `TOP_K`         | 4       | Default number of chunks given to the LLM           |

## Limits (by design, to keep it simple)

- The vector store is one JSON file kept in memory. It's fine for a few thousand chunks. For more, swap
  `vector_store.py` for Chroma, Qdrant or pgvector.
- Each question is answered on its own, without chat history.
