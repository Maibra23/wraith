"""Base interfaces and configuration for LLM clients."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, Optional


@dataclass(frozen=True)
class LLMConfig:
    """Configuration for an LLM client.

    Default values are for local Ollama (QwenClient). For cloud models use
    HuggingFaceClient, which uses HF_MODEL_ID / HF_TOKEN and ignores these defaults.
    """

    base_url: str = "http://localhost:11434"
    model: str = "Qwen3-4B-Instruct-2507-F16.gguf"
    timeout: float = 60.0
    max_retries: int = 3
    retry_delay: float = 1.0


class LLMBase(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Generate a completion for the given prompt.

        Args:
            prompt: User prompt text.
            system_prompt: Optional system instructions.
            temperature: Sampling temperature (0.0-1.0).
            max_tokens: Maximum tokens to generate.

        Returns:
            Generated text completion.
        """

    @abstractmethod
    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Generate a JSON completion matching the schema.

        Args:
            prompt: User prompt text.
            schema: JSON schema for output shape.
            system_prompt: Optional system instructions.
            temperature: Sampling temperature (lower is better for structured output).

        Returns:
            Parsed JSON dictionary.

        Raises:
            json.JSONDecodeError: If output is not valid JSON.
        """

    @abstractmethod
    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """
        Stream completion tokens.

        Yields:
            Text chunks as they're generated.
        """
