# LLM Client Specification (Section A)

## Overview

**Current implementation (as of 2026):** The application uses a **local LLM** only. No HuggingFace or Ollama in the default path.

- **Provider:** `backend/src/llm/local_provider.py` (LocalLLMProvider) — llama-cpp-python with GGUF models (e.g. Qwen3).
- **Config:** `backend/src/llm/config.py` — `LocalLLMConfig.from_env()`; env vars use `WRAITH_` prefix (e.g. `WRAITH_MODEL_DIR`, `WRAITH_PRIMARY_MODEL`).
- **Entry point:** `get_llm_provider()` in `backend/src/llm/__init__.py` returns the local provider. GPU/CPU fallback; 90% VRAM cap; Qwen3 thinking tag handling.
- **LLMBase** – Abstract interface; LocalLLMProvider implements it.
- **LLMService** – `backend/src/llm/service.py` wraps the provider for parse, disambiguate, explain, surface_assumptions.

Critical constraint: The LLM is used for parsing, disambiguation, and explanation only. It does **not** compute equilibria or perform mathematical operations.

The sections below may describe alternative or legacy backends (Ollama, HuggingFace); the live code path is local GGUF only.

---

## 1. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     get_llm_client()                             │
│  HF_TOKEN set? → HuggingFaceClient (cloud)                       │
│  else          → QwenClient (local Ollama)                       │
└─────────────────────────────────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         ▼                    ▼                    ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
│  HuggingFace    │  │   QwenClient    │  │  LLMBase        │
│  Client         │  │   (Ollama)       │  │  (abstract)     │
│  Router API     │  │   /api/generate  │  │  complete       │
│  (primary)      │  │   (fallback)     │  │  complete_json  │
└─────────────────┘  └─────────────────┘  │  stream         │
                                           └─────────────────┘
```

---

## 2. LLMConfig

Configuration for an LLM client. Default values are for **local Ollama (QwenClient)**. HuggingFaceClient uses `HF_MODEL_ID` / `HF_TOKEN` and does not use these defaults.

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class LLMConfig:
    base_url: str = "http://localhost:11434"
    model: str = "Qwen3-4B-Instruct-2507-F16.gguf"
    timeout: float = 60.0
    max_retries: int = 3
    retry_delay: float = 1.0
```

---

## 3. LLMBase (Abstract Interface)

All LLM clients implement this interface.

```python
from abc import ABC, abstractmethod
from typing import Any, AsyncIterator, Dict, Optional

class LLMBase(ABC):
    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """Generate a completion. Returns generated text."""

    @abstractmethod
    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """Generate a JSON completion matching the schema."""

    @abstractmethod
    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Stream completion tokens."""
```

---

## 4. get_llm_client()

Default client factory. Use this so the app automatically uses cloud when configured.

```python
import os
from typing import Union
from llm import get_llm_client, HuggingFaceClient, QwenClient

# Default: cloud if HF_TOKEN set, else local Ollama
client: Union[HuggingFaceClient, QwenClient] = get_llm_client()

# Usage (same interface for both)
text = await client.complete("What is game theory?", max_tokens=100)
data = await client.complete_json(prompt, schema=schema)
async for chunk in client.stream(prompt):
    print(chunk, end="")
```

**Environment:**

- **Cloud (default when set):** `HF_TOKEN` or `HUGGINGFACE_TOKEN`; optionally `HF_MODEL_ID`, `HF_MODEL_FALLBACK`.
- **Local:** No HF token; Ollama at `LLMConfig.base_url` with `LLMConfig.model`.

---

## 5. Implementations

| Client             | Use case        | Config / env                          |
|--------------------|------------------|----------------------------------------|
| **HuggingFaceClient** | Cloud (primary) | `HF_TOKEN`, `HF_MODEL_ID`, `HF_MODEL_FALLBACK` |
| **QwenClient**        | Local Ollama     | `LLMConfig` (base_url, model, etc.)   |

Both implement `complete`, `complete_json`, `stream`, and optional helpers (e.g. `health_check`, `close`). See `qwen_client.md` and the HuggingFace Router API docs for per-client details.

---

## 6. Deliverables (Section A)

- `backend/src/llm/__init__.py` – Exports `LLMBase`, `LLMConfig`, `QwenClient`, `HuggingFaceClient`, `get_llm_client`.
- `backend/src/llm/base.py` – `LLMConfig` dataclass and `LLMBase` abstract class.
- `backend/src/llm/qwen_client.py` – QwenClient (Ollama).
- `backend/src/llm/hf_client.py` – HuggingFaceClient (cloud).
