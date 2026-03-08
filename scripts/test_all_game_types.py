#!/usr/bin/env python
"""
Comprehensive test of all supported game types with the local LLM.

Runs real scenarios for each game category and reports:
- Success/failure per game type
- Which solver was used (deterministic vs LLM fallback)
- Verification status
- Overall success rate

Usage:
    python scripts/test_all_game_types.py
"""

import asyncio
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.src.llm.local_provider import get_initialized_provider
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player


@dataclass
class TestResult:
    game_type: str
    success: bool
    solver_type: str
    verified: bool
    confidence: float
    time_ms: float
    error: Optional[str] = None
    summary: Optional[str] = None


# Test scenarios for each game type
SCENARIOS = {
    # === MATRIX GAMES ===
    "prisoners_dilemma": {
        "scenario": "Two suspects are interrogated separately. Each can Confess or Stay Silent. "
                    "If both stay silent: 1 year each. If both confess: 5 years each. "
                    "If one confesses and the other stays silent: confessor goes free, silent gets 10 years.",
        "game_type": GameType.PRISONERS_DILEMMA,
        "timing": "simultaneous",
        "actions": {"player_1": ["Confess", "Silent"], "player_2": ["Confess", "Silent"]},
    },
    "chicken": {
        "scenario": "Two drivers race toward each other. Each can Swerve or Drive Straight. "
                    "Both swerve: tie (0, 0). Both straight: crash (-10, -10). "
                    "One swerves, one straight: swerve loses face (-1), straight wins (+1).",
        "game_type": GameType.CHICKEN,
        "timing": "simultaneous",
        "actions": {"player_1": ["Swerve", "Straight"], "player_2": ["Swerve", "Straight"]},
    },
    "coordination": {
        "scenario": "Two friends want to meet. They can go to the Park or the Mall. "
                    "They get utility 10 if they meet, 0 if they don't.",
        "game_type": GameType.COORDINATION,
        "timing": "simultaneous",
        "actions": {"player_1": ["Park", "Mall"], "player_2": ["Park", "Mall"]},
    },
    "battle_of_sexes": {
        "scenario": "A couple wants to spend the evening together. He prefers Football, she prefers Opera. "
                    "Being together is worth 2, being at preferred event adds 1. Being alone is worth 0.",
        "game_type": GameType.BATTLE_OF_SEXES,
        "timing": "simultaneous",
        "actions": {"player_1": ["Football", "Opera"], "player_2": ["Football", "Opera"]},
    },
    "matching_pennies": {
        "scenario": "Two players each show a coin: Heads or Tails. "
                    "If coins match, Player 1 wins $1 from Player 2. "
                    "If different, Player 2 wins $1 from Player 1.",
        "game_type": GameType.MATCHING_PENNIES,
        "timing": "simultaneous",
        "actions": {"player_1": ["Heads", "Tails"], "player_2": ["Heads", "Tails"]},
    },

    # === BARGAINING GAMES ===
    "nash_bargaining": {
        "scenario": "Employee negotiating salary with employer. Employee's current job pays $50,000. "
                    "The position is worth up to $100,000 to the employer. "
                    "If no deal, employee keeps current job, employer gets nothing.",
        "game_type": GameType.NASH_BARGAINING,
        "timing": "sequential",
        "outside_options": {"player_1": 50000, "player_2": 0},
        "actions": {"player_1": ["Accept", "Reject"], "player_2": ["Offer"]},
    },
    "ultimatum_game": {
        "scenario": "Player 1 proposes how to split $100. Player 2 accepts or rejects. "
                    "If rejected, both get nothing.",
        "game_type": GameType.ULTIMATUM_GAME,
        "timing": "sequential",
        "actions": {"player_1": ["Propose"], "player_2": ["Accept", "Reject"]},
    },
    "divide_dollar": {
        "scenario": "Two players simultaneously demand a share of $100. "
                    "If demands total <= $100, each gets their demand. "
                    "If demands exceed $100, both get nothing.",
        "game_type": GameType.DIVIDE_DOLLAR,
        "timing": "simultaneous",
        "actions": {"player_1": ["Demand"], "player_2": ["Demand"]},
    },

    # === SEQUENTIAL GAMES ===
    "stackelberg": {
        "scenario": "Firm A (leader) sets production quantity first. Firm B (follower) observes and responds. "
                    "Market price = 100 - total quantity. Cost is $10 per unit.",
        "game_type": GameType.STACKELBERG,
        "timing": "sequential",
        "actions": {"player_1": ["High", "Low"], "player_2": ["High", "Low"]},
    },
    "entry_deterrence": {
        "scenario": "A potential entrant decides whether to Enter or Stay Out of a market. "
                    "If entry occurs, the incumbent decides to Fight (costly price war) or Accommodate. "
                    "Stay Out: (0, 10). Enter + Fight: (-2, 2). Enter + Accommodate: (4, 4).",
        "game_type": GameType.ENTRY_DETERRENCE,
        "timing": "sequential",
        "actions": {"player_1": ["Enter", "Stay Out"], "player_2": ["Fight", "Accommodate"]},
    },
    "trust_game": {
        "scenario": "Investor has $10. Can send $0-$10 to Trustee. Amount triples. "
                    "Trustee decides how much to return. Payoffs depend on choices.",
        "game_type": GameType.TRUST_GAME,
        "timing": "sequential",
        "actions": {"player_1": ["Send", "Keep"], "player_2": ["Return", "Keep"]},
    },
    "centipede": {
        "scenario": "Two players alternate. Each turn, player can Take the pot or Pass. "
                    "Pot grows each round. Taking ends the game.",
        "game_type": GameType.CENTIPEDE,
        "timing": "sequential",
        "actions": {"player_1": ["Take", "Pass"], "player_2": ["Take", "Pass"]},
    },

    # === COOPERATIVE GAMES ===
    "coalition_game": {
        "scenario": "Three companies can form partnerships. Company A alone earns $50M, B earns $30M, C earns $20M. "
                    "A+B together earn $60M, A+C earn $55M, B+C earn $40M. All three together earn $80M.",
        "game_type": GameType.COALITION_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Company A"),
            Player(id="player_2", label="Company B"),
            Player(id="player_3", label="Company C"),
        ],
        "actions": {},
    },
    "cost_sharing": {
        "scenario": "Three towns share an airport runway. Town A needs 1km, B needs 2km, C needs 3km. "
                    "Cost of runway is $1M per km. How should the $3M cost be shared?",
        "game_type": GameType.COST_SHARING_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Town A"),
            Player(id="player_2", label="Town B"),
            Player(id="player_3", label="Town C"),
        ],
        "actions": {},
    },
    "voting_game": {
        "scenario": "Three shareholders vote on proposals. Player 1 has 50 shares, Player 2 has 30, Player 3 has 20. "
                    "Majority (>50 shares) wins. What is each player's voting power?",
        "game_type": GameType.VOTING_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Large Shareholder"),
            Player(id="player_2", label="Medium Shareholder"),
            Player(id="player_3", label="Small Shareholder"),
        ],
        "actions": {},
    },

    # === AUCTION GAMES ===
    "first_price_auction": {
        "scenario": "Two bidders in a sealed-bid first-price auction. "
                    "Bidder A values the item at $100. Bidder B values it at $80. "
                    "Highest bidder wins, pays their bid.",
        "game_type": GameType.FIRST_PRICE_AUCTION,
        "timing": "simultaneous",
        "outside_options": {"player_1": 100, "player_2": 80},
        "actions": {"player_1": ["Bid"], "player_2": ["Bid"]},
    },
    "second_price_auction": {
        "scenario": "Two bidders in a Vickrey (second-price) auction. "
                    "Bidder A values the item at $100. Bidder B values it at $80. "
                    "Highest bidder wins, pays second-highest bid.",
        "game_type": GameType.SECOND_PRICE_AUCTION,
        "timing": "simultaneous",
        "outside_options": {"player_1": 100, "player_2": 80},
        "actions": {"player_1": ["Bid"], "player_2": ["Bid"]},
    },
}


