"""
A number the text leaves out is never invented. The exact solvers refuse and name the gap, the
warnings say what was left out, and the charts do not draw a value nobody gave.
"""

import pytest

from backend.src.api.visualization_builder import build_visualizations
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import ASKS_FOR_NUMBERS, SolverMetadata, SolverResult
from backend.src.solvers.factory import SolverFactory

P1, P2, P3 = "player_1", "player_2", "player_3"
C, D = "Cooperate", "Defect"
DILEMMA = {f"{C}, {C}": (3, 3), f"{C}, {D}": (0, 5), f"{D}, {C}": (5, 0), f"{D}, {D}": (1, 1)}


def context(actions, payoffs, names=("Ana", "Ben", "Cem"), text="They choose.", **extra):
    """`payoffs` maps an outcome to one value per player; None is a value the text leaves out."""
    ids = [P1, P2, P3][:len(actions)]
    return GameContext.model_validate({
        "raw_scenario": text,
        "players": [{"id": i, "label": n} for i, n in zip(ids, names)],
        "actions": dict(zip(ids, actions)),
        "payoffs": [
            {"player": i, "outcome": o, "value": v} for o, vs in payoffs.items() for i, v in zip(ids, vs) if v is not None
        ],
        "timing": "simultaneous", "information": "complete", "confidence": 0.9, **extra,
    })


def solve(ctx, game_type):
    return SolverFactory().solve(ctx, game_type)


def refused(ctx, game_type):
    result = solve(ctx, game_type)
    assert not result.success and result.equilibrium is None and result.bargaining_solution is None
    assert ASKS_FOR_NUMBERS in result.error_message
    assert len(result.error_message) <= 200  # longer messages are cut before the user sees them
    return result.error_message


TABLE_TYPES = [
    GameType.PRISONERS_DILEMMA, GameType.COORDINATION, GameType.CHICKEN, GameType.MATCHING_PENNIES,
    GameType.REPEATED_PRISONERS_DILEMMA, GameType.TIT_FOR_TAT,
]


@pytest.mark.parametrize("game_type", TABLE_TYPES, ids=lambda g: g.value)
def test_a_table_with_one_gap_is_refused_and_names_it(game_type):
    message = refused(context([[C, D]] * 2, {**DILEMMA, f"{D}, {D}": (1, None)}), game_type)
    assert message.startswith("The payoff for Ben is missing when Ana chooses 'Defect' and Ben chooses 'Defect'.")


@pytest.mark.parametrize("game_type", TABLE_TYPES, ids=lambda g: g.value)
def test_the_table_of_one_player_is_not_copied_to_the_other(game_type):
    one_sided = {outcome: (values[0], None) for outcome, values in DILEMMA.items()}
    result = solve(context([[C, D]] * 2, one_sided), game_type)
    assert not result.success and "No payoffs were found for Ben" in result.error_message


def test_long_names_and_choices_keep_the_message_short_enough_to_show():
    long = ["Keep the present arrangement exactly as it has been for years", "Change everything about it at once"]
    names = ("The Association of Neighbours of the Old Town", "The Department of Parks and Public Gardens")
    gap = {f"{a}, {b}": (1, 1) for a in long for b in long}
    gap[f"{long[1]}, {long[0]}"] = (None, None)
    refused(context([long, long], gap, names=names), GameType.PRISONERS_DILEMMA)


def test_a_gap_in_a_game_with_turns_is_refused():
    ctx = context([["Enter", "Stay out"], ["Fight", "Share"]], {
        "Enter, Fight": (-5, -2), "Enter, Share": (4, None), "Stay out, Fight": (0, 8), "Stay out, Share": (0, 8),
    }, timing="sequential")
    message = refused(ctx, GameType.STACKELBERG)
    assert "Ben" in message and "Share" in message


