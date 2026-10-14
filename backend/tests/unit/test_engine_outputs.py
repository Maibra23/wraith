"""
End-to-end engine regression on every frontend example: classify -> deterministic solve ->
verify, using the real parser output in fixtures/example_contexts.json.

Each expected result was checked by hand against the theory for its game type (the
comment next to it gives the reasoning), so a change here means the engine's answer to a
user-visible example changed. Examples whose parsed context lacks the payoffs a correct
deterministic answer needs are pinned as "falls back" (the hybrid factory then uses the
LLM solver) so the engine never reports invented numbers as verified.
"""

import json
from pathlib import Path

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext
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
    # PD T300 > R200 > P-50 > S-100: skipping dominates
    "friends-move": ({"player_1": "Skip", "player_2": "Skip"}, {"player_1": -50, "player_2": -50}),
    # PD T15 > R10 > P6 > S5
    "two-firms-pricing": ({"player_1": "Price low", "player_2": "Price low"}, {"player_1": 6, "player_2": 6}),
    # PD T12 > R8 > P3 > S2
    "couple-climate": ({"player_1": "Defect", "player_2": "Defect"}, {"player_1": 3, "player_2": 3}),
    # Harmony: preparing pays more whatever the other does
    "teammates-presentation": ({"player_1": "Prepare", "player_2": "Prepare"}, {"player_1": 500, "player_2": 500}),
    # Marcus replies: own share after "Handle" (90 > 85), slack after "Leave" (70 > 40);
    # Priya compares 75 vs 90 and leaves it
    "classmates-project": ({"player_1": "Leave it", "player_2": "Pick up slack"}, {"player_1": 90, "player_2": 70}),
    # MegaTel accommodates after entry (6 > 2); FlowTech compares 4 vs 0 and enters
    "entrant-incumbent": ({"player_1": "Enter", "player_2": "Accommodate"}, {"player_1": 4, "player_2": 6}),
    # Morgan returns nothing at every node, so Riley keeps the $10
    "trust-game": ({"player_1": "Send $0", "player_2": "Return nothing"}, {"player_1": 10, "player_2": 0}),
    # Repeated PD: cooperation sustained by grim trigger when delta >= (T-R)/(T-P)
    "friends-weekend": ({"player_1": "Show up", "player_2": "Show up"}, {"player_1": 80, "player_2": 80}),
    "gas-stations": ({"player_1": "Price high", "player_2": "Price high"}, {"player_1": 5200, "player_2": 5200}),
    # Parsed payoffs: contributing is a best reply when the other three contribute
    "farmers-commons": (
        {f"player_{i}": "Contribute $100" for i in range(1, 5)},
        {f"player_{i}": 200 for i in range(1, 5)},
    ),
    # Independent private values, 5 bidders: bid 500k * 4/5
    "first-price-auction": ({"player_1": "bid 400000.00"}, {"player_1": 400000}),
    # Vickrey: bid your value
    "second-price-auction": ({"player_1": "bid 45000.00"}, {"player_1": 45000}),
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


def test_repeated_examples_report_cooperation_threshold():
    # Jordan/Casey: T=100, R=80, P=30 -> (100-80)/(100-30) = 0.29
    _, _, weekend = _run("friends-weekend")
    assert "0.29" in weekend.equilibrium.stability_explanation
    # Gas stations: T=8400, R=5200, P=2100 -> 3200/6300 = 0.51
    _, _, gas = _run("gas-stations")
    assert "0.51" in gas.equilibrium.stability_explanation
    # The one-round equilibrium is still reported
    assert {"player_1": "Bail", "player_2": "Bail"} in [e.strategies for e in weekend.all_equilibria]


def test_volunteer_dilemma_mixed_and_pure_equilibria():
    _, _, result = _run("classmates-volunteer")
    assert result.success
    # Lead with the actionable answer: agree that exactly one of the three volunteers
    lead = result.equilibrium
    assert lead.is_pure_strategy and list(lead.strategies.values()).count("Volunteer") == 1
    assert "agrees in advance" in lead.stability_explanation and "1 of 3 choose 'Volunteer'" in lead.stability_explanation
    # The symmetric mixed one stays listed. Volunteer pays 40 for sure; waiting pays 60 unless
    # nobody volunteers: 40 = 60 * (1 - (1-p)^2)  ->  p = 1 - sqrt(1/3)
    mixed = next(e for e in result.all_equilibria if not e.is_pure_strategy)
    assert "42%" in mixed.strategies["player_1"]
    assert mixed.payoffs["player_1"] == pytest.approx(40.0)
    pure = [e for e in result.all_equilibria if e.is_pure_strategy]
    assert len(pure) == 3  # exactly one volunteer, any of the three
    assert all(list(e.strategies.values()).count("Volunteer") == 1 for e in pure)


