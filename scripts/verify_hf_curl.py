"""
Verify HF token using a curl-style request (no extra deps: stdlib urllib only).

Same as: curl https://router.huggingface.co/v1/chat/completions \
  -H "Authorization: Bearer $HF_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"model":"...", "messages":[...], "stream":false}'

Run from repo root: python3 scripts/verify_hf_curl.py
"""

import json
import os
import sys
import urllib.request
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

    print("Curl-style verification (router.huggingface.co/v1/chat/completions)")
    print("=" * 50)
    print(f"  Model: {model}")

    url = "https://router.huggingface.co/v1/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "What is the capital of France?"}],
        "stream": False,
        "max_tokens": 50,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode())
            content = (data.get("choices") or [{}])[0].get("message", {}).get("content", "")
            print("  OK - Response:", (content or str(data))[:80])
        return 0
    except urllib.error.HTTPError as e:
        print("  FAIL - HTTP", e.code)
        try:
            err = e.read().decode()
            print("  Body:", err[:300])
        except Exception:
            pass
        return 1
    except Exception as e:
        print("  FAIL:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
