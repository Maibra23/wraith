"""
End-to-end engine regression on every frontend example: classify -> deterministic solve ->
verify, using the real parser output in fixtures/example_contexts.json.

Each expected result was checked by hand against the theory for its game type (the
comment next to it gives the reasoning), so a change here means the engine's answer to a
user-visible example changed. Since 15 Oct 2026 every example is solved exactly: none
relies on the AI fallback.
"""

import json
from pathlib import Path

import pytest

from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext
from backend.src.solvers.cooperative import COST_SHARE_STRATEGY
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.validation_rules import is_valid_result
from backend.src.verifiers import EquilibriumVerifier
from backend.src.verifiers.status import VerificationStatus

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "example_contexts.json").read_text(encoding="utf-8")
)


def _run(example_id):
    raw = FIXTURES[example_id]
    game_type = GameClassifier().classify(raw).game_type
    context = GameContext(**raw)
    result = SolverFactory().solve(context, game_type)
    return game_type, context, result


# example -> (strategies, payoffs) of the primary equilibrium
EQUILIBRIA = {
    # Ranked in words: getting help > both help > neither > helping alone (a PD): nobody helps
    "friends-move": ({"player_1": "Not help", "player_2": "Not help"}, {"player_1": 4, "player_2": 4}),
    # Together beats alone, each prefers a different place: two meeting points (Thai listed first)
    "dinner-plans": ({"player_1": "Go to Thai place", "player_2": "Go to Thai place"}, {"player_1": 8, "player_2": 3}),
    # T4000 > R3000 > P2000 > S1500: discounting dominates
    "bakery-discount": ({"player_1": "Run discount", "player_2": "Run discount"}, {"player_1": 2000, "player_2": 2000}),
    # Ratings R9 > T5 = P5 > S1: staying together is the better of two equilibria
    "late-pitch": ({"player_1": "Stay late", "player_2": "Stay late"}, {"player_1": 9, "player_2": 9}),
    # Marcus replies: no help after "take it" (90 > 85), does it after "leave it" (70 > 40);
    # Priya compares 75 vs 90 and leaves it
    "classmates-project": ({"player_1": "Leave hard section", "player_2": "Help with it"}, {"player_1": 90, "player_2": 70}),
    # The cart lives with it after entry (1200 > 400); the truck compares 800 vs 0 and shows up
    "coffee-truck": ({"player_1": "Show up", "player_2": "Live with it"}, {"player_1": 800, "player_2": 1200}),
    # The friend would keep all $3,000 (3000 > 1500), so investing returns 0 < 1000: don't
    "friend-business": ({"player_1": "Do not invest", "player_2": "Keep all $3,000"}, {"player_1": 1000, "player_2": 0}),
    # Repeated PD: cooperation sustained when the future matters enough
    "friends-weekend": ({"player_1": "Show up", "player_2": "Show up"}, {"player_1": 8, "player_2": 8}),
    "gas-stations": ({"player_1": "Charge $4.29", "player_2": "Charge $4.29"}, {"player_1": 5200, "player_2": 5200}),
    # Internet only if all 4 pay: paying gives 40 - 25 = 15, skipping loses it for everyone
    "roommates-internet": (
        {f"player_{i}": "Pay $25" for i in range(1, 5)},
        {f"player_{i}": 15 for i in range(1, 5)},
    ),
    # Repair needs 3 of 4: three pay (300 - 100 = 200), the fourth free-rides (300)
    "road-repair": (
        {"player_1": "Contribute $100", "player_2": "Contribute $100", "player_3": "Contribute $100",
         "player_4": "Contribute nothing"},
        {"player_1": 200, "player_2": 200, "player_3": 200, "player_4": 300},
    ),
    # Independent private values, 5 bidders: bid 500 * 4/5
    "first-price-auction": ({"player_1": "bid 400.00"}, {"player_1": 400}),
    # eBay-style (second price): bid your value
    "second-price-auction": ({"player_1": "bid 450.00"}, {"player_1": 450}),
}


@pytest.mark.parametrize("example_id", sorted(EQUILIBRIA))
def test_example_equilibrium(example_id):
    game_type, context, result = _run(example_id)
    assert result.success, result.error_message
    assert is_valid_result(result, game_type)
    strategies, payoffs = EQUILIBRIA[example_id]
    eq = result.equilibrium
    assert eq.strategies == strategies
    assert eq.payoffs == pytest.approx({k: float(v) for k, v in payoffs.items()})
    verification = EquilibriumVerifier().verify_equilibrium(eq, context)
    assert verification.status != VerificationStatus.FAILED, verification.reason


def test_dinner_lists_both_meeting_points():
    _, _, result = _run("dinner-plans")
    pure = [e.strategies for e in result.all_equilibria if e.is_pure_strategy]
    assert {"player_1": "Go to pizza place", "player_2": "Go to pizza place"} in pure


