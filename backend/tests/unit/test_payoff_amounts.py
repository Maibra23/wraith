"""
"LLM for language, code for math": the parse can list the scenario's amounts and code builds the
payoff table. Covers the two misreadings found in the 14 Oct live test (parking, streetlights).
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext
from backend.src.solvers.factory import SolverFactory


def _base(players, actions, **extra):
    return {
        "raw_scenario": "test",
        "players": [{"id": pid, "label": label} for pid, label in players],
        "actions": actions,
        "payoffs": [],
        "timing": "simultaneous",
        "information": "complete",
        "confidence": 0.9,
        **extra,
    }


# Each sentence of the parking scenario is one amount
PARKING_COMPONENTS = [
    {"player": "player_1", "amount": -6, "when": {"player_1": "Pay"}, "label": "parking fee"},
    {"player": "player_2", "amount": 6, "when": {"player_1": "Pay"}, "label": "fee received"},
    {"player": "player_1", "amount": -40, "when": {"player_1": "Evade", "player_2": "Check"}, "label": "ticket"},
    {"player": "player_2", "amount": 40, "when": {"player_1": "Evade", "player_2": "Check"}, "label": "ticket income"},
    {"player": "player_2", "amount": -10, "when": {"player_2": "Check"}, "label": "cost of checking"},
]


def _parking(components):
    return GameContext.model_validate(_base(
        [("player_1", "Driver"), ("player_2", "City")],
        {"player_1": ["Pay", "Evade"], "player_2": ["Check", "Don't check"]},
        payoff_components=components,
    ))


def test_components_build_every_cell_including_the_shared_cost():
    ctx = _parking(PARKING_COMPONENTS)
    table = {(p.outcome, p.player): p.value for p in ctx.payoffs}
    assert table[("Pay, Check", "player_2")] == -4  # the cell the model misread as +6
    assert table[("Pay, Check", "player_1")] == -6
    assert table[("Evade, Check", "player_2")] == 30
    assert table[("Evade, Don't check", "player_1")] == 0
    assert len(ctx.payoffs) == 8 and ctx.payoff_components is None


def test_components_lead_to_the_correct_mixed_answer():
    ctx = _parking(PARKING_COMPONENTS)
    gt = GameClassifier().classify(ctx.model_dump()).game_type
    assert gt == GameType.MATCHING_PENNIES  # outguessing: no stable single choice
    mix = SolverFactory().solve(ctx, gt).equilibrium.mixed_strategy
    assert mix["player_1"]["Pay"] == pytest.approx(0.75) and mix["player_2"]["Check"] == pytest.approx(0.15)


def test_action_names_match_case_insensitively():
    shouty = [dict(c, when={k: v.upper() for k, v in c["when"].items()}) for c in PARKING_COMPONENTS]
    assert {(p.outcome, p.value) for p in _parking(shouty).payoffs} == {
        (p.outcome, p.value) for p in _parking(PARKING_COMPONENTS).payoffs}


def test_partial_or_invalid_components_are_ignored_not_trusted():
    # The city has no amount at all: its payoffs would all be 0, so the list is not used
    only_driver = [c for c in PARKING_COMPONENTS if c["player"] == "player_1"]
    assert _parking(only_driver).payoffs == []
    # Unknown actions and non-numeric amounts are skipped; the rest still covers both players
    noisy = PARKING_COMPONENTS + [
        {"player": "player_2", "amount": 99, "when": {"player_2": "Bribe"}},
        {"player": "player_1", "amount": "x", "when": {}},
    ]
    assert {(p.outcome, p.player, p.value) for p in _parking(noisy).payoffs} == {
        (p.outcome, p.player, p.value) for p in _parking(PARKING_COMPONENTS).payoffs}


def test_explicit_payoffs_win_when_no_components():
    ctx = GameContext.model_validate(_base(
        [("player_1", "A"), ("player_2", "B")],
        {"player_1": ["X", "Y"], "player_2": ["X", "Y"]},
        payoffs=[{"player": "player_1", "outcome": "X, X", "value": 3}],
    ))
    assert [(p.outcome, p.value) for p in ctx.payoffs] == [("X, X", 3.0)]


def _streetlights(threshold=3):
    players = [(f"player_{i}", f"Neighbor {i}") for i in range(1, 6)]
    return GameContext.model_validate(_base(
        players,
        {pid: ["Go", "Stay"] for pid, _ in players},
        group_payoff_rule={
            "counted_action": "go",
            "payoffs": [],
            "amounts": {"own_amount": -20, "threshold": threshold, "threshold_amount": 100},
        },
    ))


def test_group_amounts_build_the_threshold_rule():
    rule = _streetlights().group_payoff_rule
    go = {e.total: e.value for e in rule.payoffs if e.action == "Go"}
    stay = {e.total: e.value for e in rule.payoffs if e.action == "Stay"}
    # Going with fewer than 3 in total costs the evening for nothing (the misread had 80 here)
    assert go == {1: -20, 2: -20, 3: 80, 4: 80, 5: 80}
    assert stay == {0: 0, 1: 0, 2: 0, 3: 100, 4: 100}
    assert rule.counted_action == "Go" and rule.amounts is None


def test_group_amounts_give_the_coordination_answer():
    ctx = _streetlights()
    gt = GameClassifier().classify(ctx.model_dump()).game_type
    result = SolverFactory().solve(ctx, gt)
    lead = result.equilibrium
    assert lead.is_pure_strategy and list(lead.strategies.values()).count("Go") == 3
    # Nobody going is stable too (one person alone can't reach the threshold)
    assert any(set(e.strategies.values()) == {"Stay"} for e in result.all_equilibria)


def test_linear_public_good_from_amounts():
    """Five coworkers put in $10; the pot is doubled and split five ways: 10*2/5 = 4 per contributor."""
    players = [(f"player_{i}", f"Coworker {i}") for i in range(1, 6)]
    ctx = GameContext.model_validate(_base(
        players, {pid: ["Contribute", "Skip"] for pid, _ in players},
        group_payoff_rule={"counted_action": "Contribute", "payoffs": [],
                           "amounts": {"own_amount": -10, "per_count_amount": 4}},
    ))
    values = {(e.action, e.total): e.value for e in ctx.group_payoff_rule.payoffs}
    assert values[("Contribute", 5)] == 10 and values[("Skip", 4)] == 16 and values[("Contribute", 1)] == -6


def test_threshold_zero_means_no_threshold():
    """Models write threshold 0 for 'no threshold'; the rule must survive (live public-goods parse)."""
    players = [(f"player_{i}", f"Coworker {i}") for i in range(1, 6)]
    ctx = GameContext.model_validate(_base(
        players, {pid: ["Contribute $10", "Contribute $0"] for pid, _ in players},
        group_payoff_rule={"counted_action": "Contribute $10",
                           "amounts": {"own_amount": -10, "per_count_amount": 4, "threshold": 0, "threshold_amount": 0}},
    ))
    assert ctx.group_payoff_rule is not None
    values = {(e.action, e.total): e.value for e in ctx.group_payoff_rule.payoffs}
    assert values[("Contribute $10", 1)] == -6 and values[("Contribute $0", 0)] == 0


@pytest.mark.parametrize("text, sharing", [
    ("Three friends split the cost of a $50 subscription fairly.", True),
    ("Four towns want a shared plant. How should they split the $12M fairly?", True),
    ("Two firms form a joint venture and must divide the profits.", True),
    ("I park downtown. Paying costs $6 a day; a ticket is $40.", False),
    ("If more people help, the work gets split and costs less for each volunteer.", False),
])
def test_amounts_instructions_are_left_out_for_cost_sharing(text, sharing):
    """Measured live: the amounts instructions pull cost-splitting scenarios away from coalition values."""
    from backend.src.llm.prompts.parse import ParsePrompt

    prompt = ParsePrompt().format(scenario=text)
    assert ("payoff_components" not in prompt) == sharing
    assert "[AMOUNTS]" not in prompt and "[/AMOUNTS]" not in prompt
