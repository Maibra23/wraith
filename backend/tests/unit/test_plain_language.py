"""
Scenarios written in everyday words (the site examples since Oct 2026): no theory terms, payoffs
that are not money, the narrator as "me". These tests pin the code paths those scenarios rely on.
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import (
    _repetition_signals,
    rule_all_pay_from_scenario,
    rule_auction_pattern,
)
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.auction import extract_valuations
from backend.src.solvers.cooperative import COST_SHARE_STRATEGY, CooperativeSolver


def _players(*labels):
    return [Player(id=f"player_{i}", label=label) for i, label in enumerate(labels, 1)]


def _ctx(**fields):
    defaults = {"timing": "simultaneous", "information": "complete", "confidence": 0.9}
    return GameContext(**{**defaults, **fields})


class TestCheapTalkWithoutMessages:
    """A cheap-talk payoff given once per type x response is copied to every message."""

    def _context(self, payoffs):
        return _ctx(
            raw_scenario="Only I know my mood; I text Jordan, then Jordan picks what we do.",
            players=_players("You", "Jordan"),
            actions={"player_1": ["Up for it", "Skip it"], "player_2": ["Go", "Stay in"]},
            timing="sequential",
            information="asymmetric",
            signaling={
                "sender": "player_1",
                "receiver": "player_2",
                "types": [{"name": "Party mood", "prior": 0.5}, {"name": "Quiet mood", "prior": 0.5}],
                "payoffs": payoffs,
            },
        )

    def test_entries_without_message_are_copied_to_every_message(self):
        fits = [("Party mood", "Go"), ("Quiet mood", "Stay in")]
        payoffs = [
            {"type": t, "message": None, "response": r,
             "sender": 10.0 if (t, r) in fits else 0.0, "receiver": 10.0 if (t, r) in fits else 0.0}
            for t in ("Party mood", "Quiet mood") for r in ("Go", "Stay in")
        ]
        sig = self._context(payoffs).signaling
        assert len(sig.payoffs) == 8
        for p in sig.payoffs:
            assert p.message in ("Up for it", "Skip it")
            assert p.sender == (10.0 if (p.type, p.response) in fits else 0.0)

    def test_type_response_table_is_copied_to_every_message(self):
        fits = {("Party mood", "Go"), ("Quiet mood", "Stay in")}
        ctx = self._context([])
        raw = ctx.model_dump()
        raw["signaling"]["amounts"] = {"by_type_response": [
            {"type": t, "response": r, "sender": 10 if (t, r) in fits else 0,
             "receiver": 10 if (t, r) in fits else 0}
            for t in ("Party mood", "Quiet mood") for r in ("Go", "Stay in")
        ]}
        sig = GameContext(**raw).signaling
        assert len(sig.payoffs) == 8
        assert all(p.receiver == (10 if (p.type, p.response) in fits else 0) for p in sig.payoffs)

    def test_receiver_payoff_that_depends_on_the_message_is_rejected(self):
        payoffs = [
            {"type": "Party mood", "message": "Up for it", "response": "Go", "sender": 10, "receiver": 10},
            {"type": "Party mood", "message": "Skip it", "response": "Go", "sender": 0, "receiver": 0},
        ]
        ctx = self._context(payoffs)
        assert ctx.signaling is None
        assert any("contradicted" in w for w in ctx.coercion_warnings)

    def test_an_entry_that_names_its_message_is_kept(self):
        payoffs = [
            {"type": "Party mood", "message": None, "response": "Go", "sender": 10, "receiver": 10},
            {"type": "Party mood", "message": "Skip it", "response": "Go", "sender": 7, "receiver": 10},
        ]
        sig = self._context(payoffs).signaling
        by_message = {p.message: p.sender for p in sig.payoffs}
        assert by_message == {"Up for it": 10, "Skip it": 7}


def test_signal_amounts_compute_the_payoff_table():
    """Certificate before a wage: code works out every payoff from worth, pay and costs."""
    ctx = _ctx(
        raw_scenario=(
            "Employers can't tell skill; a certificate costs $2,000 or $25,000. They pay $90,000 "
            "to people they think are skilled and $70,000 to the rest."
        ),
        players=_players("You", "Employer"),
        actions={"player_1": ["Certify", "Skip"], "player_2": ["Pay 90k", "Pay 70k"]},
        timing="sequential",
        information="asymmetric",
        signaling={
            "sender": "player_1",
            "receiver": "player_2",
            "types": [{"name": "Skilled", "prior": 0.5}, {"name": "Average", "prior": 0.5}],
            "payoffs": [],
            "amounts": {
                "worth": {"Skilled": 90000, "Average": 70000},
                "response_pay": {"Pay 90k": 90000, "Pay 70k": 70000},
                "message_cost": [
                    {"type": "Skilled", "message": "Certify", "cost": 2000},
                    {"type": "Average", "message": "Certify", "cost": 25000},
                ],
            },
        },
    )
    table = {(p.type, p.message, p.response): (p.sender, p.receiver) for p in ctx.signaling.payoffs}
    assert len(table) == 8
    assert table[("Skilled", "Certify", "Pay 90k")] == (88000, 0)
    assert table[("Average", "Certify", "Pay 90k")] == (65000, -20000)
    assert table[("Average", "Skip", "Pay 70k")] == (70000, 0)
    assert table[("Skilled", "Skip", "Pay 70k")] == (70000, -20000)


def test_signal_amounts_not_in_the_text_are_not_used():
    """A cost the scenario never states (copied from elsewhere) must not become a payoff."""
    ctx = _ctx(
        raw_scenario="The certificate costs me $2,000. Certified people get $120,000, others $70,000.",
        players=_players("You", "Employer"),
        actions={"player_1": ["Certify", "Skip"], "player_2": ["Pay 120k", "Pay 70k"]},
        timing="sequential",
        information="asymmetric",
        signaling={
            "sender": "player_1",
            "receiver": "player_2",
            "types": [{"name": "High", "prior": 0.5}, {"name": "Low", "prior": 0.5}],
            "payoffs": [],
            "amounts": {
                "worth": {"High": 120000, "Low": 70000},
                "response_pay": {"Pay 120k": 120000, "Pay 70k": 70000},
                "message_cost": [
                    {"type": "High", "message": "Certify", "cost": 2000},
                    {"type": "Low", "message": "Certify", "cost": 25000},  # not in the text
                ],
            },
        },
    )
    assert ctx.signaling.payoffs == []


class TestNarratorValuation:
    def test_me_is_the_player_labelled_you_even_when_listed_last(self):
        ctx = _ctx(
            raw_scenario="Five of us bid at a silent auction. The weekend is worth $500 to me.",
            players=_players("Bidder 1", "Bidder 2", "Bidder 3", "Bidder 4", "You"),
            actions={f"player_{i}": ["Bid"] for i in range(1, 6)},
            information="incomplete",
        )
        assert extract_valuations(ctx) == {"player_5": 500.0}

    def test_without_a_you_label_me_is_the_first_player(self):
        ctx = _ctx(
            raw_scenario="The camera is worth $450 to me.",
            players=_players("Buyer", "Rival"),
            actions={"player_1": ["Bid"], "player_2": ["Bid"]},
            information="incomplete",
        )
        assert extract_valuations(ctx) == {"player_1": 450.0}


def test_shared_taxi_cost_split_reports_payments():
    """Fares alone 30/40/50 along one road; any group pays its farthest fare."""
    alone = {"player_1": 30, "player_2": 40, "player_3": 50}
    groups = {
        "player_1": 30, "player_2": 40, "player_3": 50,
        "player_1,player_2": 40, "player_1,player_3": 50, "player_2,player_3": 50,
        "player_1,player_2,player_3": 50,
    }
    ctx = _ctx(
        raw_scenario="Ana, Ben and I share one taxi home. How should we split the $50 fare fairly?",
        players=_players("You", "Ana", "Ben"),
        actions={pid: ["Share the taxi"] for pid in alone},
        payoffs=[Payoff(player="player_1", outcome=g, value=-cost) for g, cost in groups.items()],
    )
    result = CooperativeSolver().solve(ctx, GameType.COST_SHARING_GAME)
    eq = result.equilibrium
    # First $30 shared by three, next $10 by Ana and Ben, last $10 by Ben alone
    assert eq.payoffs == pytest.approx({"player_1": 10.0, "player_2": 15.0, "player_3": 25.0})
    assert set(eq.strategies.values()) == {COST_SHARE_STRATEGY}
    assert "You pays 10.00" in eq.stability_explanation


@pytest.mark.parametrize("text", [
    "we plan a movie night every friday",
    "every morning we each put up our price",
    "this goes on day after day",
    "for as long as we live in the same town",
])
def test_everyday_repetition_wording(text):
    assert _repetition_signals(text)


def test_spending_contest_in_plain_words_is_all_pay():
    ctx = {"raw_scenario": (
        "Whatever we spend on our pitch is gone whether we win or not, and the client picks the "
        "pitch that had the most spent on it."
    )}
    game_type, confidence, _ = rule_all_pay_from_scenario(ctx)
    assert game_type == GameType.ALL_PAY_AUCTION and confidence >= 0.75


def test_shared_bill_is_not_all_pay():
    ctx = {"raw_scenario": "Each of us pays $25 toward the internet; whoever pays doesn't get the money back."}
    assert rule_all_pay_from_scenario(ctx) is None


@pytest.mark.parametrize("text", [
    "i'm bidding on ebay; the winner pays just above the second-highest maximum",
    "a proxy bid system raises my bid automatically",
])
def test_ebay_wording_is_second_price(text):
    game_type, _, _ = rule_auction_pattern({"raw_scenario": text, "timing": "simultaneous"})
    assert game_type == GameType.SECOND_PRICE_AUCTION
