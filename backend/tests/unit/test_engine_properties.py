"""
Property tests for the deterministic engine and a robustness corpus for the classifier.

Solvers are checked against brute force on seeded random games, so they test the
mathematics rather than particular examples; the classifier corpus pins scenarios whose
wording points one way while the payoffs or structure point another.
"""

import itertools
import math
import random

import numpy as np
import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier, _classify_2x2_matrix
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.bargaining import BargainingSolver, estimate_bargaining_power
from backend.src.solvers.cooperative import (
    CharacteristicFunction,
    CooperativeSolver,
    is_in_core,
    shapley_value,
)
from backend.src.solvers.extensive import ExtensiveFormSolver
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.matrix import MatrixGameSolver
from backend.src.solvers.nplayer import NPlayerGameSolver, symmetric_mixed_equilibria
from backend.src.verifiers import EquilibriumVerifier
from backend.src.verifiers.status import VerificationStatus

P1, P2 = "player_1", "player_2"


def _players(n=2):
    return [Player(id=f"player_{i}", label=f"P{i}") for i in range(1, n + 1)]


def matrix_context(u1, u2, a0=None, a1=None, timing="simultaneous",
                   text="Two players choose at the same time.", outside=None):
    a0 = a0 or [f"R{i}" for i in range(len(u1))]
    a1 = a1 or [f"C{j}" for j in range(len(u1[0]))]
    payoffs = []
    for i, ai in enumerate(a0):
        for j, aj in enumerate(a1):
            payoffs.append(Payoff(player=P1, outcome=f"{ai}, {aj}", value=float(u1[i][j])))
            payoffs.append(Payoff(player=P2, outcome=f"{ai}, {aj}", value=float(u2[i][j])))
    return GameContext(
        raw_scenario=text, players=_players(), actions={P1: list(a0), P2: list(a1)},
        payoffs=payoffs, timing=timing, information="complete", outside_options=outside,
        confidence=0.9,
    )


def brute_force_pure_nash(u1, u2):
    n0, n1 = len(u1), len(u1[0])
    return {
        (i, j) for i in range(n0) for j in range(n1)
        if u1[i][j] >= max(u1[k][j] for k in range(n0)) and u2[i][j] >= max(u2[i][k] for k in range(n1))
    }


# --------------------------------------------------------------------------- matrix games

@pytest.mark.parametrize("seed", range(150))
def test_matrix_solver_matches_brute_force_and_verifies(seed):
    rng = random.Random(seed)
    n0, n1 = rng.choice([(2, 2), (2, 3), (3, 2), (3, 3)])
    u1 = [[rng.randint(-5, 5) for _ in range(n1)] for _ in range(n0)]
    u2 = [[rng.randint(-5, 5) for _ in range(n1)] for _ in range(n0)]
    ctx = matrix_context(u1, u2)
    result = MatrixGameSolver().solve(ctx, GameType.PRISONERS_DILEMMA)
    expected = brute_force_pure_nash(u1, u2)
    assert result.success  # every finite game has an equilibrium (mixed if no pure one)
    found = {
        (ctx.actions[P1].index(e.strategies[P1]), ctx.actions[P2].index(e.strategies[P2]))
        for e in result.all_equilibria if e.is_pure_strategy
    }
    assert found == expected
    for eq in result.all_equilibria:
        v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
        assert v.status == VerificationStatus.VERIFIED, (eq.strategies, v.reason)


@pytest.mark.parametrize("seed", range(60))
def test_mixed_equilibrium_makes_opponent_indifferent(seed):
    rng = random.Random(1000 + seed)
    while True:
        u1 = [[rng.randint(-9, 9) for _ in range(2)] for _ in range(2)]
        u2 = [[rng.randint(-9, 9) for _ in range(2)] for _ in range(2)]
        if not brute_force_pure_nash(u1, u2):
            break
    ctx = matrix_context(u1, u2)
    eq = MatrixGameSolver().solve(ctx, GameType.MATCHING_PENNIES).equilibrium
    assert eq.is_pure_strategy is False
    mix1 = [eq.mixed_strategy[P1][a] for a in ctx.actions[P1]]
    mix2 = [eq.mixed_strategy[P2][a] for a in ctx.actions[P2]]
    row_payoffs = [sum(mix2[j] * u1[i][j] for j in range(2)) for i in range(2)]
    col_payoffs = [sum(mix1[i] * u2[i][j] for i in range(2)) for j in range(2)]
    assert row_payoffs[0] == pytest.approx(row_payoffs[1])
    assert col_payoffs[0] == pytest.approx(col_payoffs[1])


