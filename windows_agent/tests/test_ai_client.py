"""Unit tests for AI Models, Client, and OpenAI Adapter."""

import pytest
from src.ai.models import resolve_model, resolve_model_id, resolve_upstream_id, SUPPORTED_MODELS
from src.ai.client import AntigravityClient
from src.ai.openai_adapter import OpenAIAdapter


def test_model_resolution():
    m_high = resolve_model("gemini-3.8-flash-high")
    assert m_high.upstream_id == "gemini-3.8-flash-tiered"
    assert m_high.supports_thinking is True
    assert m_high.default_thinking_budget == 8192

    m_med = resolve_model("gemini-3.8-flash-medium")
    assert m_med.upstream_id == "gemini-3.8-flash-tiered"
    assert m_med.default_thinking_budget == 2048

    m_claude = resolve_model("claude-sonnet-4-6")
    assert m_claude.upstream_id == "claude-sonnet-4-6"
    assert m_claude.default_thinking_budget == 4096


def test_generation_config_preparation():
    client = AntigravityClient()
    m_high = resolve_model("gemini-3.8-flash-high")
    cfg = client._prepare_generation_config(m_high, {"temperature": 0.5, "maxOutputTokens": 4096})
    # Sizing rule: maxOutputTokens must be strictly greater than thinkingBudget
    assert cfg["thinkingConfig"]["thinkingBudget"] == 8192
    assert cfg["maxOutputTokens"] > 8192


def test_openai_messages_adapter():
    messages = [
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": "Hello!"},
        {"role": "assistant", "content": "Hi there!"},
        {"role": "user", "content": "Open calculator."}
    ]
    sys_inst, contents = OpenAIAdapter.parse_openai_messages(messages)
    assert sys_inst == "You are a helpful assistant."
    assert len(contents) == 3
    assert contents[0]["role"] == "user"
    assert contents[0]["parts"][0]["text"] == "Hello!"
    assert contents[1]["role"] == "model"
    assert contents[1]["parts"][0]["text"] == "Hi there!"


def test_openai_tools_adapter():
    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_active_window",
                "description": "Inspects focused window",
                "parameters": {"type": "object", "properties": {}}
            }
        }
    ]
    converted = OpenAIAdapter.parse_openai_tools(tools)
    assert converted is not None
    assert len(converted) == 1
    assert "functionDeclarations" in converted[0]
    assert converted[0]["functionDeclarations"][0]["name"] == "get_active_window"

