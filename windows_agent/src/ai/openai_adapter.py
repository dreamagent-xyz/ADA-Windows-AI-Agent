"""OpenAI API Protocol Adapter for Antigravity backend.
Translates OpenAI chat completion format <-> Antigravity internal protocol.
"""

import json
import time
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

from .client import AntigravityClient
from .models import resolve_model_id


class OpenAIAdapter:
    """Translates OpenAI Chat Completion requests to Antigravity and back."""

    def __init__(self, client: AntigravityClient):
        self.client = client

    @staticmethod
    def parse_openai_messages(
        messages: List[Dict[str, Any]]
    ) -> Tuple[Optional[str], List[Dict[str, Any]]]:
        """Splits OpenAI messages into system_instruction and Antigravity contents."""
        system_instructions: List[str] = []
        contents: List[Dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            parts: List[Dict[str, Any]] = []
            if isinstance(content, str) and content:
                parts.append({"text": content})
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            parts.append({"text": item.get("text", "")})
                        elif item.get("type") == "image_url":
                            img_url = item.get("image_url", {}).get("url", "")
                            if img_url.startswith("data:"):
                                header, b64 = img_url.split(",", 1)
                                mime = header.split(";")[0].split(":")[1]
                                parts.append({
                                    "inlineData": {
                                        "mimeType": mime,
                                        "data": b64
                                    }
                                })
            elif content is not None:
                parts.append({"text": str(content)})

            if role in ("system", "developer"):
                text_content = " ".join(p["text"] for p in parts if "text" in p)
                if text_content:
                    system_instructions.append(text_content)
            elif role == "assistant":
                if "tool_calls" in msg and msg["tool_calls"]:
                    for tc in msg["tool_calls"]:
                        fn = tc.get("function", {})
                        args = fn.get("arguments", "{}")
                        try:
                            args_dict = json.loads(args) if isinstance(args, str) else args
                        except Exception:
                            args_dict = {}
                        parts.append({
                            "functionCall": {
                                "name": fn.get("name"),
                                "args": args_dict
                            }
                        })
                contents.append({"role": "model", "parts": parts})
            elif role == "tool":
                contents.append({
                    "role": "user",
                    "parts": [{
                        "functionResponse": {
                            "name": msg.get("name", "tool_result"),
                            "response": {"content": content}
                        }
                    }]
                })
            else:  # user
                contents.append({"role": "user", "parts": parts})

        system_instruction = "\n\n".join(system_instructions) if system_instructions else None
        return system_instruction, contents

    @staticmethod
    def parse_openai_tools(tools: Optional[List[Dict[str, Any]]]) -> Optional[List[Dict[str, Any]]]:
        """Converts OpenAI tools schema into Antigravity functionDeclarations."""
        if not tools:
            return None

        func_decls = []
        for t in tools:
            if t.get("type") == "function":
                fn = t.get("function", {})
                func_decls.append({
                    "name": fn.get("name"),
                    "description": fn.get("description", ""),
                    "parameters": fn.get("parameters", {"type": "OBJECT", "properties": {}})
                })

        return [{"functionDeclarations": func_decls}] if func_decls else None

    async def chat_completion_stream(
        self,
        request: Dict[str, Any]
    ) -> AsyncGenerator[str, None]:
        """Streams OpenAI-compatible chunk events."""
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        created = int(time.time())
        model_req = request.get("model", "gemini-3.8-flash-medium")
        resolved_model = resolve_model_id(model_req)

        system_inst, contents = self.parse_openai_messages(request.get("messages", []))
        tools = self.parse_openai_tools(request.get("tools"))

        gen_config = {
            "temperature": request.get("temperature", 0.7),
            "maxOutputTokens": request.get("max_tokens", 8192),
        }
        if "top_p" in request:
            gen_config["topP"] = request["top_p"]

        yield f"data: {json.dumps({'id': completion_id, 'object': 'chat.completion.chunk', 'created': created, 'model': resolved_model, 'choices': [{'index': 0, 'delta': {'role': 'assistant', 'content': ''}, 'finish_reason': None}]})}\n\n"

        async for chunk in self.client.astream_generate_content(
            model=resolved_model,
            contents=contents,
            system_instruction=system_inst,
            generation_config=gen_config,
            tools=tools,
        ):
            candidates = chunk.get("response", {}).get("candidates", [])
            if not candidates:
                continue

            for cand in candidates:
                parts = cand.get("content", {}).get("parts", [])
                for part in parts:
                    if "text" in part:
                        delta = {"content": part["text"]}
                        chunk_payload = {
                            "id": completion_id,
                            "object": "chat.completion.chunk",
                            "created": created,
                            "model": resolved_model,
                            "choices": [{"index": 0, "delta": delta, "finish_reason": None}]
                        }
                        yield f"data: {json.dumps(chunk_payload)}\n\n"

                    elif "functionCall" in part:
                        fc = part["functionCall"]
                        tool_call_delta = {
                            "tool_calls": [{
                                "index": 0,
                                "id": fc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                                "type": "function",
                                "function": {
                                    "name": fc.get("name"),
                                    "arguments": json.dumps(fc.get("args", {}))
                                }
                            }]
                        }
                        chunk_payload = {
                            "id": completion_id,
                            "object": "chat.completion.chunk",
                            "created": created,
                            "model": resolved_model,
                            "choices": [{"index": 0, "delta": tool_call_delta, "finish_reason": None}]
                        }
                        yield f"data: {json.dumps(chunk_payload)}\n\n"

        # Final chunk
        yield f"data: {json.dumps({'id': completion_id, 'object': 'chat.completion.chunk', 'created': created, 'model': resolved_model, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]})}\n\n"
        yield "data: [DONE]\n\n"

    async def chat_completion(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Generates a complete non-streaming OpenAI Chat Completion response."""
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        created = int(time.time())
        model_req = request.get("model", "gemini-3.8-flash-medium")
        resolved_model = resolve_model_id(model_req)

        text_parts = []
        tool_calls = []

        async for chunk in self.client.astream_generate_content(
            model=resolved_model,
            contents=self.parse_openai_messages(request.get("messages", []))[1],
            system_instruction=self.parse_openai_messages(request.get("messages", []))[0],
            generation_config={"temperature": request.get("temperature", 0.7), "maxOutputTokens": request.get("max_tokens", 8192)},
            tools=self.parse_openai_tools(request.get("tools")),
        ):
            candidates = chunk.get("response", {}).get("candidates", [])
            for cand in candidates:
                for part in cand.get("content", {}).get("parts", []):
                    if "text" in part:
                        text_parts.append(part["text"])
                    elif "functionCall" in part:
                        fc = part["functionCall"]
                        tool_calls.append({
                            "id": fc.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                            "type": "function",
                            "function": {
                                "name": fc.get("name"),
                                "arguments": json.dumps(fc.get("args", {}))
                            }
                        })

        msg: Dict[str, Any] = {
            "role": "assistant",
            "content": "".join(text_parts) if text_parts else None
        }
        if tool_calls:
            msg["tool_calls"] = tool_calls

        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": created,
            "model": resolved_model,
            "choices": [{
                "index": 0,
                "message": msg,
                "finish_reason": "tool_calls" if tool_calls else "stop"
            }],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
        }

