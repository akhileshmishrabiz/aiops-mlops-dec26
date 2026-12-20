"""All settings come from environment variables (or a .env file)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# --- LLM providers ---------------------------------------------------------
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Provider + model used when the UI doesn't choose one.
DEFAULT_PROVIDER = os.getenv("DEFAULT_PROVIDER", "ollama")
DEFAULT_MODELS = {
    "ollama": os.getenv("OLLAMA_CHAT_MODEL", "llama3.2"),
    "openai": os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
}

# --- Embeddings ------------------------------------------------------------
# Every chunk in the index must be embedded with the SAME model.
# If you change these, call POST /reindex (or click "Re-index" in the UI).
EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "ollama")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")

# --- RAG tuning ------------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))  # characters per chunk
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))  # characters shared by neighbours
TOP_K = int(os.getenv("TOP_K", "4"))  # chunks sent to the LLM

# --- Storage ---------------------------------------------------------------
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
INDEX_FILE = DATA_DIR / "index.json"
