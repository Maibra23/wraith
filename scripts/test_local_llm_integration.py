#!/usr/bin/env python
"""
Test script for local LLM integration with the hybrid solver system.

This script tests the LLM solver and payoff extractor using your local
Qwen3 model before switching to HuggingFace serverless.

Usage:
    python scripts/test_local_llm_integration.py

Environment Variables (optional):
    WRAITH_MODEL_DIR: Path to model directory (default: C:\\wraith-llm\\models)
    WRAITH_GPU_LAYERS: GPU layers to use (-1 = all, 0 = CPU only)
    WRAITH_INFERENCE_TIMEOUT: Max seconds per LLM call (default 300). Increase on CPU
        or for cooperative/Shapley tests (e.g. 600).
"""

import asyncio
import json
import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from backend.src.llm.config import get_config, LocalLLMConfig
from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.solvers.llm_solver import LLMSolver, SUPPORTED_TYPES
from backend.src.llm.payoff_extractor import LLMPayoffExtractor
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player


def print_header(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(success: bool, message: str):
    status = "[PASS]" if success else "[FAIL]"
    print(f"  {status} {message}")


async def test_provider_initialization():
    """Test that the local LLM provider initializes correctly."""
    print_header("1. Provider Initialization")

    config = get_config()
    print(f"  Model Directory: {config.model_dir}")
    print(f"  Primary Model: {config.primary_model}")
    print(f"  GPU Layers: {config.n_gpu_layers}")

    provider = LocalLLMProvider(config)

    t0 = time.perf_counter()
    success = await provider.initialize()
    elapsed = time.perf_counter() - t0

    print_result(success, f"Model loaded in {elapsed:.1f}s")

    if success:
        status = provider.get_status()
        print(f"  Active Model: {status['active_model']}")

    return provider if success else None


async def test_basic_completion(provider: LocalLLMProvider):
    """Test basic text completion."""
    print_header("2. Basic Completion")

    t0 = time.perf_counter()
    try:
        result = await provider.complete(
            prompt="What is 2 + 2? Answer with just the number.",
            temperature=0.1,
            max_tokens=10,
        )
        elapsed = time.perf_counter() - t0
        print_result(True, f"Completion in {elapsed:.1f}s: '{result.strip()}'")
        return True
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def test_json_completion(provider: LocalLLMProvider):
    """Test JSON completion (critical for LLM solver)."""
    print_header("3. JSON Completion")

    schema = {
        "type": "object",
        "properties": {
            "answer": {"type": "number"},
            "explanation": {"type": "string"},
        },
        "required": ["answer", "explanation"],
    }

    t0 = time.perf_counter()
    try:
        result = await provider.complete_json(
            prompt="Calculate 15 + 27. Return the answer and a brief explanation.",
            schema=schema,
            temperature=0.1,
        )
        elapsed = time.perf_counter() - t0
        print_result(True, f"JSON response in {elapsed:.1f}s")
        print(f"  Answer: {result.get('answer')}")
        print(f"  Explanation: {result.get('explanation', 'N/A')[:50]}...")
        return True
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def test_llm_solver_bargaining(provider: LocalLLMProvider):
    """Test LLM solver with a Nash bargaining scenario."""
    print_header("4. LLM Solver - Nash Bargaining")

    solver = LLMSolver(provider)
    ctx = GameContext(
        raw_scenario="An employee is negotiating salary. Current job pays $50,000. "
                     "New offer could be up to $100,000. Employer's alternative is hiring "
                     "someone else at market rate.",
        players=[
            Player(id="player_1", label="Employee"),
            Player(id="player_2", label="Employer"),
        ],
        actions={"player_1": ["Accept", "Reject"], "player_2": ["Offer High", "Offer Low"]},
        payoffs=[],
        timing="sequential",
        information="complete",
        outside_options={"player_1": 50000, "player_2": 0},
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    t0 = time.perf_counter()
    try:
        result = await solver.solve(ctx, GameType.NASH_BARGAINING)
        elapsed = time.perf_counter() - t0

        print_result(result.success, f"Solved in {elapsed:.1f}s")
        if result.bargaining_solution:
            bs = result.bargaining_solution
            print(f"  Split: {bs.equilibrium_split}")
            print(f"  BATNAs: {bs.reservation_values}")
            print(f"  Deal Reached: {bs.deal_reached}")
        return result.success
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def test_llm_solver_stackelberg(provider: LocalLLMProvider):
    """Test LLM solver with a Stackelberg game."""
    print_header("5. LLM Solver - Stackelberg")

    solver = LLMSolver(provider)
    ctx = GameContext(
        raw_scenario="Firm A (leader) sets price first, then Firm B (follower) responds. "
                     "Both can choose High ($10) or Low ($5) price.",
        players=[
            Player(id="player_1", label="Firm A (Leader)"),
            Player(id="player_2", label="Firm B (Follower)"),
        ],
        actions={"player_1": ["High", "Low"], "player_2": ["High", "Low"]},
        payoffs=[],
        timing="sequential",
        information="complete",
        outside_options=None,
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    t0 = time.perf_counter()
    try:
        result = await solver.solve(ctx, GameType.STACKELBERG)
        elapsed = time.perf_counter() - t0

        print_result(result.success, f"Solved in {elapsed:.1f}s")
        if result.equilibrium:
            eq = result.equilibrium
            print(f"  Strategies: {eq.strategies}")
            print(f"  Payoffs: {eq.payoffs}")
            print(f"  Equilibrium Type: {eq.equilibrium_type}")
        return result.success
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def test_llm_solver_cooperative(provider: LocalLLMProvider):
    """Test LLM solver with a cooperative (Shapley) game."""
    print_header("6. LLM Solver - Coalition/Shapley")

    solver = LLMSolver(provider)
    ctx = GameContext(
        raw_scenario="Three towns (A, B, C) can share a water treatment facility. "
                     "Town A alone: $50M, Town B alone: $30M, Town C alone: $20M. "
                     "A+B together: $60M, A+C together: $55M, B+C together: $40M. "
                     "All three together: $70M.",
        players=[
            Player(id="player_1", label="Town A"),
            Player(id="player_2", label="Town B"),
            Player(id="player_3", label="Town C"),
        ],
        actions={},
        payoffs=[],
        timing="simultaneous",
        information="complete",
        outside_options=None,
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    t0 = time.perf_counter()
    try:
        result = await solver.solve(ctx, GameType.COALITION_GAME)
        elapsed = time.perf_counter() - t0

        print_result(result.success, f"Solved in {elapsed:.1f}s")
        if result.equilibrium:
            eq = result.equilibrium
            print(f"  Shapley Values: {eq.payoffs}")
        return result.success
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def test_payoff_extractor(provider: LocalLLMProvider):
    """Test LLM payoff extractor for visualization."""
    print_header("7. Payoff Extractor - Game Tree")

    extractor = LLMPayoffExtractor(provider)
    ctx = GameContext(
        raw_scenario="Entry deterrence: Entrant decides to Enter or Stay Out. "
                     "If Enter, Incumbent decides to Fight or Accommodate.",
        players=[
            Player(id="player_1", label="Entrant"),
            Player(id="player_2", label="Incumbent"),
        ],
        actions={"player_1": ["Enter", "Stay Out"], "player_2": ["Fight", "Accommodate"]},
        payoffs=[],
        timing="sequential",
        information="complete",
        outside_options=None,
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    t0 = time.perf_counter()
    try:
        result = await extractor.extract_payoffs(ctx, GameType.ENTRY_DETERRENCE)
        elapsed = time.perf_counter() - t0

        success = result is not None and result.get("format") == "GAME_TREE"
        print_result(success, f"Extracted in {elapsed:.1f}s")
        if result:
            print(f"  Format: {result.get('format')}")
            data = result.get("data", {})
            print(f"  Nodes: {len(data.get('nodes', []))}")
            print(f"  Edges: {len(data.get('edges', []))}")
        return success
    except Exception as e:
        print_result(False, f"Error: {e}")
        return False


async def main():
    print("\n" + "="*60)
    print("  LOCAL LLM INTEGRATION TEST")
    print("  Testing Qwen3 with LLM Solver & Payoff Extractor")
    print("="*60)

    results = {}

    # Initialize provider
    provider = await test_provider_initialization()
    if not provider:
        print("\n[FATAL] Provider failed to initialize. Exiting.")
        return 1

    # Run tests
    results["basic_completion"] = await test_basic_completion(provider)
    results["json_completion"] = await test_json_completion(provider)
    results["bargaining"] = await test_llm_solver_bargaining(provider)
    results["stackelberg"] = await test_llm_solver_stackelberg(provider)
    results["cooperative"] = await test_llm_solver_cooperative(provider)
    results["payoff_extractor"] = await test_payoff_extractor(provider)

    # Summary
    print_header("SUMMARY")
    passed = sum(1 for v in results.values() if v)
    total = len(results)

    for name, success in results.items():
        print_result(success, name)

    print(f"\n  Total: {passed}/{total} tests passed")

    if passed == total:
        print("\n  [SUCCESS] All tests passed! Local LLM is ready.")
        print("  You can now run: python -m pytest backend/tests/ -v")
    else:
        print("\n  [WARNING] Some tests failed. Check output above.")

    # Cleanup
    await provider.close()

    return 0 if passed == total else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
