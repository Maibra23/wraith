"""
Verify Hugging Face token (HF_TOKEN) for the Wraith backend.

Loads .env from repo root (same as the API), then:
1. Checks HF_TOKEN or HUGGINGFACE_TOKEN is set
2. Validates token with HF whoami API
3. Optionally tests Inference API (serverless) access

Run from repo root: python scripts/verify_hf_token.py
"""

import os
import sys
from pathlib import Path

# Repo root: parent of scripts/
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


def main():
    load_dotenv()
    token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")

    print("Hugging Face token verification")
    print("=" * 50)
    print(f"  .env file: {ENV_FILE} ({'found' if ENV_FILE.exists() else 'NOT FOUND'})")
    print(f"  HF_TOKEN set: {'yes' if os.getenv('HF_TOKEN') else 'no'}")
    print(f"  HUGGINGFACE_TOKEN set: {'yes' if os.getenv('HUGGINGFACE_TOKEN') else 'no'}")

    if not token or not token.strip():
        print()
        print("  Result: FAIL - No token set.")
        print("  Set HF_TOKEN in .env (repo root). Create a token at:")
        print("  https://huggingface.co/settings/tokens/new")
        print("  Required permission: 'Make calls to the serverless Inference API'")
        return 1

    print(f"  Token length: {len(token)} chars (starts with {token[:6]}...)")

    # 1) Whoami - validates token is accepted by HF at all
    try:
        import urllib.request
        req = urllib.request.Request(
            "https://huggingface.co/api/whoami",
            headers={"Authorization": f"Bearer {token}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read().decode()
            print()
            print("  Whoami: OK (token accepted by Hugging Face)")
            if "name" in data or "email" in data:
                import json
                info = json.loads(data)
                print(f"  Logged in as: {info.get('name') or info.get('fullname') or info.get('email', '?')}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print()
            print("  Whoami: FAIL - 401 Unauthorized.")
            print("  The token is invalid, expired, or revoked.")
            print("  Create a new token at: https://huggingface.co/settings/tokens")
            return 1
        print()
        print(f"  Whoami: FAIL - HTTP {e.code}")
        return 1
    except Exception as e:
        print()
        print(f"  Whoami: FAIL - {e}")
        return 1

    # 2) Inference API - required for Wraith analyze
    print()
    print("  Testing Inference API (serverless)...")
    try:
        import json
        import urllib.request
        body = json.dumps({
            "model": "Qwen/Qwen2.5-7B-Instruct",
            "messages": [{"role": "user", "content": "Say OK"}],
            "max_tokens": 5,
        }).encode()
        req = urllib.request.Request(
            "https://router.huggingface.co/v1/chat/completions",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            print("  Inference API: OK (token has serverless inference permission)")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("  Inference API: FAIL - 401 Unauthorized.")
            print("  Token may lack 'Make calls to the serverless Inference API' permission.")
            print("  Create a fine-grained token with that permission:")
            print("  https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained")
            return 1
        if e.code == 403:
            print("  Inference API: FAIL - 403 Forbidden (missing inference permission).")
            print("  Add permission: 'Make calls to the serverless Inference API'")
            return 1
        print(f"  Inference API: FAIL - HTTP {e.code}")
        try:
            err_body = e.read().decode()
            if err_body:
                print(f"  Response: {err_body[:200]}")
        except Exception:
            pass
        return 1
    except Exception as e:
        print(f"  Inference API: FAIL - {e}")
        return 1

    print()
    print("  Result: Token is valid and has Inference API access.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
