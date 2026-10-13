"""
Verify API key auth: local backend and Fly.io.
Reads API_KEY or API_KEYS from .env, sends X-API-Key to a protected endpoint.
Run from repo root: python scripts/verify_api_key.py
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"
LOCAL_URL = "http://localhost:8000"
FLY_URL = "https://wraith-api.fly.dev"
TIMEOUT = 15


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


def get_key() -> str:
    load_dotenv()
    single = (os.getenv("API_KEY") or "").strip()
    if single:
        return single
    keys_env = (os.getenv("API_KEYS") or "").strip()
    if keys_env:
        first = keys_env.split(",")[0].strip()
        if first:
            return first
    return ""


def test_health(base_url: str) -> bool:
    try:
        req = urllib.request.Request(f"{base_url}/health", method="GET")
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status == 200
    except Exception:
        return False


def test_protected(base_url: str, api_key: str) -> tuple[bool, str]:
    """POST /analyze/ with minimal body. 401 = bad key; 400/422/200 = key accepted."""
    url = f"{base_url}/analyze/"
    body = json.dumps({"scenario": "x"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-API-Key": api_key,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return True, f"HTTP {resp.status} (key accepted)"
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "HTTP 401 (invalid key or key not configured on server)"
        # 400/422 = key accepted, request validation failed
        return True, f"HTTP {e.code} (key accepted, validation response)"
    except Exception as e:
        return False, str(e)[:120]


def main():
    key = get_key()
    if not key:
        print("No API_KEY or API_KEYS in .env. Add one and run again.")
        return 1

    print("API key verification (local + Fly.io)")
    print("=" * 50)
    print(f"  .env: {ENV_FILE} ({'found' if ENV_FILE.exists() else 'NOT FOUND'})")
    print(f"  Key: {key[:12]}... ({len(key)} chars)")
    print()

    local_ok = False
    fly_ok = False

    # Local
    print("  Local backend:", end=" ")
    if not test_health(LOCAL_URL):
        print("unreachable (is the server running on port 8000?)")
    else:
        ok, msg = test_protected(LOCAL_URL, key)
        print(msg if ok else msg)
        local_ok = ok

    # Fly.io
    print("  Fly.io (wraith-api.fly.dev):", end=" ")
    if not test_health(FLY_URL):
        print("unreachable (app down or network issue)")
    else:
        ok, msg = test_protected(FLY_URL, key)
        print(msg if ok else msg)
        fly_ok = ok

    print()
    if fly_ok and local_ok:
        print("  Result: API key works for both local and Fly.io.")
    elif fly_ok:
        print("  Result: API key works for Fly.io. (Local backend was not running.)")
    elif local_ok:
        print("  Result: API key works locally. (Fly.io failed or key not set there.)")
    else:
        print("  Result: One or both checks failed.")
        print("  Fly.io: set the same key with: fly secrets set API_KEYS=<key> -a wraith-api")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