def _sym(R, S, T, P):
    return [[R, S], [T, P]], [[R, T], [S, P]]


ORDERINGS = {
    "pd": (3, 0, 5, 1),          # T > R > P > S
    "chicken": (3, 1, 5, 0),     # T > R > S > P
    "stag_hunt": (5, 0, 3, 2),   # R > T > P > S
    "harmony": (5, 3, 4, 1),     # R > T, S > P
}


def test_rock_paper_scissors_mixed_equilibrium():
    """3x3 with no pure equilibrium: support enumeration finds the uniform mix."""
    win = [[0, -1, 1], [1, 0, -1], [-1, 1, 0]]
    lose = [[-x for x in row] for row in win]
    ctx = matrix_context(win, lose, a0=["Rock", "Paper", "Scissors"], a1=["Rock", "Paper", "Scissors"])
    for game_type in (GameType.PRISONERS_DILEMMA, GameType.MATCHING_PENNIES):
        eq = SolverFactory().solve(ctx, game_type).equilibrium
        assert eq.is_pure_strategy is False
        for pid in (P1, P2):
            assert list(eq.mixed_strategy[pid].values()) == pytest.approx([1 / 3] * 3)
        v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
        assert v.status == VerificationStatus.VERIFIED, v.reason


def test_constant_sum_game_is_solved_as_zero_sum():
    """Payoffs always adding to 10 are strategically zero-sum (matching pennies shifted)."""
    u1 = [[6, 4], [4, 6]]
    u2 = [[4, 6], [6, 4]]
    ctx = matrix_context(u1, u2, a0=["Heads", "Tails"], a1=["Heads", "Tails"])
    assert _classify(ctx).game_type == GameType.MATCHING_PENNIES
    result = SolverFactory().solve(ctx, GameType.MATCHING_PENNIES)
    assert result.solver_name == "Zero-Sum Solver"
    assert result.equilibrium.payoffs == pytest.approx({P1: 5.0, P2: 5.0})


def test_zero_sum_label_on_non_zero_sum_payoffs_still_solves():
    u1, u2 = _sym(3, 0, 5, 1)  # a PD the wording called zero-sum
    result = SolverFactory().solve(matrix_context(u1, u2), GameType.MATCHING_PENNIES)
    assert result.success
    assert result.equilibrium.strategies == {"player_1": "R1", "player_2": "C1"}  # mutual defection, the PD equilibrium


@pytest.mark.parametrize("kind", sorted(ORDERINGS))
@pytest.mark.parametrize("scale,shift", [(1, 0), (100, -250), (0.5, 7)])
def test_matrix_classification_invariant_to_relabeling(kind, scale, shift):
    """Ordinal type must not depend on payoff units, action order, or which player is first."""
    R, S, T, P = (scale * x + shift for x in ORDERINGS[kind])
    u1, u2 = _sym(R, S, T, P)
    assert _classify_2x2_matrix(u1, u2) == kind
    swapped_actions = ([row[::-1] for row in u1[::-1]], [row[::-1] for row in u2[::-1]])
    assert _classify_2x2_matrix(*swapped_actions) == kind
    swapped_players = ([list(r) for r in zip(*u2)], [list(r) for r in zip(*u1)])
    assert _classify_2x2_matrix(*swapped_players) == kind


