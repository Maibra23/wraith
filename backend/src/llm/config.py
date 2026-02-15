"""Local LLM configuration."""

from __future__ import annotations
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULT_MODEL_DIR = Path(os.getenv("WRAITH_MODEL_DIR", r"C:\wraith-llm\models"))
PRIMARY_MODEL = "Qwen3-4B-Instruct-2507-F16.gguf"
FALLBACK_MODEL = "Qwen3-8B-Q8_0.gguf"


@dataclass
class LocalLLMConfig:
    model_dir: Path = field(default_factory=lambda: DEFAULT_MODEL_DIR)
    primary_model: str = PRIMARY_MODEL
    fallback_model: str = FALLBACK_MODEL
    n_ctx: int = 8192
    n_gpu_layers: int = -1  # -1 = all on GPU
    max_gpu_usage: float = 0.90  # Cap GPU VRAM usage at 90%
    n_batch: int = 512
    n_threads: int = 4
    temperature: float = 0.7
    max_tokens: int = 2048
    top_p: float = 0.95
    top_k: int = 40
    repeat_penalty: float = 1.1
    load_timeout_seconds: int = 120
    inference_timeout_seconds: int = 180

    @property
    def primary_model_path(self) -> Path:
        return self.model_dir / self.primary_model

    @property
    def fallback_model_path(self) -> Path:
        return self.model_dir / self.fallback_model

    def validate(self) -> tuple[bool, str]:
        if not self.model_dir.exists():
            return False, f"Model directory not found: {self.model_dir}"
        if not self.primary_model_path.exists():
            if not self.fallback_model_path.exists():
                return False, f"No models found in {self.model_dir}"
            return True, "Primary missing, will use fallback"
        return True, "Configuration valid"

    @classmethod
    def from_env(cls) -> "LocalLLMConfig":
        return cls(
            model_dir=Path(os.getenv("WRAITH_MODEL_DIR", str(DEFAULT_MODEL_DIR))),
            primary_model=os.getenv("WRAITH_PRIMARY_MODEL", PRIMARY_MODEL),
            fallback_model=os.getenv("WRAITH_FALLBACK_MODEL", FALLBACK_MODEL),
            n_ctx=int(os.getenv("WRAITH_CTX_SIZE", "8192")),
            n_gpu_layers=int(os.getenv("WRAITH_GPU_LAYERS", "-1")),
            max_gpu_usage=float(os.getenv("WRAITH_MAX_GPU_USAGE", "0.90")),
            temperature=float(os.getenv("WRAITH_TEMPERATURE", "0.7")),
            max_tokens=int(os.getenv("WRAITH_MAX_TOKENS", "2048")),
            inference_timeout_seconds=int(os.getenv("WRAITH_INFERENCE_TIMEOUT", "180")),
        )


_config: Optional[LocalLLMConfig] = None


def get_config() -> LocalLLMConfig:
    global _config
    if _config is None:
        _config = LocalLLMConfig.from_env()
    return _config


def set_config(config: LocalLLMConfig) -> None:
    global _config
    _config = config
