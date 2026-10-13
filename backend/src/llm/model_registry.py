"""Model registry for LLM fallback chain and configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class ModelTier(Enum):
    """Model priority tier for fallback strategy."""
    PRIMARY = "primary"
    FALLBACK = "fallback"
    EMERGENCY = "emergency"


class ModelStatus(Enum):
    """Runtime status of a model."""
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    RATE_LIMITED = "rate_limited"


@dataclass
class ModelConfig:
    """Configuration for a single LLM model."""
    model_id: str
    tier: ModelTier
    context_length: int
    avg_latency_ms: int
    enabled: bool = True
    status: ModelStatus = field(default=ModelStatus.UNKNOWN)
    
    # Model capabilities
    supports_json: bool = True
    supports_streaming: bool = True
    max_output_tokens: int = 4096


# Fallback chain (one provider each, so a single provider outage can't take down the chain):
# Qwen3-235B-Instruct-2507 (Scaleway) -> Qwen3-Next-80B-Instruct (DeepInfra) -> Llama 3.3 70B (Together)
MODEL_REGISTRY: List[ModelConfig] = [
    # PRIMARY: Qwen 3 235B Instruct 2507 - non-thinking, fastest in benchmarks (HF_MODEL_ID=...:scaleway)
    ModelConfig(
        model_id="Qwen/Qwen3-235B-A22B-Instruct-2507",
        tier=ModelTier.PRIMARY,
        context_length=32768,
        avg_latency_ms=1200,
        max_output_tokens=4096,
    ),
    # FALLBACK 1: Qwen 3 Next 80B Instruct (served via DeepInfra)
    ModelConfig(
        model_id="Qwen/Qwen3-Next-80B-A3B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=2000,
        max_output_tokens=4096,
    ),
    # FALLBACK 2: Qwen 2.5 72B
    ModelConfig(
        model_id="Qwen/Qwen2.5-72B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=900,
        max_output_tokens=8192,
    ),
    # FALLBACK 3: Llama 3.3 70B
    ModelConfig(
        model_id="meta-llama/Llama-3.3-70B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=128000,
        avg_latency_ms=300,
        max_output_tokens=4096,
    ),
    # EMERGENCY: Llama 3 8B
    ModelConfig(
        model_id="meta-llama/Meta-Llama-3-8B-Instruct",
        tier=ModelTier.EMERGENCY,
        context_length=8192,
        avg_latency_ms=700,
        max_output_tokens=2048,
    ),
]

# Alternative models (available but not in default chain)
ALTERNATIVE_MODELS: List[ModelConfig] = [
    ModelConfig(
        model_id="Qwen/Qwen2.5-Coder-7B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=960,
        enabled=False,  # Not in default chain
    ),
    ModelConfig(
        model_id="meta-llama/Llama-3.1-8B-Instruct",
        tier=ModelTier.EMERGENCY,
        context_length=8192,
        avg_latency_ms=710,
        enabled=False,
    ),
    ModelConfig(
        model_id="deepseek-ai/DeepSeek-V3",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=2900,
        enabled=False,  # Slower but good for complex reasoning
    ),
    ModelConfig(
        model_id="deepseek-ai/DeepSeek-R1",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=8100,
        enabled=False,  # Very slow but deep reasoning
    ),
]


def get_model_chain() -> List[str]:
    """Return ordered list of model IDs for fallback chain.
    
    Respects environment variable overrides:
    - HF_MODEL_ID: Primary model override
    - HF_MODEL_FALLBACKS: Comma-separated fallback models
    """
    # Check for environment overrides
    primary_override = os.getenv("HF_MODEL_ID")
    fallbacks_override = os.getenv("HF_MODEL_FALLBACKS")
    
    if primary_override or fallbacks_override:
        chain = []
        if primary_override:
            chain.append(primary_override)
        if fallbacks_override:
            chain.extend(f.strip() for f in fallbacks_override.split(",") if f.strip())
        if chain:
            return chain
    
    # Use registry defaults
    return [m.model_id for m in MODEL_REGISTRY if m.enabled]


def get_primary_model() -> str:
    """Return primary model ID."""
    # Check environment override first
    override = os.getenv("HF_MODEL_ID")
    if override:
        return override
    
    # Find first primary tier model
    for m in MODEL_REGISTRY:
        if m.tier == ModelTier.PRIMARY and m.enabled:
            return m.model_id
    
    # Fallback to first enabled model
    for m in MODEL_REGISTRY:
        if m.enabled:
            return m.model_id
    
    # Last resort
    return MODEL_REGISTRY[0].model_id


def get_model_config(model_id: str) -> Optional[ModelConfig]:
    """Get configuration for a specific model."""
    for m in MODEL_REGISTRY + ALTERNATIVE_MODELS:
        if m.model_id == model_id:
            return m
    return None


def get_all_models() -> List[ModelConfig]:
    """Return all registered models."""
    return MODEL_REGISTRY + ALTERNATIVE_MODELS


def get_models_by_tier(tier: ModelTier) -> List[ModelConfig]:
    """Return all models of a specific tier."""
    return [m for m in MODEL_REGISTRY if m.tier == tier and m.enabled]


def validate_model_id(model_id: str) -> bool:
    """Check if a model ID is in the registry."""
    return any(m.model_id == model_id for m in MODEL_REGISTRY + ALTERNATIVE_MODELS)
