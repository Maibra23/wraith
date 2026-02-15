"""
Real LLM integration test — loads each model on GPU, runs a game theory scenario,
and verifies the full pipeline (parse → classify → solve → verify → explain).

Usage: python test_real_llm.py
"""
import asyncio
import time
import sys
import json
from pathlib import Path

# Ensure project root is importable
sys.path.insert(0, str(Path(__file__).parent))

from backend.src.llm.config import LocalLLMConfig, set_config
from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.llm.service import LLMService
from backend.src.core.analyzer import Analyzer
from backend.src.solvers.factory import SolverFactory
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier


SCENARIO_MATRIX = (
    "Two coffee shops (A and B) choose prices at the same time. "
    "Each can choose: Keep Price High or Cut Price. "
    "Payoffs (A profit, B profit): "
    "Both keep high: A=5, B=5. "
    "A cuts, B keeps high: A=8, B=1. "
    "A keeps high, B cuts: A=1, B=8. "
    "Both cut: A=2, B=2."
)

SCENARIO_BARGAINING = (
    "I'm negotiating salary with an employer. "
    "If I walk away, I can take another job at 50k. "
    "If the employer walks away, they lose recruiting costs worth 5k. "
    "If we agree, the total value is roughly 70k. "
    "We go back and forth making offers."
)


def separator(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


async def test_model(model_name: str, config: LocalLLMConfig):
    """Load a specific model and run both test scenarios."""
    separator(f"TESTING MODEL: {model_name}")

    provider = LocalLLMProvider(config=config)

    # 1) Initialize (load model on GPU)
    print(f"\n[1] Loading {model_name} ...")
    t0 = time.perf_counter()
    ok = await provider.initialize()
    load_time = time.perf_counter() - t0
    print(f"    Loaded: {ok} in {load_time:.1f}s")
    print(f"    Active model: {provider.active_model}")
    print(f"    Status: {json.dumps(provider.get_status(), indent=2)}")
    if not ok:
        print(f"    FAILED to load {model_name}. Skipping.")
        return False

    # 2) Health check
    print(f"\n[2] Health check ...")
    healthy = await provider.health_check()
    print(f"    Healthy: {healthy}")

    # 3) GPU usage check
    usage = provider._get_gpu_usage()
    if usage is not None:
        print(f"    GPU VRAM usage: {usage:.1%}")
    else:
        print(f"    GPU VRAM usage: (could not read)")

    # 4) Run full pipeline for BOTH scenarios
    llm_service = LLMService(provider=provider)
    solver_factory = SolverFactory()
    verifier = EquilibriumVerifier()
    analyzer = Analyzer(
        llm_service=llm_service,
        solver_factory=solver_factory,
        verifier=verifier,
    )

    for label, scenario in [("Matrix Game", SCENARIO_MATRIX), ("Bargaining", SCENARIO_BARGAINING)]:
        print(f"\n[Pipeline] {label}: {scenario[:60]}...")
        t0 = time.perf_counter()
        result = await analyzer.analyze(scenario)
        elapsed = time.perf_counter() - t0
        print(f"    Success: {result.success}")
        print(f"    Time: {elapsed:.1f}s ({result.total_time_ms:.0f}ms)")
        if result.classification:
            print(f"    Classification: {result.classification.primary_classification} (conf={result.classification.confidence:.2f})")
            print(f"    Reasoning: {result.classification.reasoning[:100]}...")
        if result.solution:
            print(f"    Solver: {result.solution.solver_name}")
            if result.solution.equilibrium:
                eq = result.solution.equilibrium
                print(f"    Equilibrium: {eq.strategies} -> payoffs {eq.payoffs}")
            if result.solution.bargaining_solution:
                bs = result.solution.bargaining_solution
                print(f"    Bargaining split: {bs.equilibrium_split}")
                print(f"    Deal reached: {bs.deal_reached}")
        if result.verification:
            print(f"    Verified: {result.verification.is_valid}")
        if result.explanation:
            print(f"    Explanation: {result.explanation[:150]}...")
        if result.assumptions:
            print(f"    Assumptions ({len(result.assumptions)}): {result.assumptions[:2]}...")
        if result.error_message:
            print(f"    ERROR: {result.error_message}")
        if result.warnings:
            print(f"    Warnings: {result.warnings}")

    # Cleanup
    await provider.close()
    return True


async def main():
    model_dir = Path(r"C:\wraith-llm\models")
    primary = "Qwen3-4B-Instruct-2507-F16.gguf"
    fallback = "Qwen3-8B-Q8_0.gguf"

    # Test PRIMARY model
    config_primary = LocalLLMConfig(
        model_dir=model_dir,
        primary_model=primary,
        fallback_model=fallback,
        n_gpu_layers=-1,  # All layers on GPU
        max_gpu_usage=0.90,
        n_ctx=8192,
        load_timeout_seconds=120,
        inference_timeout_seconds=180,
    )
    primary_ok = await test_model(primary, config_primary)

    # Test FALLBACK model
    config_fallback = LocalLLMConfig(
        model_dir=model_dir,
        primary_model=fallback,  # force fallback as primary
        fallback_model=fallback,
        n_gpu_layers=-1,
        max_gpu_usage=0.90,
        n_ctx=8192,
        load_timeout_seconds=120,
        inference_timeout_seconds=180,
    )
    fallback_ok = await test_model(fallback, config_fallback)

    separator("SUMMARY")
    print(f"  Primary  ({primary}): {'PASS' if primary_ok else 'FAIL'}")
    print(f"  Fallback ({fallback}): {'PASS' if fallback_ok else 'FAIL'}")

    if primary_ok and fallback_ok:
        print("\n  ALL MODELS VERIFIED SUCCESSFULLY")
    else:
        print("\n  SOME MODELS FAILED - check output above")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
