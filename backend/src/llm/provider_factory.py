"""Provider factory: select local or HuggingFace LLM based on environment."""

from __future__ import annotations

import os
from typing import Union

from .hf_serverless_provider import HFServerlessProvider


def _use_hf() -> bool:
    """True if HuggingFace provider should be used (default when HF_TOKEN set)."""
    provider = (os.getenv("WRAITH_LLM_PROVIDER") or "").strip().lower()
    token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
    if provider == "hf":
        return bool(token)
    if provider == "local":
        return False
    # Unset: use HF when token is present (disables local by default when HF configured)
    return bool(token)


_hf_provider: HFServerlessProvider | None = None
_local_provider: LocalLLMProvider | None = None


def get_llm_provider():
    """Return the singleton LLM provider (HF or local) based on env."""
    global _hf_provider, _local_provider
    if _use_hf():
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


async def get_initialized_provider():
    """Return the provider, ensuring it is initialized (local: load model; HF: ready)."""
    provider = get_llm_provider()
    if not getattr(provider, "is_loaded", False):
        if provider.__class__.__name__ == "HFServerlessProvider":
            provider._is_loaded = True
        else:
            await provider.initialize()
    return provider
