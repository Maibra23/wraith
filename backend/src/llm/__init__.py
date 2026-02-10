"""Local LLM integration for Wraith."""

from .base import LLMBase
from .config import LocalLLMConfig, get_config, set_config
from .local_provider import (
    LocalLLMProvider,
    get_llm_provider,
    get_initialized_provider,
)
from .service import LLMService

__all__ = [
    "LLMBase",
    "LocalLLMConfig",
    "get_config",
    "set_config",
    "LocalLLMProvider",
    "get_llm_provider",
    "get_initialized_provider",
    "LLMService",
]


def get_llm_client() -> LocalLLMProvider:
    """Backwards compatible function."""
    return get_llm_provider()
