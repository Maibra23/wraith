"""
Benchmark the two LLM models (8B Q8 vs 4B F16) for speed and result quality.

Runs the same scenarios with each model and reports:
- Load time
- Per-scenario analysis time and success
- Average response time
- Recommendation for which to use as primary

Usage (from project root):

  Compare both models (runs each in a separate process, then prints comparison):
    python -m backend.scripts.benchmark_llm_models

  Run only the current primary model (from .env):
    python -m backend.scripts.benchmark_llm_models --current-only
"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# Project root on path when run as script
if __name__ == "__main__" and "__file__" in dir():
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

# Fixed scenarios: short, medium, and one that may trigger disambiguation
BENCH_SCENARIOS = [
    (
        "short",
        "Two firms set prices simultaneously. High-high: 5 each. High-low: 8 and 2. Low-high: 2 and 8. Low-low: 4 each.",
    ),
    (
        "medium",
        "I negotiate salary with my employer. My BATNA is 50k. Their BATNA is 0 (cost 5k to walk). Total surplus 70k. We split the surplus.",
    ),
    (
        "disambiguate",
        "Two players choose Cooperate or Defect. Both cooperate: 3 each. One defects: defector 5, other 0. Both defect: 1 each. Single round.",
    ),
]


async def run_benchmark_for_model(model_name: str) -> dict:
    """Run the full analyzer on BENCH_SCENARIOS with the given model. Returns dict with load_time, times, success, errors."""
    from backend.src.llm.config import LocalLLMConfig
    from backend.src.llm.local_provider import LocalLLMProvider
    from backend.src.llm.service import LLMService
    from backend.src.core.analyzer import Analyzer
    from backend.src.solvers.factory import SolverFactory
    from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier

    model_dir = Path(os.getenv("WRAITH_MODEL_DIR", r"C:\wraith-llm\models"))
    config = LocalLLMConfig(
        model_dir=model_dir,
        primary_model=model_name,
        fallback_model=model_name,  # Only load this model
    )
    valid, msg = config.validate()
    if not valid:
        return {"error": msg, "load_time_s": None, "scenarios": [], "success_count": 0}

    provider = LocalLLMProvider(config=config)
    load_start = time.perf_counter()
    if not await provider.initialize():
        await provider.close()
        return {"error": "Failed to load model", "load_time_s": time.perf_counter() - load_start, "scenarios": [], "success_count": 0}
    load_time_s = time.perf_counter() - load_start

    analyzer = Analyzer(
        llm_service=LLMService(provider),
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
    )

    results = []
    success_count = 0
    for label, scenario in BENCH_SCENARIOS:
        t0 = time.perf_counter()
        try:
            result = await analyzer.analyze(scenario)
            elapsed = time.perf_counter() - t0
            success = result.success
            if success:
                success_count += 1
            classification = (
                result.classification.primary_classification if result.classification else "none"
            )
            results.append({
                "label": label,
                "time_s": round(elapsed, 2),
                "success": success,
                "classification": classification,
            })
        except Exception as e:
            elapsed = time.perf_counter() - t0
            results.append({
                "label": label,
                "time_s": round(elapsed, 2),
                "success": False,
                "classification": "error",
                "error": str(e)[:200],
            })

    await provider.close()

    times = [r["time_s"] for r in results]
    avg_s = sum(times) / len(times) if times else 0
    return {
        "model": model_name,
        "load_time_s": round(load_time_s, 2),
        "scenarios": results,
        "success_count": success_count,
        "total_scenarios": len(BENCH_SCENARIOS),
        "avg_time_s": round(avg_s, 2),
        "total_time_s": round(sum(times), 2),
    }


def _run_one_model_in_subprocess(model_name: str, result_file: Path) -> dict:
    """Run benchmark in a subprocess with only this model as primary (and fallback so only one loads)."""
    env = os.environ.copy()
    env["WRAITH_PRIMARY_MODEL"] = model_name
    env["WRAITH_FALLBACK_MODEL"] = model_name
    env["BENCHMARK_RESULT_FILE"] = str(result_file)
    cmd = [sys.executable, "-m", "backend.scripts.benchmark_llm_models", "--single", model_name]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=600,
            cwd=Path(__file__).resolve().parents[2],
            env=env,
        )
        if result_file.exists():
            try:
                with open(result_file) as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        if result.returncode != 0:
            return {"error": (result.stderr or result.stdout or "Non-zero exit")[:300], "model": model_name}
        return {"error": "No result file", "model": model_name}
    except subprocess.TimeoutExpired:
        return {"error": "Timeout (600s)", "model": model_name}
    except Exception as e:
        return {"error": str(e), "model": model_name}
    finally:
        if result_file.exists():
            try:
                result_file.unlink()
            except OSError:
                pass


def main_compare() -> int:
    """Run both models in subprocesses and print comparison."""
    models = ["Qwen3-8B-Q8_0.gguf", "Qwen3-4B-Instruct-2507-F16.gguf"]
    print("=" * 60)
    print("  LLM model benchmark: 8B Q8 vs 4B F16")
    print("  Same 3 scenarios per model (separate process each)")
    print("=" * 60)

    results = {}
    for model in models:
        short_name = "8B-Q8" if "8B" in model else "4B-F16"
        print(f"\nRunning {short_name} ({model})...")
        fd, path = tempfile.mkstemp(suffix=".benchmark.json")
        os.close(fd)
        try:
            data = _run_one_model_in_subprocess(model, Path(path))
        finally:
            if Path(path).exists():
                try:
                    Path(path).unlink()
                except OSError:
                    pass
        results[short_name] = data
        if "error" in data and len(data) <= 2:
            print(f"  FAILED: {data.get('error', 'unknown')}")
        else:
            print(f"  Load: {data.get('load_time_s')}s | Avg scenario: {data.get('avg_time_s')}s | Success: {data.get('success_count')}/{data.get('total_scenarios')}")

    print("\n" + "=" * 60)
    print("  Comparison")
    print("=" * 60)

    a = results.get("8B-Q8", {})
    b = results.get("4B-F16", {})

    a_ok = "avg_time_s" in a
    b_ok = "avg_time_s" in b

    if not a_ok and not b_ok:
        print("Both runs failed. Check model paths and VRAM.")
        return 1
    if not a_ok:
        print("Recommendation: Use 4B-F16 (8B failed).")
        return 0
    if not b_ok:
        print("Recommendation: Use 8B-Q8 (4B failed).")
        return 0

    a_avg = a.get("avg_time_s") or 999
    b_avg = b.get("avg_time_s") or 999
    a_success = a.get("success_count", 0)
    b_success = b.get("success_count", 0)

    faster = "8B-Q8" if a_avg < b_avg else "4B-F16"
    faster_time = min(a_avg, b_avg)
    slower_time = max(a_avg, b_avg)
    diff = abs(a_avg - b_avg)

    print(f"  8B-Q8:  load {a.get('load_time_s')}s  avg scenario {a_avg}s  success {a_success}/3")
    print(f"  4B-F16: load {b.get('load_time_s')}s  avg scenario {b_avg}s  success {b_success}/3")
    print(f"\n  Faster: {faster} (avg {faster_time}s vs {slower_time}s, ~{diff:.1f}s difference)")
    if a_success != b_success:
        better_success = "8B-Q8" if a_success >= b_success else "4B-F16"
        print(f"  Better success rate: {better_success} ({max(a_success, b_success)}/3)")
    print("\n  Recommendation: Use the faster model as primary for best UX.")
    print("  If 8B-Q8 is only slightly slower but has better quality, you may prefer it as primary.")
    return 0


async def main_single(model_name: str) -> int:
    """Run benchmark for one model (used by subprocess when comparing)."""
    data = await run_benchmark_for_model(model_name)
    data["model"] = model_name
    result_file = os.environ.get("BENCHMARK_RESULT_FILE")
    if result_file:
        try:
            with open(result_file, "w") as f:
                json.dump(data, f)
        except OSError:
            print("BENCHMARK_JSON:", json.dumps(data), flush=True)
    else:
        print("BENCHMARK_JSON:", json.dumps(data), flush=True)
    return 0 if data.get("success_count", 0) == len(BENCH_SCENARIOS) and "error" not in data else 1


async def main_current_only() -> int:
    """Run benchmark for current primary model from env."""
    from backend.src.llm.config import LocalLLMConfig
    config = LocalLLMConfig.from_env()
    model_name = config.primary_model
    print("=" * 60)
    print(f"  Benchmark: {model_name} (current primary)")
    print("=" * 60)
    data = await run_benchmark_for_model(model_name)
    if "error" in data and data.get("scenarios") is None:
        print(f"Error: {data['error']}")
        return 1
    print(f"Load time: {data.get('load_time_s')}s")
    for r in data.get("scenarios", []):
        print(f"  {r['label']}: {r['time_s']}s  success={r['success']}  classification={r.get('classification', '')}")
    print(f"Avg: {data.get('avg_time_s')}s  Success: {data.get('success_count')}/{data.get('total_scenarios')}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--single" and len(sys.argv) > 2:
        sys.exit(asyncio.run(main_single(sys.argv[2])))
    if len(sys.argv) > 1 and sys.argv[1] == "--current-only":
        sys.exit(asyncio.run(main_current_only()))
    sys.exit(main_compare())
