"""
Unit tests for cooperative solver (CharacteristicFunction, shapley_value, is_in_core, CooperativeSolver).
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.cooperative import (
    CharacteristicFunction,
    CooperativeSolver,
    is_in_core,
    shapley_value,
)


def _three_player_char_func() -> CharacteristicFunction:
    """A=100, B=80, C=60, AB=250, AC=200, BC=180, ABC=400."""
    return CharacteristicFunction(
        values={
            frozenset(): 0.0,
            frozenset({"A"}): 100.0,
            frozenset({"B"}): 80.0,
            frozenset({"C"}): 60.0,
            frozenset({"A", "B"}): 250.0,
            frozenset({"A", "C"}): 200.0,
            frozenset({"B", "C"}): 180.0,
            frozenset({"A", "B", "C"}): 400.0,
        }
    )


class TestCharacteristicFunction:
    def test_getitem(self):
        cf = CharacteristicFunction(values={frozenset({"A"}): 10.0})
        assert cf[frozenset()] == 0.0
        assert cf[frozenset({"A"})] == 10.0
        assert cf[frozenset({"B"})] == 0.0

    def test_from_context_comma_separated_outcomes(self):
        ctx = GameContext(
            raw_scenario="",
            players=[
                Player(id="A", label="A"),
                Player(id="B", label="B"),
            ],
            actions={"A": ["x"], "B": ["y"]},
            payoffs=[
                Payoff(player="A", outcome="A", value=100.0),
                Payoff(player="A", outcome="B", value=80.0),
                Payoff(player="A", outcome="A,B", value=250.0),
            ],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        cf = CharacteristicFunction.from_context(ctx)
        assert cf[frozenset()] == 0.0
        assert cf[frozenset({"A"})] == 100.0
        assert cf[frozenset({"B"})] == 80.0
        assert cf[frozenset({"A", "B"})] == 250.0


class TestShapleyThreePlayers:
    def test_shapley_three_players(self):
        cf = _three_player_char_func()
        players = ["A", "B", "C"]
        allocation = shapley_value(cf, players)
        assert len(allocation) == 3
        assert allocation["A"] + allocation["B"] + allocation["C"] == pytest.approx(400.0)
        assert allocation["A"] >= 0 and allocation["B"] >= 0 and allocation["C"] >= 0


class TestShapleySymmetric:
    def test_shapley_symmetric(self):
        # Symmetric 3-player: v(empty)=0, v(any singleton)=10, v(any pair)=30, v(grand)=60
        cf = CharacteristicFunction(
            values={
                frozenset(): 0.0,
                frozenset({"P1"}): 10.0,
                frozenset({"P2"}): 10.0,
                frozenset({"P3"}): 10.0,
                frozenset({"P1", "P2"}): 30.0,
                frozenset({"P1", "P3"}): 30.0,
                frozenset({"P2", "P3"}): 30.0,
                frozenset({"P1", "P2", "P3"}): 60.0,
            }
        )
        players = ["P1", "P2", "P3"]
        allocation = shapley_value(cf, players)
        assert allocation["P1"] == pytest.approx(allocation["P2"])
        assert allocation["P2"] == pytest.approx(allocation["P3"])
        assert allocation["P1"] == pytest.approx(20.0)
        assert allocation["P1"] + allocation["P2"] + allocation["P3"] == pytest.approx(60.0)


class TestCoreMembership:
    def test_core_membership(self):
        # Convex game: Shapley is in the core. Use same 3-player as above.
        cf = _three_player_char_func()
        players = ["A", "B", "C"]
        allocation = shapley_value(cf, players)
        assert is_in_core(allocation, cf, players)

    def test_core_violation(self):
        # Allocation that gives too little to a coalition
        cf = CharacteristicFunction(
            values={
                frozenset(): 0.0,
                frozenset({"A"}): 0.0,
                frozenset({"B"}): 0.0,
                frozenset({"A", "B"}): 100.0,
            }
        )
        # (0, 0) is not in core: A and B get 0 but v(AB)=100
        assert is_in_core({"A": 0.0, "B": 0.0}, cf, ["A", "B"]) is False
        assert is_in_core({"A": 50.0, "B": 50.0}, cf, ["A", "B"]) is True


class TestCooperativeSolver:
    def test_solver_metadata(self):
        solver = CooperativeSolver()
        assert solver.name == "Cooperative Solver"
        assert GameType.COALITION_GAME in solver.supported_game_types
        assert GameType.COST_SHARING_GAME in solver.supported_game_types
        assert GameType.VOTING_GAME in solver.supported_game_types
        assert solver.solution_concept.value == "shapley_value"

    def test_solve_via_context(self):
        ctx = GameContext(
            raw_scenario="Coalition game",
            players=[
                Player(id="A", label="A"),
                Player(id="B", label="B"),
                Player(id="C", label="C"),
            ],
            actions={"A": ["x"], "B": ["y"], "C": ["z"]},
            payoffs=[
                Payoff(player="A", outcome="A", value=100.0),
                Payoff(player="A", outcome="B", value=80.0),
                Payoff(player="A", outcome="C", value=60.0),
                Payoff(player="A", outcome="A,B", value=250.0),
                Payoff(player="A", outcome="A,C", value=200.0),
                Payoff(player="A", outcome="B,C", value=180.0),
                Payoff(player="A", outcome="A,B,C", value=400.0),
            ],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        solver = CooperativeSolver()
        result = solver.solve(ctx, GameType.COALITION_GAME)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.equilibrium_type == "shapley_value"
        total = sum(result.equilibrium.payoffs.values())
        assert total == pytest.approx(400.0)
