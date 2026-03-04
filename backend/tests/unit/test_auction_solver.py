"""
Unit tests for AuctionSolver: verify bid equilibrium is present in solver output
so the API can expose solution.equilibrium.payoffs to the harness.
"""

import pytest
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player, Payoff
from backend.src.solvers.auction import AuctionSolver


def test_first_price_auction_returns_equilibrium_with_bid_payoffs():
    """AuctionSolver returns success with equilibrium.payoffs containing optimal bid per bidder."""
    context = GameContext(
        raw_scenario="Two bidders with values 100 and 80 in a first-price sealed-bid auction.",
        players=[
            Player(id="player_1", label="Bidder 1", role="Bidder"),
            Player(id="player_2", label="Bidder 2", role="Bidder"),
        ],
        actions={"player_1": ["bid"], "player_2": ["bid"]},
        payoffs=[
            Payoff(player="player_1", outcome="value", value=100.0, unit="USD"),
            Payoff(player="player_2", outcome="value", value=80.0, unit="USD"),
        ],
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )
    solver = AuctionSolver()
    result = solver.solve(context, GameType.FIRST_PRICE_AUCTION)
    assert result.success
    assert result.equilibrium is not None
    assert result.equilibrium.payoffs is not None
    assert "player_1" in result.equilibrium.payoffs
    assert "player_2" in result.equilibrium.payoffs
    b1 = result.equilibrium.payoffs["player_1"]
    b2 = result.equilibrium.payoffs["player_2"]
    assert isinstance(b1, (int, float)) and isinstance(b2, (int, float))
    assert b1 > 0 and b2 > 0
    assert b1 < 100 and b2 < 80