@pytest.mark.parametrize("game_type", [
    GameType.NASH_BARGAINING, GameType.ALTERNATING_OFFERS, GameType.KALAI_SMORODINSKY, GameType.ULTIMATUM_GAME,
], ids=lambda g: g.value)
def test_a_missing_walk_away_value_is_refused(game_type):
    ctx = context([["Agree"]] * 2, {"Deal": (60, 40)}, outside_options={P1: 10})
    assert refused(ctx, game_type) == "What Ben gets without a deal is missing. Add it for an exact answer."


def test_a_walk_away_value_listed_as_no_deal_is_used():
    ctx = context([["Agree"]] * 2, {"Deal": (60, 40), "No deal": (10, 30)})
    split = solve(ctx, GameType.NASH_BARGAINING).bargaining_solution.equilibrium_split
    assert split == pytest.approx({P1: 40, P2: 60})


def test_dividing_a_fixed_amount_says_that_no_deal_counts_as_nothing():
    result = solve(context([["Agree"]] * 2, {"Deal": (60, 40)}), GameType.DIVIDE_DOLLAR)
    assert result.bargaining_solution.equilibrium_split == pytest.approx({P1: 50, P2: 50})
    assert any("does not say what Ana and Ben get without a deal" in w for w in result.warnings)


def test_a_deal_with_only_one_side_filled_in_is_refused():
    ctx = context([["Agree"]] * 2, {"Deal": (60, None)}, outside_options={P1: 10, P2: 30})
    assert 'The payoff of Ben for "Deal" is missing' in refused(ctx, GameType.NASH_BARGAINING)


@pytest.mark.parametrize("game_type", [GameType.COALITION_GAME, GameType.COST_SHARING_GAME], ids=lambda g: g.value)
def test_a_missing_group_value_is_refused(game_type):
    ctx = context([["Join"]] * 3, {
        "Ana": (10, None, None), "Ben": (None, 10, None), "Cem": (None, None, 10),
        "Ana, Ben": (30, None, None), "Ana, Cem": (30, None, None), "Ana, Ben, Cem": (60, None, None),
    })
    assert "The value for Ben and Cem together" in refused(ctx, game_type)


def test_an_all_pay_auction_needs_a_second_value():
    ctx = context([["Bid"]] * 2, {}, information="incomplete", outside_options={P1: 100})
    assert "worth to the others" in refused(ctx, GameType.ALL_PAY_AUCTION)
    assert solve(ctx, GameType.FIRST_PRICE_AUCTION).success  # here the own value is enough


# --------------------------------------------------------------- what the reading leaves out

@pytest.mark.parametrize("values, said", [
    (("x",), "Left out 1 payoff that was not a number ('x')."),
    (("x", "1000 - x"), "Left out 2 payoffs that were not numbers ('x', '1000 - x')."),
    ((None,), "Left out 1 payoff that was not a number."),
])
def test_a_payoff_that_is_not_a_number_is_left_out_with_a_warning(values, said):
    empty = context([[C, D]] * 2, {}).model_dump()
    listed = [{"player": P1, "outcome": f"{C}, {C}", "value": v} for v in (3, *values)]
    ctx = GameContext.model_validate({**empty, "payoffs": listed})
    assert [p.value for p in ctx.payoffs] == [3]
    assert any(w.startswith(said) for w in ctx.coercion_warnings), ctx.coercion_warnings


def test_a_walk_away_value_in_words_is_left_out_with_a_warning():
    ctx = context([["Agree"]] * 2, {}, outside_options={P1: 5, P2: "flexible"})
    assert ctx.outside_options == {P1: 5}
    assert "Ben's alternative to an agreement ('flexible') is not a number, so it was left out." in ctx.coercion_warnings


