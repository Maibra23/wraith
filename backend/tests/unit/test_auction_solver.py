"""
Unit tests for AuctionSolver: verify bid equilibrium is present in solver output
so the API can expose solution.equilibrium.payoffs to the harness, and that the
bids follow auction theory for the stated information structure.
"""

import pytest
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player, Payoff
from backend.src.solvers.auction import AuctionSolver, extract_valuations


def _two_bidders(information: str) -> GameContext:
    return GameContext(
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
        information=information,
        confidence=0.9,
    )


def test_first_price_private_values_shade_bids():
    """Unknown rival values: b*(v) = v (n-1)/n, so each bid is below its value."""
    result = AuctionSolver().solve(_two_bidders("incomplete"), GameType.FIRST_PRICE_AUCTION)
    assert result.success
    bids = result.equilibrium.payoffs
    assert bids["player_1"] == pytest.approx(50.0)
    assert bids["player_2"] == pytest.approx(40.0)


def test_first_price_complete_information_top_bidder_matches_runner_up():
    """Known values: the high bidder bids the second-highest value and wins."""
    result = AuctionSolver().solve(_two_bidders("complete"), GameType.FIRST_PRICE_AUCTION)
    assert result.success
    bids = result.equilibrium.payoffs
    assert bids["player_1"] == pytest.approx(80.0)
    assert bids["player_2"] <= 80.0
    assert "win" in result.equilibrium.strategies["player_1"]


def test_second_price_bids_value():
    result = AuctionSolver().solve(_two_bidders("incomplete"), GameType.SECOND_PRICE_AUCTION)
    assert result.equilibrium.payoffs == {"player_1": 100.0, "player_2": 80.0}


def test_all_pay_private_values_formula():
    """b*(v) = (n-1)/n * v^n / v_max^(n-1): with n=2, values 100/80 -> 50 and 32."""
    result = AuctionSolver().solve(_two_bidders("incomplete"), GameType.ALL_PAY_AUCTION)
    bids = result.equilibrium.payoffs
    assert bids["player_1"] == pytest.approx(50.0)
    assert bids["player_2"] == pytest.approx(32.0)


def _grant_contest() -> GameContext:
    """Shape of the real parser output: rivals' values listed as losses, true values in text."""
    return GameContext(
        raw_scenario=(
            "My firm NexGen is competing for a $100,000 government grant against Omega Corp "
            "and Delta Labs. This is an all-pay contest. We value the grant at $100,000, "
            "Omega values it at $90,000, and Delta at $80,000. All firms submit bids at the same time."
        ),
        players=[
            Player(id="player_1", label="NexGen"),
            Player(id="player_2", label="Omega Corp"),
            Player(id="player_3", label="Delta Labs"),
        ],
        actions={pid: ["Bid 0", "Bid high"] for pid in ("player_1", "player_2", "player_3")},
        payoffs=[
            Payoff(player="player_1", outcome="Bid high, Bid medium, Bid low", value=100000.0),
            Payoff(player="player_2", outcome="Bid high, Bid medium, Bid low", value=-90000.0),
            Payoff(player="player_3", outcome="Bid high, Bid medium, Bid low", value=-80000.0),
        ],
        outside_options={"player_1": 0.0, "player_2": 0.0, "player_3": 0.0},
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def test_valuations_ignore_negative_entries_and_read_text():
    assert extract_valuations(_grant_contest()) == {
        "player_1": 100000.0, "player_2": 90000.0, "player_3": 80000.0,
    }


def test_all_pay_complete_information_mixed_equilibrium():
    """Baye-Kovenock-de Vries: top bidder mixes on [0, v2], third bidder stays out."""
    result = AuctionSolver().solve(_grant_contest(), GameType.ALL_PAY_AUCTION)
    assert result.success
    eq = result.equilibrium
    assert eq.is_pure_strategy is False
    assert eq.payoffs["player_1"] == pytest.approx(45000.0)   # expected bid v2 / 2
    assert eq.payoffs["player_2"] == pytest.approx(40500.0)   # (v2/v1) * v2 / 2
    assert eq.payoffs["player_3"] == 0.0
    assert "10%" in eq.strategies["player_2"]                 # stays out w.p. 1 - v2/v1


def test_no_valuations_fails_instead_of_inventing_values():
    ctx = _two_bidders("incomplete")
    ctx.payoffs = []
    ctx.raw_scenario = "Two bidders in a sealed-bid auction."
    result = AuctionSolver().solve(ctx, GameType.FIRST_PRICE_AUCTION)
    assert result.success is False
