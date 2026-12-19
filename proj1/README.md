# Llama 2 locally with Docker Compose (Ollama)

Runs Meta's Llama 2 (7B) on your machine using [Ollama](https://ollama.com) in Docker, and exposes an HTTP API on `localhost:11434` that you can call from the terminal.

## What's in the stack

| Service        | Purpose                                                                 |
|----------------|-------------------------------------------------------------------------|
| `ollama`       | Model server, listens on port `11434`. Models stored in the `ollama_data` volume. |
| `model-puller` | One-shot job that downloads `llama2` into the volume, then exits.       |

## Prerequisites

- Docker Desktop (or Docker Engine) with Compose v2
- ~8 GB free RAM and ~4 GB free disk for the model

## Steps

### 1. Pull the images

```bash
docker compose pull
```

### 2. Start the stack

```bash
docker compose up -d
```

### 3. Wait for the model download to finish (~3.8 GB, first run only)

```bash
docker logs -f ollama-model-puller    # Ctrl+C once you see "success"
docker exec ollama ollama list        # llama2 should be listed
```

### 4. Send requests from the terminal

**Single prompt (full answer at once):**

```bash
curl http://localhost:11434/api/generate -d '{
  "model": "llama2",
  "prompt": "Explain Docker in two sentences.",
  "stream": false
}'
```

Print only the response text (requires `jq`):

```bash
curl -s http://localhost:11434/api/generate -d '{
  "model": "llama2",
  "prompt": "Explain Docker in two sentences.",
  "stream": false
}' | jq -r .response
```

**Streaming (watch tokens arrive live):**

```bash
curl http://localhost:11434/api/generate -d '{"model": "llama2", "prompt": "Write a haiku about Kubernetes."}'
```

**Chat format (multi-turn):**

```bash
curl -s http://localhost:11434/api/chat -d '{
  "model": "llama2",
  "stream": false,
  "messages": [
    {"role": "system", "content": "You are a concise DevOps assistant."},
    {"role": "user", "content": "What is a liveness probe?"}
  ]
}' | jq -r .message.content
```

**Interactive chat inside the container:**

```bash
docker exec -it ollama ollama run llama2
```

The first request after startup is slower because the model loads into memory.

## Useful commands

```bash
docker compose ps              # service status
docker compose logs -f ollama  # server logs
docker compose down            # stop (keeps downloaded model)
docker compose down -v         # stop and delete the model volume
```

## Troubleshooting

- **`model "llama2" not found`**: the download hasn't finished. Check `docker logs ollama-model-puller`.
- **Slow responses**: on macOS, Docker runs on CPU only (no Metal GPU access). Give Docker more CPUs/RAM in Docker Desktop → Settings → Resources.
- **Port 11434 in use**: a native Ollama is probably running. Quit it, or change the port mapping in `docker-compose.yml`.
