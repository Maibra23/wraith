#!/usr/bin/env python
"""Test that LLM fallback adds proper metadata."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.src.llm.local_provider import get_initialized_provider
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player


async def test_cooperative_game():
    """Coalition game - deterministic solver often fails, triggers LLM fallback."""
    print("Loading model...")
    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    factory = HybridSolverFactory(llm_solver)

    ctx = GameContext(
        raw_scenario=(
            "Three towns sharing a water treatment facility. "
            "Town A alone: $50M savings, Town B alone: $30M, Town C alone: $20M. "
            "A+B together: $60M, A+C together: $55M, B+C together: $40M. "
            "All three together: $80M."
        ),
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

    print("\nSolving Coalition Game (should trigger LLM fallback)...")
    result = await factory.solve(ctx, GameType.COALITION_GAME)

    print("\n" + "=" * 50)
    print("COALITION GAME RESULT")
    print("=" * 50)
    print(f"Success: {result.success}")
    print(f"Solver: {result.solver_name}")

    if result.metadata:
        print(f"\nMetadata:")
        print(f"  solver_type: {result.metadata.solver_type}")
        print(f"  verified: {result.metadata.verified}")
        print(f"  confidence: {result.metadata.confidence}")
        if result.metadata.verification_errors:
            print(f"  verification_errors: {result.metadata.verification_errors}")
    else:
        print("\n[WARNING] No metadata attached!")

    if result.equilibrium:
        eq = result.equilibrium
        print(f"\nEquilibrium:")
        print(f"  Type: {eq.equilibrium_type}")
        print(f"  Payoffs (Shapley): {eq.payoffs}")

    if result.warnings:
        print(f"\nWarnings: {result.warnings[:2]}...")  # First 2

    await provider.close()


async def test_first_price_auction():
    """First price auction - often needs LLM fallback."""
    print("\n" + "=" * 50)
    print("FIRST PRICE AUCTION TEST")
    print("=" * 50)

    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    factory = HybridSolverFactory(llm_solver)

    ctx = GameContext(
        raw_scenario=(
            "Two bidders in a sealed-bid first-price auction. "
            "Bidder A values the item at $100. Bidder B values it at $80."
        ),
        players=[
            Player(id="player_1", label="Bidder A"),
            Player(id="player_2", label="Bidder B"),
        ],
        actions={"player_1": ["Bid"], "player_2": ["Bid"]},
        payoffs=[],
        timing="simultaneous",
        information="incomplete",
        outside_options={"player_1": 100, "player_2": 80},
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    print("\nSolving First Price Auction...")
    result = await factory.solve(ctx, GameType.FIRST_PRICE_AUCTION)

    print(f"\nSuccess: {result.success}")
    print(f"Solver: {result.solver_name}")

    if result.metadata:
        print(f"Metadata: solver_type={result.metadata.solver_type}, "
              f"verified={result.metadata.verified}, "
              f"confidence={result.metadata.confidence}")

    if result.equilibrium:
        print(f"Strategies: {result.equilibrium.strategies}")
        print(f"Payoffs: {result.equilibrium.payoffs}")

    await provider.close()
    print("\n[DONE]")


async def main():
    await test_cooperative_game()
    await test_first_price_auction()


if __name__ == "__main__":
    asyncio.run(main())
