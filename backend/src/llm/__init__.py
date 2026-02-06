"""LLM client infrastructure package.

Ollama is disabled by default. Use get_llm_client() for the configured default:
- USE_OLLAMA=1: use local Ollama (QwenClient)
- HF_TOKEN or HUGGINGFACE_TOKEN set: use Hugging Face (cloud)
- Otherwise: stub client (health_check False; analyze raises clear error)
"""

from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (parent of backend/)
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

import os
from typing import Union

from .base import LLMBase, LLMConfig
from .exceptions import (
    ClassificationError,
    ExplanationError,
    LLMConnectionError,
    LLMError,
    ParsingError,
)
from .hf_client import HuggingFaceClient
from .model_registry import (
    MODEL_REGISTRY,
    ModelConfig,
    ModelStatus,
    ModelTier,
    get_all_models,
    get_model_chain,
    get_model_config,
    get_models_by_tier,
    get_primary_model,
    validate_model_id,
)
from .qwen_client import QwenClient
from .service import LLMService
from .stub_client import StubLLMClient


def get_llm_client() -> Union[HuggingFaceClient, QwenClient, StubLLMClient]:
    """Return the default LLM client. Ollama is off unless USE_OLLAMA=1."""
    if os.getenv("USE_OLLAMA", "").strip() in ("1", "true", "yes"):
        return QwenClient()
    if os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN"):
        return HuggingFaceClient()
    return StubLLMClient()


__all__ = [
    # Base classes
    "LLMBase",
    "LLMConfig",
    # Clients
    "QwenClient",
    "HuggingFaceClient",
    "StubLLMClient",
    "get_llm_client",
    # Service
    "LLMService",
    # Errors
    "LLMError",
    "ParsingError",
    "ClassificationError",
    "ExplanationError",
    "LLMConnectionError",
    # Model Registry
    "MODEL_REGISTRY",
    "ModelConfig",
    "ModelStatus",
    "ModelTier",
    "get_all_models",
    "get_model_chain",
    "get_model_config",
    "get_models_by_tier",
    "get_primary_model",
    "validate_model_id",
]

