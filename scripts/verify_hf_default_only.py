"""
Verify HF_TOKEN (default only) using all approaches described in HF docs:
1. Raw HTTP POST to OpenAI-compatible endpoint (router.huggingface.co)
2. OpenAI Python client with base_url + api_key
3. huggingface_hub InferenceClient (chat_completion with token)

No fallback token, no whoami. Run from repo root: python scripts/verify_hf_default_only.py
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"
ROUTER_URL = "https://router.huggingface.co/v1/chat/completions"
MESSAGES = [{"role": "user", "content": "Reply with one word: OK"}]
MAX_TOKENS = 10
TIMEOUT = 30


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
                if " # " in value:
                    value = value.split(" # ")[0].strip()
                os.environ.setdefault(key, value)


# --- Approach 1: Raw HTTP (OpenAI-compatible endpoint) ---
def test_raw_http(token: str, model: str) -> tuple[bool, str]:
    body = json.dumps({
        "model": model,
        "messages": MESSAGES,
        "stream": False,
        "max_tokens": MAX_TOKENS,
    }).encode("utf-8")
    req = urllib.request.Request(
        ROUTER_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = resp.read()
            data = json.loads(raw.decode()) if raw else {}
            choices = data.get("choices") or [{}]
            content = ((choices[0] or {}).get("message") or {}).get("content") or ""
            return True, (content or "OK")[:80]
    except urllib.error.HTTPError as e:
        body = (e.read() or b"").decode()[:200]
        return False, f"HTTP {e.code} {body}"
    except Exception as e:
        return False, str(e)


# --- Approach 2: OpenAI Python client ---
def test_openai_client(token: str, model: str) -> tuple[bool, str]:
    try:
        from openai import OpenAI
    except ImportError:
        return False, "openai package not installed (pip install openai)"

    try:
        client = OpenAI(
            base_url="https://router.huggingface.co/v1",
            api_key=token,
        )
        r = client.chat.completions.create(
            model=model,
            messages=MESSAGES,
            max_tokens=MAX_TOKENS,
        )
        content = (r.choices[0].message.content or "OK")[:80]
        return True, content
    except Exception as e:
        return False, str(e)[:200]


# --- Approach 3: huggingface_hub InferenceClient ---
def test_huggingface_hub(token: str, model: str) -> tuple[bool, str]:
    try:
        from huggingface_hub import InferenceClient
    except ImportError:
        return False, "huggingface_hub not installed (pip install huggingface_hub)"

    try:
        client = InferenceClient(token=token)
        out = client.chat_completion(
            messages=MESSAGES,
            model=model,
            max_tokens=MAX_TOKENS,
        )
        if getattr(out, "choices", None) and len(out.choices) > 0:
            msg = getattr(out.choices[0], "message", None) or getattr(out.choices[0], "message", None)
            content = (getattr(msg, "content", None) or "OK") if msg else "OK"
        else:
            content = str(out)[:80]
        return True, (content or "OK")[:80]
    except Exception as e:
        return False, str(e)[:200]


# --- Optional: InferenceClient with base_url (OpenAI-compatible endpoint) ---
def test_huggingface_hub_base_url(token: str, model: str) -> tuple[bool, str]:
    try:
        from huggingface_hub import InferenceClient
    except ImportError:
        return False, "huggingface_hub not installed"

    try:
        client = InferenceClient(
            model="https://router.huggingface.co/v1",
            token=token,
        )
        out = client.chat_completion(
            messages=MESSAGES,
            model=model,
            max_tokens=MAX_TOKENS,
        )
        if getattr(out, "choices", None) and len(out.choices) > 0:
            msg = getattr(out.choices[0], "message", None)
            content = (getattr(msg, "content", None) or "OK") if msg else "OK"
        else:
            content = str(out)[:80]
        return True, (content or "OK")[:80]
    except Exception as e:
        return False, str(e)[:200]


def main():
    load_dotenv()
    token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
    model = os.getenv("HF_MODEL_ID", "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway").strip()

    print("HF_TOKEN (default only) verification - all approaches")
    print("=" * 55)
    print(f"  .env: {ENV_FILE} ({'found' if ENV_FILE.exists() else 'NOT FOUND'})")
    print(f"  Model: {model}")
    print(f"  HF_TOKEN set: yes ({len(token)} chars)" if token else "  HF_TOKEN set: no")
    print()

    if not token:
        print("  HF_TOKEN is not set. Set it in .env and run again.")
        return 1

    results = []

    ok, msg = test_raw_http(token, model)
    results.append(("1. Raw HTTP (router.huggingface.co/v1/chat/completions)", ok, msg))
    print(f"  1. Raw HTTP: {'OK - ' + msg if ok else 'FAIL - ' + msg}")

    ok, msg = test_openai_client(token, model)
    results.append(("2. OpenAI client (base_url=router.huggingface.co/v1)", ok, msg))
    print(f"  2. OpenAI client: {'OK - ' + msg if ok else 'FAIL - ' + msg}")

    ok, msg = test_huggingface_hub(token, model)
    results.append(("3. huggingface_hub InferenceClient(token=...)", ok, msg))
    print(f"  3. huggingface_hub InferenceClient: {'OK - ' + msg if ok else 'FAIL - ' + msg}")

    ok, msg = test_huggingface_hub_base_url(token, model)
    results.append(("4. huggingface_hub InferenceClient(base URL + model)", ok, msg))
    print(f"  4. huggingface_hub (base URL): {'OK - ' + msg if ok else 'FAIL - ' + msg}")

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"  Result: {passed}/{len(results)} approaches succeeded.")
    if passed == 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