def make_context(config: dict) -> GameContext:
    """Build GameContext from test config."""
    players = config.get("players", [
        Player(id="player_1", label="Player 1"),
        Player(id="player_2", label="Player 2"),
    ])

    return GameContext(
        raw_scenario=config["scenario"],
        players=players,
        actions=config.get("actions", {}),
        payoffs=[],
        timing=config.get("timing", "simultaneous"),
        information="complete",
        outside_options=config.get("outside_options"),
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )


async def run_test(name: str, config: dict, factory: HybridSolverFactory) -> TestResult:
    """Run a single test scenario."""
    ctx = make_context(config)
    game_type = config["game_type"]

    t0 = time.perf_counter()
    try:
        result = await factory.solve(ctx, game_type)
        elapsed = (time.perf_counter() - t0) * 1000

        # Extract metadata
        solver_type = "unknown"
        verified = False
        confidence = 0.0

        if result.metadata:
            solver_type = result.metadata.solver_type
            verified = result.metadata.verified
            confidence = result.metadata.confidence

        # Build summary
        summary = None
        if result.success:
            if result.bargaining_solution:
                bs = result.bargaining_solution
                summary = f"Split: {bs.equilibrium_split}"
            elif result.equilibrium:
                eq = result.equilibrium
                summary = f"Strategies: {eq.strategies}, Payoffs: {eq.payoffs}"

        return TestResult(
            game_type=name,
            success=result.success,
            solver_type=solver_type,
            verified=verified,
            confidence=confidence,
            time_ms=elapsed,
            error=result.error_message if not result.success else None,
            summary=summary,
        )
    except Exception as e:
        elapsed = (time.perf_counter() - t0) * 1000
        return TestResult(
            game_type=name,
            success=False,
            solver_type="error",
            verified=False,
            confidence=0.0,
            time_ms=elapsed,
            error=str(e),
        )


