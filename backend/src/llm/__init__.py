"""LLM client infrastructure package.

Default is cloud (HuggingFace) when HF_TOKEN is set; otherwise local Ollama (QwenClient).
Use get_llm_client() for the configured default, or instantiate HuggingFaceClient /
QwenClient directly.
"""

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
from .qwen_client import QwenClient
from .service import LLMService


def get_llm_client() -> Union[HuggingFaceClient, QwenClient]:
    """Return the default LLM client: HuggingFace (cloud) if HF_TOKEN is set, else Ollama (QwenClient)."""
    if os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN"):
        return HuggingFaceClient()
    return QwenClient()


__all__ = [
    "LLMBase",
    "LLMConfig",
    "QwenClient",
    "HuggingFaceClient",
    "get_llm_client",
    "LLMService",
    "LLMError",
    "ParsingError",
    "ClassificationError",
    "ExplanationError",
    "LLMConnectionError",
]

