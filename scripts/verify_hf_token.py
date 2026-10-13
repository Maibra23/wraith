"""
Verify Hugging Face token (HF_TOKEN) for the Wraith backend.

Tries two approaches (same format our LLM provider uses):
1. Curl-style: POST to router.huggingface.co/v1/chat/completions (stdlib urllib)
2. OpenAI-compatible: openai.OpenAI(base_url=..., api_key=...) if 'openai' is installed

Whoami is optional (some tokens are inference-only and may 401 on whoami).

Run from repo root: python3 scripts/verify_hf_token.py

Or run separately:
  python3 scripts/verify_hf_curl.py   # curl-style, no extra deps
  python3 scripts/verify_hf_openai.py # needs: pip install openai
"""

import json
import os
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"


def load_dotenv():
    """Load .env from repo root."""
    if not ENV_FILE.exists():
        print(f"Warning: {ENV_FILE} not found")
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


def try_curl_style(token: str, model: str):
    """Same as curl POST to router.huggingface.co/v1/chat/completions."""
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
            return True, (content or "OK")[:80]
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}: {e.read().decode()[:200]}"
    except Exception as e:
        return False, str(e)


def try_openai_client(token: str, model: str):
    """OpenAI-compatible client with base_url=router.huggingface.co/v1."""
    try:
        from openai import OpenAI
    except ImportError:
        return False, "openai not installed (pip install openai)"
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
        msg = completion.choices[0].message
        return True, (getattr(msg, "content", None) or str(msg))[:80]
    except Exception as e:
        return False, str(e)


def main():
    load_dotenv()
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")

    print("Hugging Face token verification")
    print("=" * 50)
    print(f"  .env file: {ENV_FILE} ({'found' if ENV_FILE.exists() else 'NOT FOUND'})")
    print(f"  HF_TOKEN set: {'yes' if (token and token.strip()) else 'no'}")

    if not token or not token.strip():
        print()
        print("  Result: FAIL - No token set.")
        print("  Set HF_TOKEN in .env (repo root). Create a token at:")
        print("  https://huggingface.co/settings/tokens")
        print("  Permission: 'Make calls to the serverless Inference API'")
        return 1

    print(f"  Token length: {len(token)} chars (starts with {token[:6]}...)")

    model = os.getenv("HF_MODEL_ID", "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway").strip()
    suffix = os.getenv("HF_MODEL_SUFFIX", "").strip()
    if suffix and ":" not in model and not model.endswith(suffix):
        model = model + suffix
    print(f"  Model: {model}")
    print()

    # Optional: whoami (some tokens are inference-only and 401 here)
    try:
        req = urllib.request.Request(
            "https://huggingface.co/api/whoami",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read().decode()
            print("  Whoami: OK (token accepted by Hugging Face)")
            try:
                info = json.loads(data)
                print(f"  Logged in as: {info.get('name') or info.get('fullname') or info.get('email', '?')}")
            except Exception:
                pass
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("  Whoami: 401 (token may be inference-only; continuing to inference check)")
        else:
            print(f"  Whoami: HTTP {e.code}")
    except Exception as e:
        print(f"  Whoami: {e}")
    print()

    # 1) Curl-style (same as our backend: POST to router)
    print("  [1] Curl-style (router.huggingface.co/v1/chat/completions)...")
    ok1, msg1 = try_curl_style(token, model)
    if ok1:
        print("      OK -", msg1)
    else:
        print("      FAIL -", msg1)
    print()

    # 2) OpenAI client if available
    print("  [2] OpenAI-compatible client...")
    ok2, msg2 = try_openai_client(token, model)
    if ok2:
        print("      OK -", msg2)
    else:
        print("      FAIL -", msg2)
    print()

    if ok1 or ok2:
        print("  Result: Token works with inference API (same format as Wraith backend).")
        return 0
    print("  Result: FAIL - Both methods failed. Check token and model (e.g. Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
