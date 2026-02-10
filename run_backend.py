#!/usr/bin/env python
"""Wraith backend launcher."""

import os
import sys
from pathlib import Path

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
load_dotenv()

if __name__ == "__main__":
    import uvicorn

    print("=" * 60)
    print("Wraith API - Local LLM Mode")
    print("=" * 60)
    print(f"Model directory: {os.getenv('WRAITH_MODEL_DIR', r'C:\wraith-llm\models')}")
    print(f"Primary model: {os.getenv('WRAITH_PRIMARY_MODEL', 'Qwen3-8B-Q8_0.gguf')}")
    print(f"Fallback model: {os.getenv('WRAITH_FALLBACK_MODEL', 'Qwen3-4B-Instruct-2507-F16.gguf')}")
    print("=" * 60)

    uvicorn.run(
        "backend.src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
