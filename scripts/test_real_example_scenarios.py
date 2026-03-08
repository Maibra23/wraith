#!/usr/bin/env python
"""
Run the full analysis pipeline (parse -> classify -> solve -> verify) on real example
scenarios used in the parser and docs. Validates that the system works on the exact
examples we show users and use in few-shot prompts.

Usage:
    python scripts/test_real_example_scenarios.py
"""

import asyncio
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.src.llm.local_provider import get_initialized_provider
from backend.src.llm.prompts.parse import ParsePrompt
from backend.src.llm.service import LLMService
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.core.analyzer import Analyzer
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier
from backend.src.utils.session import SessionStore


@dataclass
class ScenarioResult:
    label: str
    success: bool
    time_ms: float
    classification: Optional[str] = None
    error: Optional[str] = None


def get_real_example_scenarios() -> List[tuple[str, str]]:
    """Return (label, scenario_text) for each real example. From parse.py FEW_SHOT_EXAMPLES."""
    scenarios = []
    for i, ex in enumerate(ParsePrompt.FEW_SHOT_EXAMPLES, start=1):
        scenario = ex.get("scenario", "").strip()
        if not scenario:
            continue
        # Short label from first few words
        label = f"parse_ex_{i}"
        scenarios.append((label, scenario))
    return scenarios


async def main() -> int:
    print("=" * 70)
    print("  REAL EXAMPLE SCENARIO TEST")
    print("  Full pipeline: parse -> classify -> solve -> verify")
    print("=" * 70)

    scenarios = get_real_example_scenarios()
    print(f"\nLoaded {len(scenarios)} scenarios from parse.py FEW_SHOT_EXAMPLES.\n")

    print("Loading model and analyzer...")
    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    hybrid_factory = HybridSolverFactory(llm_solver)
    analyzer = Analyzer(
        llm_service=LLMService(provider),
        solver_factory=hybrid_factory,
        verifier=EquilibriumVerifier(),
        session_store=SessionStore(ttl_minutes=60),
    )
    print("Ready.\n")

    results: List[ScenarioResult] = []
    for label, scenario in scenarios:
        print(f"  {label}...", end=" ", flush=True)
        t0 = time.perf_counter()
        try:
            analysis = await analyzer.analyze(scenario)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            classification = None
            if analysis.classification:
                classification = analysis.classification.primary_classification or "unknown"
            results.append(
                ScenarioResult(
                    label=label,
                    success=analysis.success,
                    time_ms=elapsed_ms,
                    classification=classification,
                    error=None if analysis.success else (analysis.error_message or "unknown"),
                )
            )
            status = "PASS" if analysis.success else "FAIL"
            print(f"{status} ({elapsed_ms:.0f}ms)" + (f" [{classification}]" if classification else ""))
        except Exception as e:
            elapsed_ms = (time.perf_counter() - t0) * 1000
            results.append(
                ScenarioResult(
                    label=label,
                    success=False,
                    time_ms=elapsed_ms,
                    error=str(e),
                )
            )
            print(f"FAIL ({elapsed_ms:.0f}ms) {e!s[:50]}")

    passed = sum(1 for r in results if r.success)
    total = len(results)

    print("\n" + "=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    print(f"  Passed: {passed}/{total}")
    print(f"  Failed: {total - passed}/{total}")
    if total > 0:
        avg_ms = sum(r.time_ms for r in results) / total
        print(f"  Average time: {avg_ms:.0f}ms")
    print("=" * 70)

    if not all(r.success for r in results):
        print("\n  Failed scenarios:")
        for r in results:
            if not r.success:
                print(f"    - {r.label}: {r.error or 'no message'}")

    await provider.close()
    return 0 if passed == total else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