@pytest.mark.parametrize("amounts, said", [
    ({"own_amount": -20, "threshold": 2}, "what everybody gets once 2 choose 'Help'"),
    ({"own_amount": 10, "crowd_limit": 2}, "what changes when more than 2 choose 'Help'"),
    ({}, "what 'Help' changes for each person"),
])
def test_a_group_rule_without_an_amount_asks_for_it(amounts, said):
    rule = {"counted_action": "Help", "payoffs": [], "amounts": amounts}
    ctx = context([["Help", "Wait"]] * 3, {}, group_payoff_rule=rule)
    asked = [w for w in ctx.coercion_warnings if said in w]
    assert asked and ASKS_FOR_NUMBERS in asked[0], ctx.coercion_warnings


def test_a_price_limit_on_one_side_only_asks_for_the_other():
    limits = {"buyer": P1, "seller": P2, "buyer_max": 500, "seller_min": None}
    ctx = context([["Agree"]] * 2, {}, price_negotiation=limits)
    assert ctx.price_negotiation is None
    assert "The lowest price the seller would accept is missing. Add it for an exact answer." in ctx.coercion_warnings


@pytest.mark.parametrize("costs, said", [
    ([("Skilled", 2)], "The cost of 'Exam' for 'Average' is missing. Add it for an exact answer."),
    ([], "The text gives no cost for any message, so the calculation treats all of them as free."),
])
def test_a_missing_message_cost_is_not_taken_as_free_in_silence(costs, said):
    game = {
        "sender": P1, "receiver": P2,
        "types": [{"name": "Skilled", "prior": 0.5}, {"name": "Average", "prior": 0.5}],
        "amounts": {
            "worth": {"Skilled": 90, "Average": 70}, "response_pay": {"High": 90, "Low": 70},
            "message_cost": [{"type": t, "message": "Exam", "cost": c} for t, c in costs],
        },
    }
    text = "Skilled people are worth 90 and average ones 70. The exam costs skilled people 2."
    ctx = context([["Exam", "None"], ["High", "Low"]], {}, text=text, signaling=game)
    assert said in ctx.coercion_warnings


# ------------------------------------------------------------------------------- the charts

@pytest.mark.parametrize("game_type", list(GameType), ids=lambda g: g.value)
def test_no_chart_puts_a_zero_where_a_payoff_is_missing(game_type):
    """An AI estimate can leave out a player; the drawing must not fill that in either."""
    ctx = context([[C, D]] * 2, {**DILEMMA, f"{C}, {D}": (2, 5), f"{D}, {C}": (5, 2), f"{D}, {D}": (1, None)})
    eq = EquilibriumResult(
        equilibrium_type="nash", strategies={P1: C, P2: D}, payoffs={P1: 7.0}, is_pure_strategy=True,
        stability_explanation="An estimate.",
    )
    solution = SolverResult(
        success=True, solver_name="AI estimate", equilibrium=eq, all_equilibria=[eq],
        metadata=SolverMetadata(solver_type="llm_fallback"),
    )

    def zeros(node, path=""):
        if isinstance(node, dict):
            return [z for k, v in node.items() for z in zeros(v, f"{path}.{k}")]
        if isinstance(node, (list, tuple)):
            return [z for i, v in enumerate(node) for z in zeros(v, f"{path}.{i}")]
        return [path] if isinstance(node, (int, float)) and not isinstance(node, bool) and node == 0 else []

    found = zeros([chart.model_dump() for chart in build_visualizations(game_type.value, ctx, solution)])
    assert not [p for p in found if "payoff" in p.lower() or "value" in p.lower()], found


def test_the_repeated_game_chart_promises_cooperation_only_where_it_can_last():
    def title(text):
        ctx = context([[C, D]] * 2, DILEMMA, text=text)
        charts = build_visualizations("repeated_prisoners_dilemma", ctx, solve(ctx, GameType.REPEATED_PRISONERS_DILEMMA))
        return next(chart.title for chart in charts if chart.type == "timeline")

    assert title("They meet every month with no end in sight.") == "Why cooperation can last"
    assert title("They play exactly 5 rounds.") == "Running totals over the rounds"
