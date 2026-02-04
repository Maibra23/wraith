"""
Unit tests for auction solver (AuctionSetup, first_price_equilibrium, second_price_equilibrium, AuctionSolver).
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.auction import (
    AuctionSetup,
    AuctionSolver,
    first_price_equilibrium,
    second_price_equilibrium,
)


class TestSecondPriceTruthful:
    def test_second_price_is_truthful(self):
        setup = AuctionSetup(
            valuations={"A": 100.0, "B": 80.0},
            auction_type="second_price",
            num_bidders=2,
        )
        bids = second_price_equilibrium(setup)
        assert bids["A"] == 100.0
        assert bids["B"] == 80.0
        assert bids == setup.valuations


class TestFirstPriceShading:
    def test_first_price_shading(self):
        setup = AuctionSetup(
            valuations={"A": 100.0, "B": 80.0},
            auction_type="first_price",
            num_bidders=2,
        )
        bids = first_price_equilibrium(setup)
        n = 2
        expected_a = 100.0 * (n - 1) / n
        expected_b = 80.0 * (n - 1) / n
        assert bids["A"] == pytest.approx(expected_a)
        assert bids["B"] == pytest.approx(expected_b)
        assert bids["A"] < 100.0
        assert bids["B"] < 80.0
        assert bids["A"] == pytest.approx(50.0)
        assert bids["B"] == pytest.approx(40.0)


class TestMultipleBidders:
    def test_handles_multiple_bidders(self):
        setup = AuctionSetup(
            valuations={"P1": 10.0, "P2": 20.0, "P3": 30.0},
            auction_type="first_price",
            num_bidders=3,
        )
        bids = first_price_equilibrium(setup)
        n = 3
        assert bids["P1"] == pytest.approx(10.0 * (n - 1) / n)
        assert bids["P2"] == pytest.approx(20.0 * (n - 1) / n)
        assert bids["P3"] == pytest.approx(30.0 * (n - 1) / n)
        assert bids["P1"] == pytest.approx(20.0 / 3.0)
        assert bids["P2"] == pytest.approx(40.0 / 3.0)
        assert bids["P3"] == pytest.approx(20.0)

    def test_second_price_multiple_bidders(self):
        setup = AuctionSetup(
            valuations={"P1": 5.0, "P2": 15.0, "P3": 25.0},
            auction_type="second_price",
            num_bidders=3,
        )
        bids = second_price_equilibrium(setup)
        assert bids["P1"] == 5.0
        assert bids["P2"] == 15.0
        assert bids["P3"] == 25.0


class TestAuctionSolver:
    def test_solver_metadata(self):
        solver = AuctionSolver()
        assert solver.name == "Auction Solver"
        assert GameType.FIRST_PRICE_AUCTION in solver.supported_game_types
        assert GameType.SECOND_PRICE_AUCTION in solver.supported_game_types
        assert GameType.ALL_PAY_AUCTION in solver.supported_game_types
        assert solver.solution_concept.value == "bayesian_nash"

    def test_solve_first_price_via_context(self):
        ctx = GameContext(
            raw_scenario="First-price auction",
            players=[
                Player(id="P1", label="Bidder 1"),
                Player(id="P2", label="Bidder 2"),
            ],
            actions={"P1": ["bid"], "P2": ["bid"]},
            payoffs=[
                Payoff(player="P1", outcome="value", value=100.0),
                Payoff(player="P2", outcome="value", value=60.0),
            ],
            timing="simultaneous",
            information="incomplete",
            confidence=0.9,
        )
        solver = AuctionSolver()
        result = solver.solve(ctx, GameType.FIRST_PRICE_AUCTION)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.payoffs["P1"] == pytest.approx(50.0)
        assert result.equilibrium.payoffs["P2"] == pytest.approx(30.0)

    def test_solve_second_price_via_context(self):
        ctx = GameContext(
            raw_scenario="Second-price auction",
            players=[
                Player(id="A", label="A"),
                Player(id="B", label="B"),
            ],
            actions={"A": ["bid"], "B": ["bid"]},
            payoffs=[
                Payoff(player="A", outcome="valuation", value=70.0),
                Payoff(player="B", outcome="valuation", value=50.0),
            ],
            timing="simultaneous",
            information="incomplete",
            confidence=0.9,
        )
        solver = AuctionSolver()
        result = solver.solve(ctx, GameType.SECOND_PRICE_AUCTION)
        assert result.success
        assert result.equilibrium.payoffs["A"] == 70.0
        assert result.equilibrium.payoffs["B"] == 50.0
