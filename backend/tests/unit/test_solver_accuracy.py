"""
Solver results checked against values worked out by hand or by formula, for the cases in which an
exact answer used to be wrong: repeated games, unequal groups, large groups, alternating offers,
auctions with unlisted bidders, voting rules and ties.
"""

import itertools

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.solvers.matrix import stated_game_length
from backend.src.solvers.nplayer import symmetric_mixed_equilibria
from backend.tests.unit.test_missing_numbers import C, D, DILEMMA, P1, P2, P3, context, solve


def dilemma(T, R, P, S, text="We meet every week."):
    values = {f"{C}, {C}": (R, R), f"{C}, {D}": (S, T), f"{D}, {C}": (T, S), f"{D}, {D}": (P, P)}
    return context([[C, D]] * 2, values, text=text, timing="repeated")


def lasting(result):
    return [e for e in result.all_equilibria if e.equilibrium_type == "repeated_game"]


# ------------------------------------------------------------------------- repeated games

@pytest.mark.parametrize("game_type", [GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT], ids=lambda g: g.value)
def test_tit_for_tat_is_stable_only_when_a_discount_factor_below_one_is_enough(game_type):
    # max((T-R)/(T-P), (T-R)/(R-S)) is 2/3 for 5, 3, 1, 0 but 4/2 = 2 for 10, 6, 5, 4
    assert lasting(solve(dilemma(5, 3, 1, 0), game_type))
    hopeless = solve(dilemma(10, 6, 5, 4), game_type)
    assert hopeless.success and not lasting(hopeless)
    assert any("cannot keep 'Cooperate' stable" in w for w in hopeless.warnings)


def test_grim_trigger_threshold():
    # (T-R)/(T-P) = 2/4
    [eq] = lasting(solve(dilemma(5, 3, 1, 0), GameType.GRIM_TRIGGER))
    assert "50%" in eq.stability_explanation and eq.payoffs == {P1: 3, P2: 3}


@pytest.mark.parametrize("text, length", [
    ("We play exactly 5 rounds and then never meet again.", "exactly 5 rounds"),
    ("It is a 10-round game.", "10-round"),
    ("The game is repeated 8 times.", "repeated 8 times"),
    ("We share a stall for the next three years.", "for the next three years"),
    ("We play at least 5 rounds.", None),
    ("In the last 5 rounds Sam cooperated.", None),
    ("We meet three times a week.", None),
    ("We play 10 rounds, but nobody knows when it ends.", None),
    ("The two shops compete indefinitely.", None),
])
def test_a_known_last_round_rules_out_lasting_cooperation(text, length):
    found = stated_game_length(text)
    assert (found is None) if length is None else (found and found in length or length in found), found
    result = solve(dilemma(5, 3, 1, 0, text), GameType.REPEATED_PRISONERS_DILEMMA)
    assert result.success and bool(lasting(result)) == (length is None)
    if length:
        assert result.equilibrium.strategies == {P1: D, P2: D}
        assert any("known last round" in w for w in result.warnings)


# ---------------------------------------------------------------------------------- groups

def test_two_volunteers_with_different_costs_have_different_chances():
    # The road is worth 10 to both; volunteering costs Ana 2 and Ben 5. Each makes the other
    # indifferent: Ben volunteers with 1 - 2/10 and Ana with 1 - 5/10.
    ctx = context([["Volunteer", "Wait"]] * 2, {
        "Volunteer, Volunteer": (8, 5), "Volunteer, Wait": (8, 10), "Wait, Volunteer": (10, 5), "Wait, Wait": (0, 0),
    })
    result = solve(ctx, GameType.VOLUNTEER_DILEMMA)
    [mixed] = [e for e in result.all_equilibria if not e.is_pure_strategy]
    assert mixed.mixed_strategy[P1]["Volunteer"] == pytest.approx(0.5)
    assert mixed.mixed_strategy[P2]["Volunteer"] == pytest.approx(0.8)


def test_three_unequal_players_get_no_shared_probability():
    values = {}
    for prof in itertools.product(("Volunteer", "Wait"), repeat=3):
        done = "Volunteer" in prof
        values[", ".join(prof)] = tuple(10 * done - cost * (a == "Volunteer") for a, cost in zip(prof, (2, 5, 8)))
    result = solve(context([["Volunteer", "Wait"]] * 3, values), GameType.VOLUNTEER_DILEMMA)
    assert result.success and len(result.all_equilibria) == 3
    assert all(e.is_pure_strategy for e in result.all_equilibria)


@pytest.mark.parametrize("size, cost", [(20, 0.3), (100, 0.8), (1000, 0.5)])
def test_volunteers_dilemma_formula_holds_in_large_groups(size, cost):
    ctx = context([["Help", "Wait"]] * 3, {}, group_payoff_rule={
        "counted_action": "Help", "group_size": size, "payoffs": [],
        "amounts": {"own_amount": -cost, "threshold": 1, "threshold_amount": 1},
    })
    result = solve(ctx, GameType.VOLUNTEER_DILEMMA)
    chances = [m["Help"] for e in result.all_equilibria if e.mixed_strategy for m in e.mixed_strategy.values()]
    assert chances and chances[0] == pytest.approx(1 - cost ** (1 / (size - 1)), rel=1e-6)


def test_a_group_game_in_which_nothing_matters_has_no_special_probability():
    flat = {p: [5.0] * 3 for p in itertools.product((0, 1), repeat=3)}
    assert symmetric_mixed_equilibria(3, flat) == []


