"""
Visualizations must show what the solver computed, labelled correctly for the game type.

Each test pins a problem found by rendering every game type on the results page: the
equilibrium labelled "Best outcome", only one of several equilibria marked, trees drawn
from the raw parse with empty leaves, bids titled as payoffs, a 3-player matrix showing
40/40 in every cell, the agreement point drawn off its own frontier, and so on.
"""

import json
from pathlib import Path

import pytest

from backend.src.api.visualization_builder import build_visualizations
from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.factory import SolverFactory

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "example_contexts.json").read_text(encoding="utf-8")
)


def _viz(context: GameContext, game_type: GameType = None):
    game_type = game_type or GameClassifier().classify(context.model_dump()).game_type
    solution = SolverFactory().solve(context, game_type)
    return {v.title: v for v in build_visualizations(game_type.value, context, solution)}


def _example(example_id: str):
    return _viz(GameContext(**FIXTURES[example_id]))


def _matrix_ctx(u1, u2, actions, timing="simultaneous"):
    pays = []
    for i, a in enumerate(actions):
        for j, b in enumerate(actions):
            pays += [Payoff(player="player_1", outcome=f"{a}, {b}", value=u1[i][j]),
                     Payoff(player="player_2", outcome=f"{a}, {b}", value=u2[i][j])]
    return GameContext(
        raw_scenario="Two drivers; each swerves or stays.", players=[Player(id="player_1", label="Alex"), Player(id="player_2", label="Sam")],
        actions={"player_1": actions, "player_2": actions}, payoffs=pays, timing=timing,
        information="complete", confidence=0.9,
    )


def test_prisoners_dilemma_marks_equilibrium_not_best_outcome():
    viz = _example("friends-move")["Payoff Matrix"]
    marks = viz.data["equilibria"]
    assert marks == [{"row": 1, "col": 1, "label": "Equilibrium"}]  # (Skip, Skip)
    assert "best" not in json.dumps(viz.model_dump()).lower()


def test_every_equilibrium_is_marked_and_no_arbitrary_payoff_bar():
    ctx = _matrix_ctx([[0, -1], [1, -10]], [[0, 1], [-1, -10]], ["Swerve", "Stay"])
    vizs = _viz(ctx, GameType.CHICKEN)
    marks = vizs["Payoff Matrix"].data["equilibria"]
    assert {(m["row"], m["col"]) for m in marks} == {(0, 1), (1, 0)}
    assert not any(v.type == "bar" for v in vizs.values())


def test_repeated_game_separates_one_round_and_repeated_play():
    vizs = _example("gas-stations")
    labels = {m["label"] for m in vizs["One-round payoffs"].data["equilibria"]}
    assert labels == {"Sustained by repetition", "One-round equilibrium"}
    timeline = vizs["Why cooperation can last"].data
    assert timeline["players"] == ["Both keep cooperating", "Cheat once, then both defect", "Both always defect"]
    r1, r10 = timeline["rounds"][0], timeline["rounds"][-1]
    assert r1["Cheat once, then both defect"] > r1["Both keep cooperating"]   # cheating wins round 1
    assert r10["Both keep cooperating"] > r10["Cheat once, then both defect"]  # and loses over time


def test_group_game_shows_incentives_from_the_full_table():
    vizs = _example("classmates-volunteer")
    chart = vizs["Your payoff by what the others do"].data
    volunteer, wait = (s["values"] for s in chart["series"])
    assert volunteer == [40, 40, 40]
    assert wait == [0, 60, 60]  # waiting only pays once someone else volunteers
    assert "Payoff Matrix" not in vizs  # the old 2-player slice showed 40/40 in every cell


def test_entry_tree_uses_solver_payoffs_and_follows_the_equilibrium():
    tree = _example("coffee-truck")["Game Tree"].data
    leaves = [n for n in tree["nodes"] if n["is_terminal"]]
    assert tree["payoff_order"] == ["You", "Cart Owner"]
    path = [e["action"] for e in tree["edges"] if e["is_equilibrium_path"]]
    assert path == ["Show up", "Live with it"]
    assert {"You": 800.0, "Cart Owner": 1200.0} in [n["payoffs"] for n in leaves]
    assert all(n.get("payoffs") for n in leaves)


def test_trust_tree_shows_why_not_to_invest():
    tree = _example("friend-business")["Game Tree"].data
    leaves = [n for n in tree["nodes"] if n["is_terminal"]]
    assert all(n["payoffs"] for n in leaves)
    path = [e["action"] for e in tree["edges"] if e["is_equilibrium_path"]]
    assert path[0] == "Do not invest"


def test_bargaining_agreement_lies_on_the_frontier():
    data = _example("salary-negotiation")["Bargaining Space"].data
    (x1, y1), (x2, y2) = [(p["x"], p["y"]) for p in data["frontier_points"]]
    sx, sy = data["solution_point"]["x"], data["solution_point"]["y"]
    assert (sx - x1) * (y2 - y1) == pytest.approx((sy - y1) * (x2 - x1))  # collinear
    assert x1 <= sx <= x2


def test_auction_bars_are_titled_as_bids():
    assert "Expected bids" in _example("all-pay-contest")
    assert "Equilibrium bids" in _example("first-price-auction")


def test_cost_split_total_is_called_a_cost():
    data = _example("shared-taxi")["Fair Cost Split"].data
    assert data["total_label"] == "Total cost"
    assert data["grand_coalition_value"] == pytest.approx(50.0)
    assert [p["value"] for p in data["players"]] == pytest.approx([10.0, 15.0, 25.0])


def test_zero_payoff_bars_are_not_drawn():
    ctx = _matrix_ctx([[-1, 1], [1, -1]], [[1, -1], [-1, 1]], ["Left", "Right"])
    vizs = _viz(ctx, GameType.MATCHING_PENNIES)
    assert not any(v.type == "bar" for v in vizs.values())  # expected payoffs are 0 and 0
    assert "Mixed Strategy Profile" in vizs
