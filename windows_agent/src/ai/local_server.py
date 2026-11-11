"""FastAPI Local Server providing OpenAI-compatible endpoints."""

import asyncio
import logging
import threading
from typing import Any, Dict, Optional
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
import uvicorn

from .client import AntigravityClient
from .openai_adapter import OpenAIAdapter
from .models import AVAILABLE_MODELS, SUPPORTED_MODELS

logger = logging.getLogger("antigravity.server")

app = FastAPI(title="Antigravity Desktop Agent API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_client: Optional[AntigravityClient] = None
_adapter: Optional[OpenAIAdapter] = None


def get_adapter() -> OpenAIAdapter:
    global _client, _adapter
    if _adapter is None:
        _client = AntigravityClient()
        _adapter = OpenAIAdapter(_client)
    return _adapter


@app.get("/health")
def health():
    return {"status": "ok", "service": "antigravity-desktop-agent"}


@app.get("/v1/models")
def list_models():
    models_data = []
    for m_id, info in SUPPORTED_MODELS.items():
        models_data.append({
            "id": m_id,
            "object": "model",
            "created": 1700000000,
            "owned_by": info.provider,
            "display_name": info.display_name,
            "context_window": info.context_window,
        })
    return {"object": "list", "data": models_data}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    adapter = get_adapter()
    stream = body.get("stream", False)

    if stream:
        return StreamingResponse(
            adapter.chat_completion_stream(body),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive"}
        )
    else:
        resp = await adapter.chat_completion(body)
        return JSONResponse(content=resp)


class LocalServerDaemon:
    """Runs FastAPI uvicorn server in a background thread."""

    def __init__(self, host: str = "127.0.0.1", port: int = 8000):
        self.host = host
        self.port = port
        self.server: Optional[uvicorn.Server] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        cfg = uvicorn.Config(
            app=app,
            host=self.host,
            port=self.port,
            log_level="warning",
            loop="asyncio",
            log_config=None,
        )
        self.server = uvicorn.Server(cfg)

        def _run():
            asyncio.run(self.server.serve())

        self._thread = threading.Thread(target=_run, daemon=True, name="LocalAPIServer")
        self._thread.start()
        logger.info(f"Local OpenAI-compatible API server started on http://{self.host}:{self.port}")

    def stop(self) -> None:
        if self.server:
            self.server.should_exit = True

