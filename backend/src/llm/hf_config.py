"""HuggingFace serverless LLM configuration from environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class HFConfig:
    """Configuration for HuggingFace serverless inference."""

    token: str
    token_fallback: str  # optional; used on 401 when main token fails
    model_id: str
    fallback_ids: List[str]
    model_suffix: str
    base_url: str
    timeout_seconds: float
    max_retries: int
    # Cap on one call across the whole model chain: 3 models x 90s would otherwise reach
    # the 300s request limit before the chain gives up.
    total_timeout_seconds: float = 120.0

    @classmethod
    def from_env(cls) -> "HFConfig":
        token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
        token_fallback = (
            os.getenv("HF_TOKEN_FALLBACK")
            or os.getenv("HUGGINGFACE_TOKEN_FALLBACK")
            or os.getenv("hf_token_fallback")
            or ""
        ).strip()
        model_id = os.getenv("HF_MODEL_ID", "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra").strip()
        fallbacks_str = os.getenv("HF_MODEL_FALLBACKS", "Qwen/Qwen3-235B-A22B-Instruct-2507:deepinfra,Qwen/Qwen3.5-9B:deepinfra").strip()
        fallback_ids = [f.strip() for f in fallbacks_str.split(",") if f.strip()]
        suffix = os.getenv("HF_MODEL_SUFFIX", "").strip()
        base_url = os.getenv("HF_BASE_URL", "https://router.huggingface.co").rstrip("/")
        timeout = float(os.getenv("HF_TIMEOUT", "60"))
        max_retries = int(os.getenv("HF_MAX_RETRIES", "3"))
        total_timeout = float(os.getenv("HF_TOTAL_TIMEOUT", "120"))
        return cls(
            token=token,
            token_fallback=token_fallback,
            model_id=model_id,
            fallback_ids=fallback_ids,
            model_suffix=suffix,
            base_url=base_url,
            timeout_seconds=timeout,
            max_retries=max_retries,
            total_timeout_seconds=total_timeout,
        )

    def model_chain(self) -> List[str]:
        """Ordered list of model IDs to try (primary first, then fallbacks)."""
        chain = [self.model_id]
        for fid in self.fallback_ids:
            if fid not in chain:
                chain.append(fid)
        return chain

    def full_model_id(self, model_id: str) -> str:
        """Model ID with optional provider suffix. If model_id already contains ':', use as-is (per-model provider)."""
        if ":" in model_id:
            return model_id
        if self.model_suffix and not model_id.endswith(self.model_suffix):
            return model_id + self.model_suffix
        return model_id
