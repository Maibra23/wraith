"""
Generate 3 random API keys (cryptographically secure).
Use these for WRAITH_API_KEY or similar. Pick one and put it in .env.
Run: python scripts/generate_api_keys.py
"""
import secrets
import sys
from pathlib import Path

LENGTH = 32  # bytes -> 64 hex chars
REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_FILE = REPO_ROOT / "api_keys_generated.txt"


def main():
    keys = [secrets.token_hex(LENGTH) for _ in range(3)]
    lines = [
        "Generated 3 API keys (pick one for .env):",
        "",
        *[f"  {i}. {k}" for i, k in enumerate(keys, 1)],
        "",
        "Example .env line: WRAITH_API_KEY=<paste one key above>",
    ]
    text = "\n".join(lines)
    print(text)
    sys.stdout.flush()
    OUT_FILE.write_text(text, encoding="utf-8")
    print(f"\nKeys also written to: {OUT_FILE}")


if __name__ == "__main__":
    main()
