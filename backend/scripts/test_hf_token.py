"""
Test HF_TOKEN (or HUGGINGFACE_TOKEN) from .env. Exits 0 if valid, 1 if invalid/missing.
Does not print the token. Uses Hugging Face whoami API.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Load .env from project root (same as backend/src/api/main.py)
backend_dir = Path(__file__).resolve().parent.parent
project_root = backend_dir.parent
env_file = project_root / ".env"
if env_file.exists():
    try:
        from dotenv import load_dotenv
        load_dotenv(env_file)
    except ImportError:
        pass

token = (os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN") or "").strip()
if not token:
    print("HF_TOKEN and HUGGINGFACE_TOKEN are not set in .env")
    sys.exit(1)

# Test token via HF whoami (no inference cost)
import urllib.request
req = urllib.request.Request(
    "https://huggingface.co/api/whoami",
    headers={"Authorization": f"Bearer {token}"},
)
try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status == 200:
            body = resp.read().decode()
            # Optional: show username only (whoami returns {"type":"user","name":"..."})
            import json
            data = json.loads(body)
            name = data.get("name") or data.get("id") or "unknown"
            print(f"Token valid. User: {name}")
            sys.exit(0)
        print(f"Unexpected status: {resp.status}")
        sys.exit(1)
except urllib.error.HTTPError as e:
    if e.code == 401:
        print("Token invalid or expired (401 Unauthorized)")
    else:
        print(f"HTTP error: {e.code} {e.reason}")
    sys.exit(1)
except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
