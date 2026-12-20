"""Step 2 of RAG: split long text into small, overlapping chunks.

Why? Embedding models and LLM prompts work best with short passages,
and the overlap keeps a sentence that crosses a boundary from being lost.
"""

import re


def clean_text(text: str) -> str:
    """Collapse repeated spaces and blank lines."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Split text into chunks of roughly `chunk_size` characters.

    Each chunk tries to end on a natural boundary (paragraph, line, sentence,
    word) and the next chunk starts `overlap` characters before that end.
    """
    if overlap >= chunk_size // 2:
        raise ValueError("overlap must be smaller than half of chunk_size")

    text = clean_text(text)
    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            end = find_boundary(text, start + chunk_size // 2, end)

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break
        start = end - overlap

    return chunks


def find_boundary(text: str, earliest: int, latest: int) -> int:
    """Find the best place to cut between `earliest` and `latest`."""
    for separator in ("\n\n", "\n", ". ", " "):
        position = text.rfind(separator, earliest, latest)
        if position != -1:
            return position + len(separator)
    return latest