def test_repeated_examples_report_cooperation_threshold():
    # Movie night out of 10: T=10, R=8, P=3 -> (10-8)/(10-3) = 0.29
    _, _, weekend = _run("friends-weekend")
    assert "0.29" in weekend.equilibrium.stability_explanation
    # Gas stations: T=8400, R=5200, P=2100 -> 3200/6300 = 0.51
    _, _, gas = _run("gas-stations")
    assert "0.51" in gas.equilibrium.stability_explanation


def test_volunteer_dilemma_mixed_and_pure_equilibria():
    _, _, result = _run("classmates-volunteer")
    assert result.success
    lead = result.equilibrium
    assert lead.is_pure_strategy and list(lead.strategies.values()).count("Call") == 1
    # Calling costs 20 minutes of a 60-minute saving: 40 = 60 * (1 - (1-p)^2) -> p = 1 - sqrt(1/3)
    mixed = next(e for e in result.all_equilibria if not e.is_pure_strategy)
    assert "42%" in mixed.strategies["player_1"]
    assert mixed.payoffs["player_1"] == pytest.approx(40.0)
    pure = [e for e in result.all_equilibria if e.is_pure_strategy]
    assert len(pure) == 3


def test_all_pay_contest_equal_values():
    _, _, result = _run("all-pay-contest")
    eq = result.equilibrium
    # Three firms value the $100,000 contract equally: each bids at random, 33,333 on average,
    # and expects to gain nothing
    assert eq.payoffs == pytest.approx({f"player_{i}": 100000 / 3 for i in range(1, 4)})
    assert all("33,333" in s for s in eq.strategies.values())


@pytest.mark.parametrize("example_id,payments,total", [
    # Fares 30/40/50 on one road: $30 shared by three, $10 by Ana and Ben, $10 by Ben
    ("shared-taxi", {"player_1": 10, "player_2": 15, "player_3": 25}, 50),
    # Plans $10 / $15 / $18 for one, two, three people: symmetric, $6 each
    ("family-plan", {"player_1": 6, "player_2": 6, "player_3": 6}, 18),
])
def test_cost_sharing_examples_split_the_cost(example_id, payments, total):
    _, _, result = _run(example_id)
    eq = result.equilibrium
    assert eq.payoffs == pytest.approx({k: float(v) for k, v in payments.items()}, abs=1e-3)
    assert sum(eq.payoffs.values()) == pytest.approx(total)
    assert set(eq.strategies.values()) == {COST_SHARE_STRATEGY}


def test_joint_venture_shapley_in_core():
    _, _, result = _run("coalition-joint-venture")
    assert result.equilibrium.payoffs == pytest.approx(
        {"player_1": 15833.33, "player_2": 13833.33, "player_3": 10333.33}, abs=0.01
    )
    assert "in the core" in result.equilibrium.stability_explanation
    assert "not in the core" not in result.equilibrium.stability_explanation


@pytest.mark.parametrize("example_id,split,terms", [
    # Willing to pay 400 and 300 for a 600 couch: 100 to split, so you pay 350 and Jamie 250
    ("roommate-couch", {"player_1": 50, "player_2": 50}, "350"),
    # Card wasted if no deal: equal halves of 200
    ("gift-card", {"player_1": 100, "player_2": 100}, None),
    # Your floor 80k (other offer), their ceiling 95k (going rate): 87,500
    ("salary-negotiation", {"player_1": 7500, "player_2": 7500}, "87,500"),
    # Seller's floor 7,000 (trade-in), your ceiling 8,500 (dealer): 7,750
    ("used-car", {"player_1": 750, "player_2": 750}, "7,750"),
])
def test_bargaining_examples(example_id, split, terms):
    _, _, result = _run(example_id)
    bs = result.bargaining_solution
    assert bs.deal_reached
    assert bs.equilibrium_split == pytest.approx({k: float(v) for k, v in split.items()})
    assert EquilibriumVerifier().verify_bargaining(bs).is_valid
    if terms:
        assert terms in bs.terms


def test_job_certificate_separates_the_types():
    # Skilled: 90k - 2k = 88k beats 70k uncertified; average: 90k - 25k = 65k loses to 70k
    _, _, result = _run("job-signaling")
    eq = result.equilibrium
    assert "Highly skilled: Get certified" in eq.strategies["player_1"]
    assert "Average: Do not get certified" in eq.strategies["player_1"]
    assert "after 'Get certified': Offer $90,000" in eq.strategies["player_2"]


def test_cheap_talk_party_is_truthful_and_believed():
    _, _, result = _run("cheap-talk-party")
    eq = result.equilibrium
    assert eq.strategies["player_1"] == "if In the mood: I'm up for it; if Not in the mood: let's skip it"
    assert eq.strategies["player_2"] == "after 'I'm up for it': Go; after 'let's skip it': Stay in"


def test_every_example_is_solved_exactly():
    for example_id in FIXTURES:
        game_type, _, result = _run(example_id)
        assert result.success and is_valid_result(result, game_type), (example_id, result.error_message)