@pytest.mark.parametrize("kind,n_pure", [("pd", 1), ("harmony", 1), ("stag_hunt", 2), ("chicken", 2)])
def test_solver_output_matches_classified_structure(kind, n_pure):
    """The equilibria reported must be the ones the classified type predicts."""
    u1, u2 = _sym(*ORDERINGS[kind])
    ctx = matrix_context(u1, u2, a0=["Cooperate", "Defect"], a1=["Cooperate", "Defect"])
    classified = GameClassifier().classify(ctx.model_dump()).game_type
    assert classified.value == {"pd": "prisoners_dilemma"}.get(kind, kind)
    result = SolverFactory().solve(ctx, classified)
    pure = [e for e in result.all_equilibria if e.is_pure_strategy]
    assert len(pure) == n_pure
    if kind == "pd":
        assert pure[0].strategies == {P1: "Defect", P2: "Defect"}
        assert pure[0].is_pareto_optimal is False  # the dilemma: (C, C) is better for both
    if kind == "harmony":
        assert pure[0].strategies == {P1: "Cooperate", P2: "Cooperate"}
    if kind == "stag_hunt":
        assert {e.strategies[P1] for e in pure} == {"Cooperate", "Defect"}
        assert all(e.strategies[P1] == e.strategies[P2] for e in pure)
    if kind == "chicken":
        assert all(e.strategies[P1] != e.strategies[P2] for e in pure)
    if n_pure == 2:
        assert any(not e.is_pure_strategy for e in result.all_equilibria)  # third, mixed one


@pytest.mark.parametrize("R,S,T,P,game_type,expected", [
    # Grim trigger: (T-R)/(T-P)
    (3, 0, 5, 1, GameType.REPEATED_PRISONERS_DILEMMA, (5 - 3) / (5 - 1)),
    # Tit-for-tat (Axelrod): max((T-R)/(T-P), (T-R)/(R-S))
    (3, 0, 5, 1, GameType.TIT_FOR_TAT, max(2 / 4, 2 / 3)),
    (80, 20, 100, 30, GameType.GRIM_TRIGGER, 20 / 70),
])
def test_repeated_pd_cooperation_threshold(R, S, T, P, game_type, expected):
    u1, u2 = _sym(R, S, T, P)
    ctx = matrix_context(u1, u2, a0=["C", "D"], a1=["C", "D"], timing="repeated")
    result = SolverFactory().solve(ctx, game_type)
    eq = result.equilibrium
    assert eq.equilibrium_type == "repeated_game"
    assert eq.strategies == {P1: "C", P2: "C"}
    assert f"{expected:.2f}" in eq.stability_explanation


def test_repeated_non_pd_stage_game_has_no_cooperation_claim():
    u1, u2 = _sym(*ORDERINGS["stag_hunt"])
    ctx = matrix_context(u1, u2, timing="repeated")
    result = SolverFactory().solve(ctx, GameType.REPEATED_PRISONERS_DILEMMA)
    assert all(e.equilibrium_type != "repeated_game" for e in result.all_equilibria)


# --------------------------------------------------------------------------- sequential games

def brute_force_spe_leader_value(u1, u2):
    """Leader's best induced payoff, follower ties broken in the leader's favor."""
    best = -math.inf
    for i in range(len(u1)):
        top = max(u2[i])
        best = max(best, max(u1[i][j] for j in range(len(u1[i])) if u2[i][j] == top))
    return best


@pytest.mark.parametrize("seed", range(120))
def test_backward_induction_matches_brute_force_and_verifies(seed):
    rng = random.Random(5000 + seed)
    n0, n1 = rng.choice([(2, 2), (2, 3), (3, 2), (3, 3)])
    u1 = [[rng.randint(-4, 4) for _ in range(n1)] for _ in range(n0)]
    u2 = [[rng.randint(-4, 4) for _ in range(n1)] for _ in range(n0)]
    ctx = matrix_context(u1, u2, timing="sequential")
    result = ExtensiveFormSolver().solve(ctx, GameType.STACKELBERG)
    assert result.success
    eq = result.equilibrium
    i = ctx.actions[P1].index(eq.strategies[P1])
    j = ctx.actions[P2].index(eq.strategies[P2])
    assert u2[i][j] == max(u2[i])                      # follower best-replies
    assert eq.payoffs[P1] == brute_force_spe_leader_value(u1, u2)
    v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
    assert v.status == VerificationStatus.VERIFIED, v.reason


