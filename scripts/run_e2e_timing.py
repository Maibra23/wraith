"""
Run live E2E timing test against the analysis API.

Measures wall-clock and server-reported processing time for analyze requests.
Use to validate inference times in GPU vs CPU modes.

Prerequisites:
  - Backend running (e.g. python run_backend.py)
  - For GPU: default WRAITH_GPU_LAYERS=-1
  - For CPU: set WRAITH_GPU_LAYERS=0 before starting backend

Usage:
  python scripts/run_e2e_timing.py
  BASE_URL=http://localhost:8000 python scripts/run_e2e_timing.py
"""

import json
import os
import sys
import time
import urllib.request
import urllib.error

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
TIMEOUT_ANALYZE = 180
MATRIX_SCENARIO = (
    "Two coffee shops A and B choose prices simultaneously. "
    "Each can Keep Price High or Cut Price. "
    "If both keep high: A gets 5, B gets 5. "
    "If A cuts and B keeps high: A gets 8, B gets 1. "
    "If A keeps high and B cuts: A gets 1, B gets 8. "
    "If both cut: A gets 2, B gets 2."
)
BARGAINING_SCENARIO = (
    "I am negotiating salary with my employer. They offered 55k. "
    "I have another offer at 50k. If they walk away they lose about 5k. "
    "We need to bargain over the surplus."
)


def _get(url, timeout=10):
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.getcode(), json.loads(resp.read().decode())


def _post(url, body, timeout=TIMEOUT_ANALYZE):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.getcode(), json.loads(resp.read().decode())


def main():
    print(f"E2E timing test – BASE_URL={BASE_URL}\n")

    # Health: infer GPU vs CPU from n_gpu_layers
    try:
        code, data = _get(f"{BASE_URL}/health")
        llm = data.get("llm", {})
        loaded = llm.get("loaded", False)
        model = llm.get("active_model", "unknown")
        config = llm.get("config", {})
        n_gpu = config.get("n_gpu_layers", "?")
        mode = "CPU" if n_gpu == 0 else "GPU"
        print(f"Health: status={data.get('status')}, LLM loaded={loaded}, active_model={model}, mode={mode} (n_gpu_layers={n_gpu})")
        if not loaded:
            print("WARNING: LLM not loaded. Start backend with a valid model (e.g. WRAITH_MODEL_DIR).")
    except urllib.error.URLError as e:
        print(f"Health check failed: {e}")
        sys.exit(1)

    # Matrix game analyze
    print("\n--- Matrix game (POST /analyze/) ---")
    start = time.perf_counter()
    try:
        code, body = _post(f"{BASE_URL}/analyze/", {"scenario": MATRIX_SCENARIO})
        wall_ms = (time.perf_counter() - start) * 1000
        if code != 200:
            print(f"Analyze failed: {code} – {str(body)[:200]}")
        else:
            server_ms = body.get("metadata", {}).get("processing_time_ms")
            print(f"Wall-clock: {wall_ms:.0f} ms")
            print(f"Server processing_time_ms: {server_ms}")
            print(f"Classification: {body.get('classification', {}).get('primary_classification')}")
    except urllib.error.URLError as e:
        print(f"Request failed: {e}")

    # Bargaining game analyze
    print("\n--- Bargaining game (POST /analyze/) ---")
    start = time.perf_counter()
    try:
        code, body = _post(f"{BASE_URL}/analyze/", {"scenario": BARGAINING_SCENARIO})
        wall_ms = (time.perf_counter() - start) * 1000
        if code != 200:
            print(f"Analyze failed: {code} – {str(body)[:200]}")
        else:
            server_ms = body.get("metadata", {}).get("processing_time_ms")
            print(f"Wall-clock: {wall_ms:.0f} ms")
            print(f"Server processing_time_ms: {server_ms}")
            print(f"Classification: {body.get('classification', {}).get('primary_classification')}")
    except urllib.error.URLError as e:
        print(f"Request failed: {e}")

    print("\nDone. Check backend logs for per-step duration_ms (parse, solve, explain, assumptions).")


if __name__ == "__main__":
    main()
