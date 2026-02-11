"""
Auction solver (first-price, second-price, all-pay).

Provides AuctionSetup, first_price_equilibrium, second_price_equilibrium,
and AuctionSolver for sealed-bid auctions.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult


@dataclass
class AuctionSetup:
    """Setup for an auction: valuations, type, and number of bidders."""

    valuations: Dict[str, float]
    auction_type: str  # "first_price", "second_price", "ascending", "descending", "all_pay"
    num_bidders: int


def first_price_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in first-price sealed-bid auction (uniform private values).

    b*(v) = v × (n-1)/n. Returns optimal bid per bidder.
    """
    n = max(1, setup.num_bidders)
    return {
        bidder: value * (n - 1) / n
        for bidder, value in setup.valuations.items()
    }


def second_price_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Dominant strategy in second-price (Vickrey) auction: bid true value.

    Truthful bidding is weakly dominant regardless of others' strategies.
    """
    return dict(setup.valuations)


class AuctionSolver(SolverBase):
    """
    Solver for auction games (first-price, second-price, all-pay).

    Uses BAYESIAN_NASH for first-price/all-pay; dominant strategy for second-price.
    """

    _SUPPORTED = [
        GameType.FIRST_PRICE_AUCTION,
        GameType.SECOND_PRICE_AUCTION,
        GameType.ALL_PAY_AUCTION,
        GameType.COMMON_VALUE_AUCTION,
    ]

    _TYPE_MAP = {
        GameType.FIRST_PRICE_AUCTION: "first_price",
        GameType.SECOND_PRICE_AUCTION: "second_price",
        GameType.ALL_PAY_AUCTION: "all_pay",
        GameType.COMMON_VALUE_AUCTION: "common_value",
    }

    @property
    def name(self) -> str:
        return "Auction Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.BAYESIAN_NASH

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) < 2:
            return False
        return True

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=err,
            )
        if not self.can_solve(context, game_type):
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message="Game type not supported or too few bidders.",
            )
        setup = self._setup_from_context(context, game_type)
        if not setup.valuations:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message="No valuations found in context.",
            )
        auction_type = self._TYPE_MAP.get(game_type, "first_price")
        if game_type == GameType.SECOND_PRICE_AUCTION:
            bids = second_price_equilibrium(setup)
        else:
            bids = first_price_equilibrium(setup)
        strategies = {bidder: f"bid {bids[bidder]:.2f}" for bidder in bids}
        equilibrium = EquilibriumResult(
            equilibrium_type="bayesian_nash",
            strategies=strategies,
            payoffs=bids,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=(
                "Truthful bidding (second-price) or shade to (n-1)/n × value (first-price)."
            ),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
        )

    def _setup_from_context(self, context: GameContext, game_type: GameType) -> AuctionSetup:
        """Infer valuations from context payoffs (one value per player)."""
        valuations: Dict[str, float] = {}
        for pay in context.payoffs:
            valuations[pay.player] = pay.value
        for p in context.players:
            if p.id not in valuations and context.outside_options and p.id in context.outside_options:
                valuations[p.id] = context.outside_options[p.id]
        num_bidders = len(context.players)
        auction_type = self._TYPE_MAP.get(game_type, "first_price")
        return AuctionSetup(
            valuations=valuations,
            auction_type=auction_type,
            num_bidders=num_bidders,
        )
