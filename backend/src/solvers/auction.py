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


def all_pay_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in all-pay auction (uniform private values).

    b*(v) = (n-1)/n × v^n / v_max^(n-1) for uniform [0, v_max].
    Simplified for heterogeneous values: b*(v) = (n-1)/n^2 × v^2 / v_max.
    """
    n = max(2, setup.num_bidders)
    v_max = max(setup.valuations.values()) if setup.valuations else 1.0
    if v_max == 0:
        v_max = 1.0
    return {
        bidder: (n - 1) / (n * n) * (value * value) / v_max
        for bidder, value in setup.valuations.items()
    }


def common_value_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in common-value auction with winner's curse adjustment.

    In a common-value auction the item has the same true value for all
    bidders, but each bidder only observes a private signal.  The winner
    tends to be the bidder with the most optimistic signal, so rational
    bidders shade their bids downward:

        b*(signal) = signal × (n-1) / (2n-1)

    where *n* is the number of bidders and *signal* is the bidder's
    private estimate (here approximated by their stated valuation).
    """
    n = max(2, setup.num_bidders)
    return {
        bidder: signal * (n - 1) / (2 * n - 1)
        for bidder, signal in setup.valuations.items()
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
            # Minimal fallback: assume equal default valuation per bidder
            default_val = 50.0
            setup = AuctionSetup(
                valuations={p.id: default_val for p in context.players},
                auction_type=setup.auction_type,
                num_bidders=setup.num_bidders,
            )
            warnings: List[str] = []
            warnings.append(
                "No valuations found in scenario; using default valuation 50 per bidder. "
                "Refine with explicit values for accurate recommendations."
            )
        else:
            warnings = []
        auction_type = self._TYPE_MAP.get(game_type, "first_price")
        if game_type == GameType.SECOND_PRICE_AUCTION:
            bids = second_price_equilibrium(setup)
        elif game_type == GameType.ALL_PAY_AUCTION:
            bids = all_pay_equilibrium(setup)
        elif game_type == GameType.COMMON_VALUE_AUCTION:
            bids = common_value_equilibrium(setup)
        else:
            bids = first_price_equilibrium(setup)
        strategies = {bidder: f"bid {bids[bidder]:.2f}" for bidder in bids}
        stability_explanations = {
            GameType.FIRST_PRICE_AUCTION: "Shade bid to (n-1)/n × value (first-price equilibrium).",
            GameType.SECOND_PRICE_AUCTION: "Truthful bidding is the weakly dominant strategy (Vickrey auction).",
            GameType.ALL_PAY_AUCTION: "All-pay equilibrium with bid shading proportional to v².",
            GameType.COMMON_VALUE_AUCTION: (
                "Winner's curse adjustment: bid signal × (n-1)/(2n-1) to account for "
                "the adverse selection of winning."
            ),
        }
        equilibrium = EquilibriumResult(
            equilibrium_type="bayesian_nash",
            strategies=strategies,
            payoffs=bids,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=stability_explanations.get(
                game_type,
                "Truthful bidding (second-price) or shade to (n-1)/n × value (first-price).",
            ),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        # Add warnings about assumptions
        if game_type in (GameType.FIRST_PRICE_AUCTION, GameType.ALL_PAY_AUCTION):
            warnings.append(
                "This analysis assumes risk-neutral bidders. Risk-averse bidders "
                "typically bid higher (closer to their value) in first-price auctions."
            )
        if game_type == GameType.FIRST_PRICE_AUCTION:
            warnings.append(
                "Optimal bid formula b*(v) = v×(n-1)/n assumes uniform value distribution. "
                "With different value distributions, the optimal shading factor may vary."
            )
        if game_type == GameType.COMMON_VALUE_AUCTION:
            warnings.append(
                "Winner's curse analysis assumes bidders are rational and aware of "
                "selection bias. Inexperienced bidders often overbid in common-value auctions."
            )

        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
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
