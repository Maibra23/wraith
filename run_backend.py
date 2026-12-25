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

    if os.getenv("WRAITH_LLM_PROVIDER", "").strip().lower() == "local":
        print("Wraith API with local models")
    else:
        print("Wraith API with a hosted language model: scenario text is sent to Hugging Face")

    uvicorn.run(
        "backend.src.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