async def main():
    print("=" * 70)
    print("  COMPREHENSIVE GAME TYPE TEST")
    print("  Testing all supported game types with local LLM")
    print("=" * 70)

    # Initialize
    print("\nLoading model...")
    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    factory = HybridSolverFactory(llm_solver)
    print(f"Model loaded: {provider.active_model}\n")

    # Run all tests
    results: List[TestResult] = []
    total_tests = len(SCENARIOS)
    run_start = time.perf_counter()

    for idx, (name, config) in enumerate(SCENARIOS.items(), start=1):
        print(f"Testing {name} ({idx}/{total_tests})...", end=" ", flush=True)
        result = await run_test(name, config, factory)
        results.append(result)

        status = "PASS" if result.success else "FAIL"
        solver = f"[{result.solver_type[:3]}]"
        verified = "✓" if result.verified else "✗"
        print(f"{status} {solver} {verified} ({result.time_ms:.0f}ms)")

        # Running stats
        so_far = len(results)
        passed_so_far = sum(1 for r in results if r.success)
        failed_so_far = so_far - passed_so_far
        elapsed_s = time.perf_counter() - run_start
        avg_ms = sum(r.time_ms for r in results) / so_far
        print(f"  >> Passed: {passed_so_far} | Failed: {failed_so_far} | Elapsed: {elapsed_s:.1f}s | Avg: {avg_ms:.0f}ms")

    # Summary
    print("\n" + "=" * 70)
    print("  RESULTS SUMMARY")
    print("=" * 70)

    # Group by category
    categories = {
        "Matrix Games": ["prisoners_dilemma", "chicken", "coordination", "battle_of_sexes", "matching_pennies"],
        "Bargaining": ["nash_bargaining", "ultimatum_game", "divide_dollar"],
        "Sequential": ["stackelberg", "entry_deterrence", "trust_game", "centipede"],
        "Cooperative": ["coalition_game", "cost_sharing", "voting_game"],
        "Auctions": ["first_price_auction", "second_price_auction"],
    }

    for category, names in categories.items():
        cat_results = [r for r in results if r.game_type in names]
        passed = sum(1 for r in cat_results if r.success)
        total = len(cat_results)
        det_count = sum(1 for r in cat_results if r.solver_type == "deterministic")
        llm_count = sum(1 for r in cat_results if r.solver_type == "llm_fallback")

        print(f"\n{category}: {passed}/{total} passed")
        print(f"  Deterministic: {det_count}, LLM Fallback: {llm_count}")

        for r in cat_results:
            status = "[PASS]" if r.success else "[FAIL]"
            solver = "DET" if r.solver_type == "deterministic" else "LLM"
            verified = "✓" if r.verified else "✗"

            line = f"  {status} {r.game_type}: {solver} {verified} conf={r.confidence:.2f}"
            if r.error:
                line += f" ERROR: {r.error[:40]}..."
            print(line)

    # Overall stats
    total_passed = sum(1 for r in results if r.success)
    total_tests = len(results)
    det_total = sum(1 for r in results if r.solver_type == "deterministic")
    llm_total = sum(1 for r in results if r.solver_type == "llm_fallback")
    verified_total = sum(1 for r in results if r.verified)
    avg_confidence = sum(r.confidence for r in results) / len(results)

    print("\n" + "=" * 70)
    print(f"  OVERALL: {total_passed}/{total_tests} passed ({100*total_passed/total_tests:.0f}%)")
    print(f"  Deterministic: {det_total}, LLM Fallback: {llm_total}")
    print(f"  Verified: {verified_total}/{total_tests}")
    print(f"  Average Confidence: {avg_confidence:.2f}")
    print("=" * 70)

    # Failed tests detail
    failed = [r for r in results if not r.success]
    if failed:
        print("\n  FAILED TESTS:")
        for r in failed:
            print(f"  - {r.game_type}: {r.error}")

    await provider.close()

    return 0 if total_passed == total_tests else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
