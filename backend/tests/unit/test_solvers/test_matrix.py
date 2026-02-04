"""
Unit tests for matrix game solver and algorithms.
"""

import pytest

from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.matrix import (
    MatrixGameSolver,
    find_mixed_equilibrium_2x2,
    find_pure_nash_equilibria,
)
from backend.src.solvers.payoff_matrix import (
    COORDINATION_MATRIX,
    MATCHING_PENNIES_MATRIX,
    PD_MATRIX,
    is_pareto_optimal,
)


def _pd_context() -> GameContext:
    """GameContext for Prisoner's Dilemma (C,C)=3,3 (C,D)=0,5 (D,C)=5,0 (D,D)=1,1."""
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=3.0),
        Payoff(player="player_2", outcome="0_0", value=3.0),
        Payoff(player="player_1", outcome="0_1", value=0.0),
        Payoff(player="player_2", outcome="0_1", value=5.0),
        Payoff(player="player_1", outcome="1_0", value=5.0),
        Payoff(player="player_2", outcome="1_0", value=0.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=1.0),
    ]
    return GameContext(
        raw_scenario="",
        players=[
            Player(id="player_1", label="P1"),
            Player(id="player_2", label="P2"),
        ],
        actions={
            "player_1": ["Cooperate", "Defect"],
            "player_2": ["Cooperate", "Defect"],
        },
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


class TestFindPureNashEquilibria:
    def test_pd_has_one_pure_nash(self):
        eqs = find_pure_nash_equilibria(PD_MATRIX)
        assert len(eqs) == 1
        assert eqs[0] == (1, 1)  # Defect, Defect

    def test_coordination_has_two_pure_equilibria(self):
        eqs = find_pure_nash_equilibria(COORDINATION_MATRIX)
        assert len(eqs) == 2
        assert (0, 0) in eqs  # (A, A)
        assert (1, 1) in eqs  # (B, B)

    def test_matching_pennies_no_pure(self):
        eqs = find_pure_nash_equilibria(MATCHING_PENNIES_MATRIX)
        assert len(eqs) == 0


class TestParetoOptimal:
    def test_pd_not_pareto_optimal(self):
        # (Defect, Defect) = (1, 1) is not Pareto optimal; (Cooperate, Cooperate) dominates
        profile = {"player_1": 1, "player_2": 1}
        assert is_pareto_optimal(PD_MATRIX, profile) is False

    def test_pd_cooperate_cooperate_is_pareto_optimal(self):
        profile = {"player_1": 0, "player_2": 0}
        assert is_pareto_optimal(PD_MATRIX, profile) is True


class TestFindMixedEquilibrium2x2:
    def test_mixed_equilibrium_2x2(self):
        mixed = find_mixed_equilibrium_2x2(MATCHING_PENNIES_MATRIX)
        assert mixed is not None
        assert mixed["p1_mix"][0] == pytest.approx(0.5, abs=1e-9)
        assert mixed["p1_mix"][1] == pytest.approx(0.5, abs=1e-9)
        assert mixed["p2_mix"][0] == pytest.approx(0.5, abs=1e-9)
        assert mixed["p2_mix"][1] == pytest.approx(0.5, abs=1e-9)


class TestMatrixGameSolver:
    @pytest.fixture
    def solver(self):
        return MatrixGameSolver()

    def test_pd_equilibrium_is_defect_defect(self, solver):
        from backend.src.game_theory.definitions import GameType

        context = _pd_context()
        result = solver.solve(context, GameType.PRISONERS_DILEMMA)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.strategies["player_1"] == "Defect"
        assert result.equilibrium.strategies["player_2"] == "Defect"
        assert result.equilibrium.payoffs["player_1"] == 1.0
        assert result.equilibrium.payoffs["player_2"] == 1.0

    def test_coordination_has_two_pure_equilibria_solver(self, solver):
        from backend.src.game_theory.definitions import GameType

        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=2.0),
            Payoff(player="player_2", outcome="0_0", value=2.0),
            Payoff(player="player_1", outcome="0_1", value=0.0),
            Payoff(player="player_2", outcome="0_1", value=0.0),
            Payoff(player="player_1", outcome="1_0", value=0.0),
            Payoff(player="player_2", outcome="1_0", value=0.0),
            Payoff(player="player_1", outcome="1_1", value=2.0),
            Payoff(player="player_2", outcome="1_1", value=2.0),
        ]
        context = GameContext(
            raw_scenario="",
            players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
            actions={"player_1": ["A", "B"], "player_2": ["A", "B"]},
            payoffs=payoffs,
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        result = solver.solve(context, GameType.COORDINATION)
        assert result.success
        assert len(result.all_equilibria) >= 2
