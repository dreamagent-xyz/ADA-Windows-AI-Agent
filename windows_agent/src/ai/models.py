"""Supported Models and Reasoning Tier configuration for Antigravity API."""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class ModelInfo:
    id: str
    upstream_id: str
    display_name: str
    provider: str
    supports_thinking: bool = False
    default_thinking_budget: Optional[int] = None
    max_output_tokens: int = 8192
    context_window: int = 1048576


SUPPORTED_MODELS: Dict[str, ModelInfo] = {
    # Gemini 3.8 Flash Tiers (Map directly to upstream 'gemini-3.8-flash-tiered')
    "gemini-3.8-flash-high": ModelInfo(
        id="gemini-3.8-flash-high",
        upstream_id="gemini-3.8-flash-tiered",
        display_name="Gemini 3.8 Flash (High)",
        provider="Google",
        supports_thinking=True,
        default_thinking_budget=8192,
        max_output_tokens=16384,
        context_window=1048576,
    ),
    "gemini-3.8-flash-medium": ModelInfo(
        id="gemini-3.8-flash-medium",
        upstream_id="gemini-3.8-flash-tiered",
        display_name="Gemini 3.8 Flash (Medium)",
        provider="Google",
        supports_thinking=True,
        default_thinking_budget=2048,
        max_output_tokens=8192,
        context_window=1048576,
    ),
    "gemini-3.8-flash-low": ModelInfo(
        id="gemini-3.8-flash-low",
        upstream_id="gemini-3.8-flash-tiered",
        display_name="Gemini 3.8 Flash (Low)",
        provider="Google",
        supports_thinking=True,
        default_thinking_budget=512,
        max_output_tokens=8192,
        context_window=1048576,
    ),
    # Aliases
    "gemini-3.8-flash": ModelInfo(
        id="gemini-3.8-flash",
        upstream_id="gemini-3.8-flash-tiered",
        display_name="Gemini 3.8 Flash",
        provider="Google",
        supports_thinking=True,
        default_thinking_budget=2048,
        max_output_tokens=8192,
        context_window=1048576,
    ),
    # Claude Frontier Models
    "claude-sonnet-4-6": ModelInfo(
        id="claude-sonnet-4-6",
        upstream_id="claude-sonnet-4-6",
        display_name="Claude Sonnet 4.6 (Thinking)",
        provider="Anthropic",
        supports_thinking=True,
        default_thinking_budget=4096,
        max_output_tokens=16384,
        context_window=200000,
    ),
    "claude-opus-4-6-thinking": ModelInfo(
        id="claude-opus-4-6-thinking",
        upstream_id="claude-opus-4-6-thinking",
        display_name="Claude Opus 4.6 (Thinking)",
        provider="Anthropic",
        supports_thinking=True,
        default_thinking_budget=4096,
        max_output_tokens=16384,
        context_window=200000,
    ),
    # OpenAI Open-Weights Model
    "gpt-oss-120b-medium": ModelInfo(
        id="gpt-oss-120b-medium",
        upstream_id="gpt-oss-120b-medium",
        display_name="GPT-OSS 120B (Medium)",
        provider="OpenAI/OSS",
        supports_thinking=False,
        max_output_tokens=8192,
        context_window=128000,
    ),
    # High-Throughput Google Foundation Models
    "gemini-3-flash": ModelInfo(
        id="gemini-3-flash",
        upstream_id="gemini-3-flash",
        display_name="Gemini 3 Flash",
        provider="Google",
        supports_thinking=False,
        max_output_tokens=8192,
        context_window=1048576,
    ),
    "gemini-2.5-flash": ModelInfo(
        id="gemini-2.5-flash",
        upstream_id="gemini-2.5-flash",
        display_name="Gemini 2.5 Flash",
        provider="Google",
        supports_thinking=True,
        default_thinking_budget=1024,
        max_output_tokens=8192,
        context_window=1048576,
    ),
}

DEFAULT_MODEL_ID = "gemini-3.8-flash-medium"
AVAILABLE_MODELS = list(SUPPORTED_MODELS.keys())


def resolve_model(model_name: Optional[str]) -> ModelInfo:
    """Resolves any model name or alias to its ModelInfo definition."""
    if not model_name:
        return SUPPORTED_MODELS[DEFAULT_MODEL_ID]

    clean = model_name.strip().lower()
    if clean in SUPPORTED_MODELS:
        return SUPPORTED_MODELS[clean]

    # Prefix checks or fuzzy mapping
    for k, v in SUPPORTED_MODELS.items():
        if k in clean or clean in k:
            return v

    # Fallback to default
    return SUPPORTED_MODELS[DEFAULT_MODEL_ID]


def resolve_model_id(model_name: Optional[str]) -> str:
    return resolve_model(model_name).id


def resolve_upstream_id(model_name: Optional[str]) -> str:
    return resolve_model(model_name).upstream_id