def test_commitment_advantage_is_not_flagged_as_nash_violation():
    """
    Leader commits to 'Low' because the follower then plays 'Out'; in the simultaneous
    version 'High' would be a profitable deviation. A Nash check would wrongly fail it.
    """
    u1 = [[2, 4], [3, 1]]  # leader: Low row 0, High row 1; follower: In col 0, Out col 1
    u2 = [[1, 2], [2, 1]]
    ctx = matrix_context(u1, u2, a0=["Low", "High"], a1=["In", "Out"], timing="sequential")
    eq = ExtensiveFormSolver().solve(ctx, GameType.STACKELBERG).equilibrium
    assert eq.strategies == {P1: "Low", P2: "Out"}
    v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
    assert v.status == VerificationStatus.VERIFIED
    assert "Out" in eq.stability_explanation and "In" in eq.stability_explanation


def test_sequential_solver_refuses_to_invent_payoffs():
    ctx = matrix_context([[1, 2], [3, 4]], [[1, 2], [3, 4]], timing="sequential")
    ctx.payoffs = [p for p in ctx.payoffs if p.outcome.startswith("R0")]  # nothing after R1
    result = ExtensiveFormSolver().solve(ctx, GameType.STACKELBERG)
    assert not result.success and "R1" in result.error_message


def test_trust_game_built_from_rules():
    ctx = GameContext(
        raw_scenario="Riley starts with $10 and can send any amount to Morgan. Whatever Riley sends gets tripled.",
        players=_players(), timing="sequential", information="complete", confidence=0.9,
        actions={P1: ["Send $0", "Send $5", "Send $10"], P2: ["Return nothing", "Return half"]},
        payoffs=[],
    )
    result = ExtensiveFormSolver().solve(ctx, GameType.TRUST_GAME)
    assert result.equilibrium.strategies == {P1: "Send $0", P2: "Return nothing"}
    assert result.equilibrium.payoffs == {P1: 10.0, P2: 0.0}


# --------------------------------------------------------------------------- cooperative games

@pytest.mark.parametrize("seed", range(40))
def test_shapley_axioms(seed):
    rng = random.Random(9000 + seed)
    n = rng.choice([2, 3, 4])
    players = [f"p{i}" for i in range(n)]
    v = {frozenset(): 0.0}
    for size in range(1, n + 1):
        for S in itertools.combinations(players, size):
            v[frozenset(S)] = float(rng.randint(0, 20) * size)
    cf = CharacteristicFunction(v)
    phi = shapley_value(cf, players)
    assert sum(phi.values()) == pytest.approx(v[frozenset(players)])  # efficiency
    # Null player: add q who contributes nothing -> gets 0, others unchanged
    v_null = dict(v)
    for S, val in v.items():
        v_null[S | {"q"}] = val
    phi_null = shapley_value(CharacteristicFunction(v_null), players + ["q"])
    assert phi_null["q"] == pytest.approx(0.0)
    for p in players:
        assert phi_null[p] == pytest.approx(phi[p])
    # Additivity: phi(v + w) = phi(v) + phi(w)
    w = {S: float(rng.randint(0, 9)) for S in v}
    w[frozenset()] = 0.0
    phi_w = shapley_value(CharacteristicFunction(w), players)
    phi_vw = shapley_value(CharacteristicFunction({S: v[S] + w[S] for S in v}), players)
    for p in players:
        assert phi_vw[p] == pytest.approx(phi[p] + phi_w[p])


def _coalition_context(values, text, labels=("Ann", "Ben", "Cal")):
    players = [Player(id=f"player_{i+1}", label=l) for i, l in enumerate(labels)]
    payoffs = [Payoff(player="player_1", outcome=outcome, value=val) for outcome, val in values.items()]
    return GameContext(
        raw_scenario=text, players=players, timing="simultaneous", information="complete",
        confidence=0.9, payoffs=payoffs,
        actions={p.id: ["Join", "Alone"] for p in players},
    )


