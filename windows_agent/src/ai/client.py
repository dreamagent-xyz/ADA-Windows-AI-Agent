"""HTTP/2 streaming client for the Antigravity Cloud API.
Keeps one pooled connection alive so every request skips DNS/TLS setup.
"""

import json
import logging
import threading
from typing import Any, AsyncGenerator, Dict, Generator, List, Optional

import httpx

from .models import resolve_model
from .token_manager import TokenManager

logger = logging.getLogger("antigravity.client")

BASE_API_URL = "https://daily-cloudcode-pa.googleapis.com/v1internal"
FALLBACK_MODEL = "gemini-3.8-flash-tiered"


def _http2_available() -> bool:
    try:
        import h2  # noqa: F401
        return True
    except Exception:
        return False


class AntigravityClient:
    """Direct API client for Antigravity models (Gemini, Claude, GPT-OSS)."""

    def __init__(
        self,
        token_manager: Optional[TokenManager] = None,
        base_url: str = BASE_API_URL,
        timeout: float = 60.0
    ):
        self.token_manager = token_manager or TokenManager()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client: Optional[httpx.Client] = None
        self._client_lock = threading.Lock()

    @property
    def http(self) -> httpx.Client:
        with self._client_lock:
            if self._client is None:
                self._client = httpx.Client(
                    http2=_http2_available(),
                    timeout=httpx.Timeout(self.timeout, connect=8.0),
                    limits=httpx.Limits(max_keepalive_connections=4, keepalive_expiry=300),
                )
            return self._client

    def warmup(self) -> None:
        """Opens the TLS connection ahead of the first real request."""
        try:
            self.http.head(self.base_url.split("/v1")[0], timeout=5.0)
        except Exception as e:
            logger.debug(f"warmup skipped: {e}")

    def close(self) -> None:
        with self._client_lock:
            if self._client is not None:
                self._client.close()
                self._client = None

    def _get_headers(self) -> Dict[str, str]:
        token = self.token_manager.get_access_token()
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "antigravity-cli",
        }

    def _prepare_generation_config(self, model_info, generation_config: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Ensures maxOutputTokens > thinkingBudget."""
        cfg = dict(generation_config or {"temperature": 0.7, "maxOutputTokens": 8192})
        max_tokens = cfg.get("maxOutputTokens", 8192)
        if model_info.supports_thinking and model_info.default_thinking_budget:
            budget = model_info.default_thinking_budget
            if "thinkingConfig" not in cfg:
                if max_tokens <= budget:
                    cfg["maxOutputTokens"] = budget + 2048
                cfg["thinkingConfig"] = {"thinkingBudget": budget}
            else:
                user_budget = cfg["thinkingConfig"].get("thinkingBudget", budget)
                if max_tokens <= user_budget:
                    cfg["maxOutputTokens"] = user_budget + 2048
        elif "thinkingConfig" in cfg:
            cfg.pop("thinkingConfig")
        return cfg

    def _build_body(self, model, contents, system_instruction, generation_config, tools) -> Dict[str, Any]:
        model_info = resolve_model(model)
        payload: Dict[str, Any] = {
            "contents": contents or [],
            "generationConfig": self._prepare_generation_config(model_info, generation_config),
        }
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
        if tools:
            payload["tools"] = tools
        return {"model": model_info.upstream_id, "request": payload}

    @staticmethod
    def _parse_sse_lines(lines) -> Generator[Dict[str, Any], None, None]:
        for line in lines:
            line = line.strip()
            if not line or not line.startswith("data:"):
                continue
            raw = line[5:].strip()
            if raw == "[DONE]":
                break
            try:
                yield json.loads(raw)
            except json.JSONDecodeError:
                continue

    def fetch_models(self) -> Dict[str, Any]:
        resp = self.http.post(f"{self.base_url}:fetchAvailableModels", headers=self._get_headers(), json={})
        resp.raise_for_status()
        return resp.json()

    async def afetch_models(self) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}:fetchAvailableModels", headers=self._get_headers(), json={})
            resp.raise_for_status()
            return resp.json()

    def stream_generate_content(
        self,
        model: Optional[str] = None,
        contents: Optional[List[Dict[str, Any]]] = None,
        system_instruction: Optional[str] = None,
        generation_config: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> Generator[Dict[str, Any], None, None]:
        """True token streaming (yields SSE chunks as they arrive)."""
        url = f"{self.base_url}:streamGenerateContent?alt=sse"
        body = self._build_body(model, contents, system_instruction, generation_config, tools)

        for attempt in range(3):
            with self.http.stream("POST", url, headers=self._get_headers(), json=body) as response:
                if response.status_code == 200:
                    yield from self._parse_sse_lines(response.iter_lines())
                    return
                err_text = response.read().decode("utf-8", "replace")
                status = response.status_code
            if status == 401 and attempt == 0:
                logger.warning("401 from API, refreshing token and retrying")
                self.token_manager.refresh()
                continue
            if status in (429, 503) and body["model"] != FALLBACK_MODEL:
                logger.warning(f"{body['model']} returned {status}, falling back to {FALLBACK_MODEL}")
                body["model"] = FALLBACK_MODEL
                continue
            logger.error(f"GenerateContent failed {status}: {err_text[:500]}")
            raise httpx.HTTPStatusError(f"API error {status}: {err_text[:300]}", request=None, response=None)

    async def astream_generate_content(
        self,
        model: Optional[str] = None,
        contents: Optional[List[Dict[str, Any]]] = None,
        system_instruction: Optional[str] = None,
        generation_config: Optional[Dict[str, Any]] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        url = f"{self.base_url}:streamGenerateContent?alt=sse"
        body = self._build_body(model, contents, system_instruction, generation_config, tools)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(3):
                async with client.stream("POST", url, headers=self._get_headers(), json=body) as response:
                    if response.status_code == 200:
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if not line.startswith("data:"):
                                continue
                            raw = line[5:].strip()
                            if raw == "[DONE]":
                                break
                            try:
                                yield json.loads(raw)
                            except json.JSONDecodeError:
                                continue
                        return
                    err = (await response.aread()).decode("utf-8", "replace")
                    status = response.status_code
                if status == 401 and attempt == 0:
                    self.token_manager.refresh()
                    continue
                if status in (429, 503) and body["model"] != FALLBACK_MODEL:
                    body["model"] = FALLBACK_MODEL
                    continue
                raise httpx.HTTPStatusError(f"API error {status}: {err[:300]}", request=None, response=None)
