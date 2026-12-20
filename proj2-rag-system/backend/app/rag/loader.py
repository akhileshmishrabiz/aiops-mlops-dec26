"""Step 1 of RAG: turn an uploaded file into plain text."""

import io
from pathlib import Path

from pypdf import PdfReader

TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".log", ".yaml", ".yml"}
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS | {".pdf"}


def load_text(filename: str, data: bytes) -> str:
    """Return the text content of a file given its name and raw bytes."""
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages)

    if extension in TEXT_EXTENSIONS:
        return data.decode("utf-8", errors="ignore")

    raise ValueError(
        f"Unsupported file type '{extension}'. "
        f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
    )