# ---------------------------------------------------------------------- alternating offers

@pytest.mark.parametrize("text, walk_away, ana, ben", [
    ("Both have a discount factor of 0.9.", (0, 0), 100 / 1.9, 90 / 1.9),
    ("The pie shrinks by 10% each round.", (0, 0), 100 / 1.9, 90 / 1.9),
    ("Discount factors are 0.9 and 0.8.", (0, 0), 20 / 0.28, 8 / 0.28),
    ("Ana has a discount factor of 0.9 and Ben has 0.8.", (10, 20), 60, 40),
    ("Both have a discount factor of 0.9. Ben offers first.", (0, 0), 90 / 1.9, 100 / 1.9),
    ("Ben's discount factor is 0.8 and Ana's is 0.9. Ben goes first.", (0, 0), 100 - 10 / 0.28, 10 / 0.28),
    ("The discount factor is 1.", (0, 0), 50, 50),
    ("They ask for a 10% discount on 0.5 kg.", (0, 0), 50, 50),
])
def test_alternating_offers_follow_the_rubinstein_formula(text, walk_away, ana, ben):
    """The first side gets (1 - d2) / (1 - d1 * d2) of the gain above both walk-away values."""
    ctx = context([["Agree"]] * 2, {"Deal": (60, 40)}, text=f"Ana and Ben split $100. {text}",
                  outside_options=dict(zip((P1, P2), walk_away)), timing="sequential")
    result = solve(ctx, GameType.ALTERNATING_OFFERS)
    assert result.bargaining_solution.equilibrium_split == pytest.approx({P1: ana, P2: ben})


def test_the_user_owns_the_discount_factor_called_mine():
    text = "Sam's discount factor is 0.8 and mine is 0.9. Sam goes first."
    ctx = context([["Agree"]] * 2, {"Deal": (60, 40)}, names=("You", "Sam"), text=text,
                  outside_options={P1: 0, P2: 0}, timing="sequential")
    split = solve(ctx, GameType.ALTERNATING_OFFERS).bargaining_solution.equilibrium_split
    assert split == pytest.approx({P1: 100 - 10 / 0.28, P2: 10 / 0.28})


def test_unstated_patience_is_said_to_be_an_assumption():
    ctx = context([["Agree"]] * 2, {"Deal": (60, 40)}, text="They take turns.", outside_options={P1: 0, P2: 0})
    result = solve(ctx, GameType.ALTERNATING_OFFERS)
    assert any("does not give the cost of waiting" in w for w in result.warnings)


# -------------------------------------------------------------------------------- auctions

@pytest.mark.parametrize("text, bidders", [
    ("A sealed auction with 10 bidders.", 10),
    ("I bid against four other buyers.", 5),
    ("There are 7 of us.", 7),
    ("A sealed auction for a chair with 4 legs.", 2),
    ("A sealed auction.", 2),
])
def test_first_price_bid_uses_the_number_of_bidders_in_the_text(text, bidders):
    ctx = context([["Bid"]] * 2, {}, text=f"{text} It is worth $100 to me.", information="incomplete",
                  outside_options={P1: 100})
    result = solve(ctx, GameType.FIRST_PRICE_AUCTION)
    assert result.equilibrium.strategies[P1].startswith(f"bid {100 * (bidders - 1) / bidders:.2f}")


# ---------------------------------------------------------------------------------- voting

def shapley_by_counting(shares, needed):
    """Share of the voting orders in which each member's vote decides."""
    orders = list(itertools.permutations(range(len(shares))))
    wins = [0] * len(shares)
    for order in orders:
        total = 0
        for i in order:
            total += shares[i]
            if needed(total):
                wins[i] += 1
                break
    return [w / len(orders) for w in wins]


@pytest.mark.parametrize("rule, needed", [
    ("A simple majority decides.", lambda s: s > 50),
    ("A two-thirds majority is needed.", lambda s: s >= 200 / 3),
    ("A motion needs three quarters of the votes.", lambda s: s >= 75),
    ("A motion needs at least 67%.", lambda s: s >= 67),
    ("The decision must be unanimous.", lambda s: s >= 100),
])
def test_voting_power_follows_the_rule_in_the_text(rule, needed):
    ctx = context([["Yes", "No"]] * 3, {}, text=f"Ana holds 45%, Ben holds 35% and Cem holds 20% of the votes. {rule}")
    result = solve(ctx, GameType.VOTING_GAME)
    assert result.success, result.error_message
    power = [result.equilibrium.payoffs[p] for p in (P1, P2, P3)]
    assert power == pytest.approx(shapley_by_counting((45, 35, 20), needed))


# -------------------------------------------------------------------------- ties in a table

def test_ties_are_not_called_a_dominant_strategy():
    weak = {f"{C}, {C}": (3, 3), f"{C}, {D}": (0, 3), f"{D}, {C}": (3, 0), f"{D}, {D}": (0, 0)}
    flat = {outcome: (1, 1) for outcome in DILEMMA}
    note = solve(context([[C, D]] * 2, flat), GameType.COORDINATION).equilibrium.stability_explanation
    assert "the same payoff from every choice" in note and "dominant" not in note
    note = solve(context([[C, D]] * 2, weak), GameType.COORDINATION).equilibrium.stability_explanation
    assert "Both players play a dominant strategy" not in note
    note = solve(context([[C, D]] * 2, DILEMMA), GameType.PRISONERS_DILEMMA).equilibrium.stability_explanation
    assert "Both players play a dominant strategy." in note
