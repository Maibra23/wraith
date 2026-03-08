"""Stub LLM client when no provider is configured. Keeps Ollama code but disabled by default."""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, Optional

from .base import LLMBase
from .exceptions import LLMConnectionError


class StubLLMClient(LLMBase):
    """Placeholder client when neither Hugging Face nor Ollama is configured."""

    _MSG = (
        "LLM not configured. Set HF_TOKEN for Hugging Face, or USE_OLLAMA=1 for local Ollama."
    )

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        raise LLMConnectionError(self._MSG)

    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
    ) -> Dict[str, Any]:
        raise LLMConnectionError(self._MSG)

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        raise LLMConnectionError(self._MSG)

    async def health_check(self) -> bool:
        return False
