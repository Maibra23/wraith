"""
Verify both HF_TOKEN (primary) and HF_TOKEN_FALLBACK from .env.
Uses the same inference API call as the Wraith backend.
Run from repo root: python scripts/verify_hf_both_tokens.py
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


def whoami_token(token: str) -> tuple[bool, str]:
    """Call HF whoami API. Returns (success, message)."""
    try:
        req = urllib.request.Request(
            "https://huggingface.co/api/whoami",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            name = (data.get("name") or data.get("id") or "?")
            return True, name
    except urllib.error.HTTPError as e:
        body = (e.read() or b"").decode()[:150]
        return False, f"HTTP {e.code} {body}"
    except Exception as e:
        return False, str(e)


def test_token(label: str, token: str, model: str, run_whoami: bool = True) -> bool:
    """Test one token via inference API. Same code path for primary and fallback."""
    if not token or not token.strip():
        print(f"  {label}: (not set)")
        return False
    if run_whoami:
        ok_w, msg = whoami_token(token)
        print(f"  {label} whoami: {'OK (' + msg + ')' if ok_w else msg}")
    url = "https://router.huggingface.co/v1/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": "Reply with one word: OK"}],
        "stream": False,
        "max_tokens": 10,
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
            raw = resp.read()
            data = json.loads(raw.decode()) if raw else {}
            choices = data.get("choices") or [{}]
            first = (choices[0] or {}) if choices else {}
            content = (first.get("message") or {}).get("content") or ""
            print(f"  {label}: OK - {(content or 'OK')[:60]}")
            return True
    except urllib.error.HTTPError as e:
        body = (e.read() or b"").decode()[:200]
        print(f"  {label}: FAIL - HTTP {e.code} {body}")
        return False
    except Exception as e:
        import traceback
        print(f"  {label}: FAIL - {e}")
        if os.getenv("HF_VERBOSE"):
            traceback.print_exc()
        return False


def main():
    load_dotenv()
    primary = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
    fallback = (os.getenv("HF_TOKEN_FALLBACK") or "").strip()
    model = os.getenv("HF_MODEL_ID", "Qwen/Qwen3-235B-A22B-Instruct-2507:scaleway").strip()

    print("Hugging Face token verification (primary + fallback)")
    print("=" * 55)
    print(f"  .env: {ENV_FILE} ({'found' if ENV_FILE.exists() else 'NOT FOUND'})")
    print(f"  Model: {model}")
    print(f"  Primary set: yes ({len(primary)} chars)" if primary else "  Primary set: no")
    print(f"  Fallback set: yes ({len(fallback)} chars)" if fallback else "  Fallback set: no")
    print()

    ok_primary = test_token("HF_TOKEN (primary)", primary, model) if primary else False
    if not primary:
        print("  HF_TOKEN (primary): (not set)")
    ok_fallback = test_token("HF_TOKEN_FALLBACK", fallback, model) if fallback else False
    if not fallback:
        print("  HF_TOKEN_FALLBACK: (not set)")

    print()
    if ok_primary:
        print("  Result: Primary token works.")
    if ok_fallback:
        print("  Result: Fallback token works.")
    if not ok_primary and not ok_fallback:
        print("  Result: Both tokens failed. Check tokens and model.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