def test_coalition_outcomes_with_names_and_mixed_separators():
    ctx = _coalition_context(
        {"Ann alone": 10, "Ben": 8, "Cal": 6, "Ann + Ben": 25, "Ann & Cal": 20,
         "Ben and Cal": 18, "Ann, Ben and Cal": 40},
        "Three firms form a joint venture.",
    )
    result = CooperativeSolver().solve(ctx, GameType.COALITION_GAME)
    assert result.equilibrium.payoffs == pytest.approx(
        {"player_1": 15.8333, "player_2": 13.8333, "player_3": 10.3333}, abs=1e-3
    )
    assert not result.warnings  # every coalition was read


def test_cost_sharing_payments_add_up_to_the_cost():
    ctx = _coalition_context(
        {"Ann": 30, "Ben": 20, "Cal": 10, "Ann,Ben": 50, "Ann,Cal": 40, "Ben,Cal": 30, "Ann,Ben,Cal": 60},
        "A shared tool costs $45. How should they split the cost?",
    )
    result = CooperativeSolver().solve(ctx, GameType.COST_SHARING_GAME)
    pay = result.equilibrium.payoffs
    assert sum(pay.values()) == pytest.approx(45.0)
    assert all(pay[p] <= v for p, v in {"player_1": 30, "player_2": 20, "player_3": 10}.items())


def test_missing_grand_coalition_fails():
    ctx = _coalition_context({"Ann": 1, "Ben": 1, "Cal": 1}, "Three players.")
    assert not CooperativeSolver().solve(ctx, GameType.COALITION_GAME).success


def test_core_reported_when_shapley_is_unstable():
    # Every pair makes 30 alone but all three only 31: Shapley gives each pair 20.67 < 30
    # (the core is empty, since pairs would need 3 x 30 / 2 = 45 > 31 in total)
    ctx = _coalition_context(
        {"Ann": 0, "Ben": 0, "Cal": 0, "Ann,Ben": 30, "Ann,Cal": 30, "Ben,Cal": 30, "Ann,Ben,Cal": 31},
        "Three partners.",
    )
    result = CooperativeSolver().solve(ctx, GameType.COALITION_GAME)
    assert "not in the core" in result.equilibrium.stability_explanation


# --------------------------------------------------------------------------- N-player games

@pytest.mark.parametrize("seed", range(40))
def test_nplayer_pure_equilibria_match_brute_force(seed):
    rng = random.Random(7000 + seed)
    n = rng.choice([3, 4])
    acts = ["A", "B"]
    f = {(own, k): float(rng.randint(-5, 5)) for own in (0, 1) for k in range(n)}  # k others pick A
    payoffs = []
    profiles = list(itertools.product((0, 1), repeat=n))
    for prof in profiles:
        for i in range(n):
            k = sum(1 for j, a in enumerate(prof) if j != i and a == 0)
            payoffs.append(Payoff(player=f"player_{i+1}", outcome=", ".join(acts[a] for a in prof),
                                  value=f[(prof[i], k)]))
    ctx = GameContext(raw_scenario="Group decision.", players=_players(n), timing="simultaneous",
                      information="complete", confidence=0.9, payoffs=payoffs,
                      actions={f"player_{i}": acts for i in range(1, n + 1)})

    def u(prof, i):
        return f[(prof[i], sum(1 for j, a in enumerate(prof) if j != i and a == 0))]

    expected = {
        prof for prof in profiles
        if all(u(prof, i) >= u(prof[:i] + (1 - prof[i],) + prof[i + 1:], i) for i in range(n))
    }
    result = NPlayerGameSolver().solve(ctx, GameType.PUBLIC_GOODS)
    found = {
        tuple(acts.index(e.strategies[f"player_{i}"]) for i in range(1, n + 1))
        for e in result.all_equilibria if e.is_pure_strategy
    }
    assert found == expected
    for eq in result.all_equilibria:
        if eq.is_pure_strategy:
            assert EquilibriumVerifier().verify_equilibrium(eq, ctx).status == VerificationStatus.VERIFIED


