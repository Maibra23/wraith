#!/usr/bin/env python
"""Quick test to verify metadata and verification are working."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.src.llm.local_provider import get_initialized_provider
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player


async def main():
    print("Loading model...")
    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    factory = HybridSolverFactory(llm_solver)

    ctx = GameContext(
        raw_scenario="Employee negotiating salary. Current job pays $50,000.",
        players=[
            Player(id="player_1", label="Employee"),
            Player(id="player_2", label="Employer"),
        ],
        actions={"player_1": ["Accept", "Reject"], "player_2": ["Offer"]},
        payoffs=[],
        timing="sequential",
        information="complete",
        outside_options={"player_1": 50000, "player_2": 0},
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )

    print("\nSolving Nash Bargaining...")
    result = await factory.solve(ctx, GameType.NASH_BARGAINING)

    print("\n" + "=" * 50)
    print("RESULT WITH METADATA")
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
        if result.metadata.llm_model:
            print(f"  llm_model: {result.metadata.llm_model}")
    else:
        print("\nNo metadata attached!")

    if result.bargaining_solution:
        bs = result.bargaining_solution
        print(f"\nBargaining Solution:")
        print(f"  Split: {bs.equilibrium_split}")
        print(f"  BATNAs: {bs.reservation_values}")
        print(f"  Surplus: {bs.total_surplus}")
        print(f"  Deal Reached: {bs.deal_reached}")

    if result.warnings:
        print(f"\nWarnings: {result.warnings}")

    await provider.close()
    print("\n[DONE]")


if __name__ == "__main__":
    asyncio.run(main())
