"""
Test all game-type categories against the real LLM.

Runs one scenario per solver category: Matrix, Bargaining, Zero-sum,
Sequential, Cooperative, Auction. Observes classification, solution, and
overall success.

Usage (from project root): python -m backend.scripts.test_all_game_types_llm
Or: cd backend && python scripts/test_all_game_types_llm.py (with PYTHONPATH=.. or .)
"""

import asyncio
import sys
import time
from pathlib import Path

# Ensure project root is on path when run as script
if __name__ == "__main__" and "__file__" in dir():
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

from backend.src.llm.config import LocalLLMConfig
from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.llm.service import LLMService
from backend.src.core.analyzer import Analyzer
from backend.src.solvers.factory import SolverFactory
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier


# One scenario per category; written to be clearly classifiable by the LLM
SCENARIOS = [
    (
        "Matrix (Prisoners Dilemma)",
        "Two players choose simultaneously: Cooperate or Defect. "
        "If both cooperate: 3 each. If one defects, defector gets 5 and other 0. "
        "If both defect: 1 each. Single round.",
    ),
    (
        "Bargaining (Nash)",
        "I am negotiating salary with my employer. My outside option is 50k. "
        "Employer's outside option is 0 (they lose 5k if they walk). "
        "If we agree, total surplus is 70k. We bargain over the split.",
    ),
    (
        "Zero-sum (Matching Pennies)",
        "Two players show a penny simultaneously: heads or tails. "
        "If they match (both H or both T), Player 1 wins and gets 1 from Player 2. "
        "If they don't match, Player 2 wins and gets 1 from Player 1. Zero-sum.",
    ),
    (
        "Sequential (Stackelberg)",
        "A leader firm sets output quantity first. A follower firm observes and then sets its quantity. "
        "They compete in quantities (Cournot-style). This is a Stackelberg duopoly.",
    ),
    (
        "Cooperative (Coalition)",
        "Three players can form coalitions. Values: singleton A=2, B=1, C=1; "
        "pairs AB=5, AC=4, BC=3; grand coalition ABC=8. How should they share the surplus?",
    ),
    (
        "Auction (First-price)",
        "Two bidders in a first-price sealed-bid auction for one item. "
        "Bidder 1 values the item at 100, Bidder 2 at 80. Highest bidder wins and pays their bid.",
    ),
]


def _summary_line(label: str, success: bool, classification: str, solver: str, elapsed: float) -> str:
    status = "PASS" if success else "FAIL"
    return f"  [{status}] {label}: classification={classification}, solver={solver or 'none'}, time={elapsed:.1f}s"


async def run_one(analyzer: Analyzer, label: str, scenario: str) -> tuple[bool, str, str, float]:
    t0 = time.perf_counter()
    result = await analyzer.analyze(scenario)
    elapsed = time.perf_counter() - t0
    classification = (
        result.classification.primary_classification if result.classification else "none"
    )
    solver = result.solution.solver_name if result.solution else ""
    return result.success, classification, solver, elapsed


async def main() -> int:
    print("=" * 60)
    print("  LLM test: all game-type categories")
    print("=" * 60)

    config = LocalLLMConfig.from_env()
    ok, msg = config.validate()
    if not ok:
        print(f"Config validation: {msg}")
        return 1

    print(f"\nModel dir: {config.model_dir}")
    print(f"Primary: {config.primary_model}")

    provider = LocalLLMProvider(config=config)
    print("\nLoading model...")
    t0 = time.perf_counter()
    if not await provider.initialize():
        print("Failed to load LLM. Aborting.")
        return 1
    print(f"Loaded in {time.perf_counter() - t0:.1f}s. Active: {provider.active_model}")

    analyzer = Analyzer(
        llm_service=LLMService(provider),
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
    )

    results = []
    for label, scenario in SCENARIOS:
        print(f"\n--- {label} ---")
        print(f"Scenario: {scenario[:80]}...")
        try:
            success, classification, solver, elapsed = await run_one(analyzer, label, scenario)
            results.append((label, success, classification, solver, elapsed))
            print(_summary_line(label, success, classification, solver, elapsed))
            if not success:
                # Optional: print last error from analyzer (we don't have it in return)
                pass
        except Exception as e:
            print(f"  [ERROR] {label}: {e}")
            results.append((label, False, "error", "", 0.0))

    await provider.close()

    print("\n" + "=" * 60)
    print("  Summary")
    print("=" * 60)
    passed = sum(1 for _, ok, _, _, _ in results if ok)
    for label, success, classification, solver, elapsed in results:
        print(_summary_line(label, success, classification, solver, elapsed))
    print(f"\nTotal: {passed}/{len(results)} categories passed.")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