def test_nplayer_symmetric_fill_from_one_ordering():
    """Profiles listed once ("C, C, D") must cover their permutations in a symmetric game."""
    def pay(own, k):  # k = other contributors
        return (k + (1 if own == "C" else 0)) * 10 - (15 if own == "C" else 0)
    payoffs = []
    for n_c in range(4):
        prof = ["C"] * n_c + ["D"] * (3 - n_c)
        for i, own in enumerate(prof):
            k = n_c - (1 if own == "C" else 0)
            payoffs.append(Payoff(player=f"player_{i+1}", outcome=", ".join(prof), value=pay(own, k)))
    ctx = GameContext(raw_scenario="Public goods.", players=_players(3), timing="simultaneous",
                      information="complete", confidence=0.9, payoffs=payoffs,
                      actions={f"player_{i}": ["C", "D"] for i in range(1, 4)})
    result = NPlayerGameSolver().solve(ctx, GameType.PUBLIC_GOODS)
    # Contributing costs 15 and returns 10 to yourself: free riding is dominant
    assert result.equilibrium.strategies == {f"player_{i}": "D" for i in range(1, 4)}


def test_volunteer_mixed_probability_closed_form():
    n, b, c = 4, 60.0, 20.0  # benefit if anyone volunteers, cost of volunteering
    table = {}
    for prof in itertools.product((0, 1), repeat=n):  # 0 = volunteer
        anyone = 0 in prof
        table[prof] = [(b - c) if a == 0 else (b if anyone else 0.0) for a in prof]
    (p,) = symmetric_mixed_equilibria(n, table)
    assert p == pytest.approx(1 - (c / b) ** (1 / (n - 1)), abs=1e-6)


# --------------------------------------------------------------------------- bargaining

@pytest.mark.parametrize("seed", range(40))
def test_bargaining_rational_and_efficient(seed):
    rng = random.Random(3000 + seed)
    d1, d2 = rng.randint(-20, 40), rng.randint(-20, 40)
    deal = rng.randint(0, 150)
    ctx = GameContext(
        raw_scenario="They negotiate a split.", players=_players(), timing="simultaneous",
        information="complete", confidence=0.9, outside_options={P1: d1, P2: d2},
        actions={P1: ["Agree", "Walk"], P2: ["Agree", "Walk"]},
        payoffs=[Payoff(player=P1, outcome="Deal", value=deal * 0.6),
                 Payoff(player=P2, outcome="Deal", value=deal * 0.4)],
        power_dynamics="P1 has more leverage; P2 is under deadline pressure",
    )
    bs = BargainingSolver().solve(ctx, GameType.NASH_BARGAINING).bargaining_solution
    assert 0.4 <= bs.bargaining_power[P1] <= 0.6
    if deal > d1 + d2:
        assert bs.deal_reached
        assert bs.equilibrium_split[P1] >= d1 and bs.equilibrium_split[P2] >= d2
        assert sum(bs.equilibrium_split.values()) == pytest.approx(deal)
        assert EquilibriumVerifier().verify_bargaining(bs).is_valid
    else:
        assert not bs.deal_reached


def test_power_ignores_unattributed_role_words():
    """Old heuristic gave player 1 more power whenever the word 'employer' appeared."""
    ctx = GameContext(
        raw_scenario="Salary negotiation.", players=[Player(id=P1, label="You"), Player(id=P2, label="Acme")],
        actions={P1: ["Ask"], P2: ["Offer"]}, payoffs=[], timing="sequential", information="complete",
        confidence=0.9, power_dynamics="The employer has more leverage than the employee",
    )
    assert estimate_bargaining_power(ctx) == 0.5


def test_ultimatum_proposer_keeps_surplus():
    ctx = GameContext(
        raw_scenario="Take it or leave it: split $100.", players=_players(), timing="sequential",
        information="complete", confidence=0.9, outside_options={P1: 0, P2: 10},
        actions={P1: ["Offer"], P2: ["Accept", "Reject"]},
        payoffs=[Payoff(player=P1, outcome="Accept", value=60), Payoff(player=P2, outcome="Accept", value=40)],
    )
    result = SolverFactory().solve(ctx, GameType.ULTIMATUM_GAME)
    assert result.solver_name == "Bargaining Solver"
    assert result.bargaining_solution.equilibrium_split == pytest.approx({P1: 90.0, P2: 10.0})


