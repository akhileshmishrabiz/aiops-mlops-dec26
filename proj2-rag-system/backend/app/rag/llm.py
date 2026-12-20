"""Talk to LLMs: local (Ollama) or OpenAI.

Ollama exposes an OpenAI-compatible API at /v1, so ONE client library
(the `openai` package) works for both providers. Only the URL and key change.
"""

from collections.abc import Iterator
from datetime import datetime, timezone

from langfuse import get_client as get_langfuse, observe
from openai import OpenAI

from app import config

PROVIDERS = ("ollama", "openai")


def get_client(provider: str) -> OpenAI:
    """Return an OpenAI-style client pointed at the chosen provider."""
    if provider == "ollama":
        return OpenAI(base_url=f"{config.OLLAMA_URL}/v1", api_key="ollama")

    if provider == "openai":
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is not set in the backend .env file")
        return OpenAI(api_key=config.OPENAI_API_KEY)

    raise ValueError(f"Unknown provider '{provider}'. Use one of: {PROVIDERS}")


# Tracing: @observe records each call as an observation in Langfuse.
# Inputs/outputs that are huge (raw vectors) are not captured; we log a summary instead.


@observe(name="embed", as_type="embedding", capture_input=False, capture_output=False)
def embed_texts(texts: list[str], batch_size: int = 64) -> list[list[float]]:
    """Turn each text into a vector using the configured embedding model."""
    client = get_client(config.EMBED_PROVIDER)
    vectors = []
    prompt_tokens = 0
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = client.embeddings.create(model=config.EMBED_MODEL, input=batch)
        vectors.extend(item.embedding for item in response.data)
        if response.usage:
            prompt_tokens += response.usage.prompt_tokens or 0

    get_langfuse().update_current_generation(
        model=config.EMBED_MODEL,
        input=texts if len(texts) == 1 else f"{len(texts)} texts",
        output=f"{len(vectors)} vectors x {len(vectors[0]) if vectors else 0} dims",
        metadata={"provider": config.EMBED_PROVIDER},
        usage_details={"input": prompt_tokens} if prompt_tokens else None,
    )
    return vectors


@observe(name="llm-chat", as_type="generation", capture_input=False)
def stream_chat(provider: str, model: str, messages: list[dict]) -> Iterator[str]:
    """Send messages to the LLM and yield the answer piece by piece.

    The decorator keeps the generation open until the stream is fully consumed,
    then records the joined answer as its output.
    """
    langfuse = get_langfuse()
    langfuse.update_current_generation(
        model=model, input=messages, metadata={"provider": provider}
    )

    client = get_client(provider)
    stream = client.chat.completions.create(
        model=model,
        messages=messages,
        stream=True,
        stream_options={"include_usage": True},  # last chunk carries token counts
    )
    first_token = True
    for chunk in stream:
        if chunk.usage:
            langfuse.update_current_generation(
                usage_details={
                    "input": chunk.usage.prompt_tokens,
                    "output": chunk.usage.completion_tokens,
                }
            )
        if chunk.choices and chunk.choices[0].delta.content:
            if first_token:  # lets Langfuse show time-to-first-token
                langfuse.update_current_generation(completion_start_time=datetime.now(timezone.utc))
                first_token = False
            yield chunk.choices[0].delta.content


def list_chat_models(provider: str) -> list[str]:
    """List chat models available on a provider (embedding models filtered out)."""
    client = get_client(provider)
    names = sorted(model.id for model in client.models.list())

    if provider == "ollama":
        return [n for n in names if "embed" not in n]

    # OpenAI returns every model (audio, images, ...). Keep the chat ones.
    skip_words = ("audio", "realtime", "tts", "transcribe", "image", "search", "embed")
    return [
        n
        for n in names
        if n.startswith(("gpt-", "o1", "o3", "o4", "chatgpt"))
        and not any(word in n for word in skip_words)
    ]
