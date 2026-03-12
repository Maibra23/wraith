"""Provider factory: select local or HuggingFace LLM based on environment."""

from __future__ import annotations

import asyncio
import os
from typing import Union

from .hf_serverless_provider import HFServerlessProvider

# Lock so only one request does invalidate+retry on 401 at a time
_hf_invalidate_lock = asyncio.Lock()


def _use_hf() -> bool:
    """True if HuggingFace provider should be used. HF is the standard; local is opt-in only."""
    provider = (os.getenv("WRAITH_LLM_PROVIDER") or "").strip().lower()
    if provider == "local":
        return False
    # hf or unset: use HF (standard). Local LLM is disabled until WRAITH_LLM_PROVIDER=local is set.
    return True


_hf_provider: HFServerlessProvider | None = None
_local_provider: LocalLLMProvider | None = None


def get_llm_provider():
    """Return the singleton LLM provider (HF or local) based on env."""
    global _hf_provider, _local_provider
    if _use_hf():
        token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
        if not token:
            raise RuntimeError(
                "HuggingFace LLM is the standard and requires HF_TOKEN. "
                "Set HF_TOKEN in .env, or set WRAITH_LLM_PROVIDER=local to use local GGUF."
            )
        if _hf_provider is None:
            _hf_provider = HFServerlessProvider()
        return _hf_provider
    if _local_provider is None:
        try:
            from .local_provider import LocalLLMProvider
        except ImportError as e:
            raise RuntimeError(
                "Local LLM requested but llama_cpp not available. "
                "Install llama-cpp-python or set WRAITH_LLM_PROVIDER=hf with HF_TOKEN."
            ) from e
        _local_provider = LocalLLMProvider()
    return _local_provider


async def invalidate_hf_provider() -> None:
    """Clear the HF provider singleton so the next get_llm_provider() re-reads env (e.g. after 401)."""
    global _hf_provider
    async with _hf_invalidate_lock:
        if _hf_provider is not None and hasattr(_hf_provider, "_client") and _hf_provider._client is not None:
            await _hf_provider._client.aclose()
            _hf_provider._client = None
        _hf_provider = None


async def get_initialized_provider():
    """Return the provider, ensuring it is initialized (local: load model; HF: ready)."""
    provider = get_llm_provider()
    if not getattr(provider, "is_loaded", False):
        if provider.__class__.__name__ == "HFServerlessProvider":
            provider._is_loaded = True
        else:
            await provider.initialize()
    return provider
