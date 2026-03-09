"""LLM integration for Wraith (local and HuggingFace serverless)."""

from .base import LLMBase
from .config import LocalLLMConfig, get_config, set_config
from .hf_config import HFConfig
from .hf_serverless_provider import HFServerlessProvider
from .provider_factory import get_initialized_provider, get_llm_provider
from .service import LLMService

try:
    from .local_provider import LocalLLMProvider
except ImportError:
    LocalLLMProvider = None  # type: ignore[misc, assignment]

__all__ = [
    "LLMBase",
    "LocalLLMConfig",
    "get_config",
    "set_config",
    "HFConfig",
    "HFServerlessProvider",
    "LocalLLMProvider",
    "get_llm_provider",
    "get_initialized_provider",
    "LLMService",
]


def get_llm_client():
    """Backwards compatible: returns current LLM provider (local or HF)."""
    return get_llm_provider()
