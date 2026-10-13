"""
Verify HF token using the OpenAI-compatible client (same format as HF docs).

Uses: openai.OpenAI(base_url="https://router.huggingface.co/v1", api_key=HF_TOKEN)

Install: pip install openai
Run from repo root: python3 scripts/verify_hf_openai.py
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"


def load_dotenv():
    if not ENV_FILE.exists():
        return
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, value)


def main():
    load_dotenv()
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
    if not token or not token.strip():
        print("FAIL: Set HF_TOKEN in .env")
        return 1

    model = os.getenv("HF_MODEL_ID", "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway").strip()
    suffix = os.getenv("HF_MODEL_SUFFIX", "").strip()
    if suffix and ":" not in model and not model.endswith(suffix):
        model = model + suffix

    print("OpenAI-compatible verification (router.huggingface.co)")
    print("=" * 50)
    print(f"  Model: {model}")

    try:
        from openai import OpenAI
    except ImportError:
        print("  Install: pip install openai")
        return 1

    try:
        client = OpenAI(
            base_url="https://router.huggingface.co/v1",
            api_key=token,
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "What is the capital of France?"}],
            max_tokens=50,
        )
        choices = getattr(completion, "choices", None) or []
        if not choices:
            print("  OK - Response: (no choices; request succeeded)")
            return 0
        msg = choices[0].message if hasattr(choices[0], "message") else None
        content = (getattr(msg, "content", None) if msg else None) or "(empty)"
        print("  OK - Response:", str(content)[:80])
        return 0
    except Exception as e:
        print("  FAIL:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
