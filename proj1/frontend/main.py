import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, StreamingResponse

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")

app = FastAPI(title="Llama2 Frontend")


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.get("/api/health")
async def health():
    async with httpx.AsyncClient(timeout=5) as client:
        r = await client.get(f"{BACKEND_URL}/health")
    return r.json()


@app.post("/api/chat")
async def chat(request: Request):
    body = await request.body()

    async def stream():
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST", f"{BACKEND_URL}/chat", content=body,
                headers={"Content-Type": "application/json"},
            ) as r:
                async for chunk in r.aiter_text():
                    yield chunk

    return StreamingResponse(stream(), media_type="text/plain")