def test_all_pay_contest_complete_information():
    _, _, result = _run("all-pay-contest")
    eq = result.equilibrium
    # Values 100k / 90k / 80k known to all: NexGen mixes on [0, 90k] (expected bid 45k),
    # Omega stays out 10% of the time (expected bid 40.5k), Delta stays out
    assert eq.payoffs == pytest.approx({"player_1": 45000, "player_2": 40500, "player_3": 0})
    assert "10%" in eq.strategies["player_2"]


@pytest.mark.parametrize("example_id,payments", [
    # Values 35/30/25, cost 50: surplus game v(12)=15, v(13)=10, v(23)=5, v(123)=40
    ("classmates-cost-share", {"player_1": 19.1667, "player_2": 16.6667, "player_3": 14.1667}),
    # Values 20/15/10, cost 40: only the full group has surplus (5), split equally
    ("three-friends-subscription", {"player_1": 18.3333, "player_2": 13.3333, "player_3": 8.3333}),
])
def test_cost_sharing_examples_split_the_cost(example_id, payments):
    _, _, result = _run(example_id)
    assert result.equilibrium.payoffs == pytest.approx(payments, abs=1e-3)
    assert sum(result.equilibrium.payoffs.values()) == pytest.approx(
        50.0 if example_id == "classmates-cost-share" else 40.0
    )


def test_joint_venture_shapley_in_core():
    _, _, result = _run("coalition-joint-venture")
    assert result.equilibrium.payoffs == pytest.approx(
        {"player_1": 15.8333, "player_2": 13.8333, "player_3": 10.3333}, abs=1e-3
    )
    assert "in the core" in result.equilibrium.stability_explanation
    assert "not in the core" not in result.equilibrium.stability_explanation


@pytest.mark.parametrize("example_id,split,terms", [
    # BATNA 0/0, best agreement worth 230 -> equal halves
    ("couple-gift-card", {"player_1": 115, "player_2": 115}, None),
    # Net value 150, BATNAs 0 and 50 -> each gets BATNA + 50
    ("roommate-couch", {"player_1": 50, "player_2": 100}, None),
    # Productivity 110k; BATNAs 80k and -10k -> surplus 40k, salary 100k
    ("salary-negotiation", {"player_1": 100000, "player_2": 10000}, None),
    # Alternative price 108k vs cost 95k -> deal zone 13k, price 101.5k
    ("vendor-contract", {"player_1": 6500, "player_2": 6500}, "101,500"),
])
def test_bargaining_examples(example_id, split, terms):
    _, _, result = _run(example_id)
    bs = result.bargaining_solution
    assert bs.deal_reached
    assert bs.equilibrium_split == pytest.approx({k: float(v) for k, v in split.items()})
    assert bs.bargaining_power == {"player_1": 0.5, "player_2": 0.5}
    assert EquilibriumVerifier().verify_bargaining(bs).is_valid
    if terms:
        assert terms in bs.terms


@pytest.mark.parametrize("example_id", ["cheap-talk-party", "job-signaling", "roommates-internet"])
def test_incomplete_examples_fall_back_instead_of_inventing_payoffs(example_id):
    """These parses lack payoffs a correct answer needs; the hybrid factory uses the LLM."""
    game_type, _, result = _run(example_id)
    assert not is_valid_result(result, game_type)
    assert result.error_message


def test_every_example_is_covered():
    covered = set(EQUILIBRIA) | {
        "friends-weekend", "classmates-volunteer", "all-pay-contest", "classmates-cost-share",
        "three-friends-subscription", "coalition-joint-venture", "couple-gift-card",
        "roommate-couch", "salary-negotiation", "vendor-contract", "cheap-talk-party",
        "job-signaling", "roommates-internet",
    }
    assert covered == set(FIXTURES)