# --------------------------------------------------------------------------- classifier corpus

PD = _sym(3, 0, 5, 1)
STAG = _sym(5, 0, 3, 2)
CHICKEN = _sym(3, 1, 5, 0)


def _classify(ctx):
    return GameClassifier().classify(ctx.model_dump())


@pytest.mark.parametrize("name,ctx,expected", [
    ("PD with filled-in outside options and 'deal'",
     matrix_context(*PD, a0=["Cooperate", "Defect"], a1=["Cooperate", "Defect"],
                    text="Two partners can make a deal or cheat on it.", outside={P1: 0.0, P2: 0.0}),
     GameType.PRISONERS_DILEMMA),
    ("PD worded as an alliance",
     matrix_context(*PD, text="Two firms in a partnership and alliance decide whether to share data or hoard it."),
     GameType.PRISONERS_DILEMMA),
    ("stag hunt played every week",
     matrix_context(*STAG, text="Every week two hunters choose stag or hare.", timing="repeated"),
     GameType.STAG_HUNT),
    ("chicken with the aggressive action listed first",
     matrix_context([[0, 5], [1, 3]], [[0, 1], [5, 3]], a0=["Stay", "Swerve"], a1=["Stay", "Swerve"],
                    text="Two drivers head toward each other; each can stay or swerve."),
     GameType.CHICKEN),
    ("repeated PD keeps the repeated type",
     matrix_context(*PD, text="They meet every day, indefinitely, and can cooperate or defect.", timing="repeated"),
     GameType.REPEATED_PRISONERS_DILEMMA),
    ("'forbidden' is not an auction",
     matrix_context(*PD, text="Sharing answers is forbidden; each student can cooperate or defect."),
     GameType.PRISONERS_DILEMMA),
])
def test_payoffs_beat_misleading_wording(name, ctx, expected):
    result = _classify(ctx)
    assert result.game_type == expected, (name, result.reasoning)
    assert result.confidence >= 0.6


def _sequential(text, actions=(["Price high", "Price low"], ["Match", "Undercut"])):
    payoffs = []
    for i, a in enumerate(actions[0]):
        for j, b in enumerate(actions[1]):
            payoffs += [Payoff(player=P1, outcome=f"{a}, {b}", value=float(i + j)),
                        Payoff(player=P2, outcome=f"{a}, {b}", value=float(i * j))]
    return GameContext(raw_scenario=text, players=_players(), timing="sequential", information="complete",
                       confidence=0.9, actions={P1: actions[0], P2: actions[1]}, payoffs=payoffs)


@pytest.mark.parametrize("text,not_expected", [
    ("Firm A sets its price first in the market; then Firm B sees it and responds.", GameType.ENTRY_DETERRENCE),
    ("A manager decides first on the entry-level salary band, then the candidate responds.", GameType.ENTRY_DETERRENCE),
])
def test_market_wording_is_not_entry_deterrence(text, not_expected):
    assert _classify(_sequential(text)).game_type != not_expected


def test_entry_deterrence_still_detected():
    ctx = _sequential(
        "A startup decides whether to enter the market or stay out; the incumbent then fights or accommodates.",
        actions=(["Enter", "Stay out"], ["Fight", "Accommodate"]),
    )
    assert _classify(ctx).game_type == GameType.ENTRY_DETERRENCE


def test_pooling_resources_is_not_job_signaling():
    ctx = GameContext(
        raw_scenario=("Five neighbors pool resources to fund a playground; each can contribute or "
                      "free ride. The city offers a certification for safe playgrounds."),
        players=_players(5), timing="simultaneous", information="complete", confidence=0.9,
        actions={f"player_{i}": ["Contribute", "Free ride"] for i in range(1, 6)}, payoffs=[],
    )
    assert _classify(ctx).game_type == GameType.PUBLIC_GOODS
