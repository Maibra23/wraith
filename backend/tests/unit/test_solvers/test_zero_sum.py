"""
Unit tests for zero-sum solver (minimax, saddle point, LP).
"""

import numpy as np
import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.payoff_matrix import MATCHING_PENNIES_MATRIX, PD_MATRIX
from backend.src.solvers.zero_sum import (
    ZeroSumSolver,
    find_saddle_point,
    solve_zero_sum_lp,
)


def _matching_pennies_context() -> GameContext:
    """GameContext for Matching Pennies (zero-sum): (H,H)=1,-1 (H,T)=-1,1 (T,H)=-1,1 (T,T)=1,-1."""
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=1.0),
        Payoff(player="player_2", outcome="0_0", value=-1.0),
        Payoff(player="player_1", outcome="0_1", value=-1.0),
        Payoff(player="player_2", outcome="0_1", value=1.0),
        Payoff(player="player_1", outcome="1_0", value=-1.0),
        Payoff(player="player_2", outcome="1_0", value=1.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=-1.0),
    ]
    return GameContext(
        raw_scenario="",
        players=[
            Player(id="player_1", label="P1"),
            Player(id="player_2", label="P2"),
        ],
        actions={
            "player_1": ["Heads", "Tails"],
            "player_2": ["Heads", "Tails"],
        },
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _pd_context() -> GameContext:
    """GameContext for Prisoner's Dilemma (not zero-sum)."""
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


class TestFindSaddlePoint:
    def test_matching_pennies_no_saddle(self):
        # Matching Pennies: row_mins = [-1, -1], col_maxs = [1, 1]; maximin=-1, minimax=1
        p1 = np.array([[1, -1], [-1, 1]])
        saddle = find_saddle_point(p1)
        assert saddle is None

    def test_saddle_point_detection(self):
        # P1 payoffs: row 0 [1, 2], row 1 [3, 4]. row_mins=[1,3], col_maxs=[3,4]. maximin=3, minimax=3.
        p1 = np.array([[1.0, 2.0], [3.0, 4.0]])
        saddle = find_saddle_point(p1)
        assert saddle is not None
        i, j = saddle
        assert i == 1 and j == 0
        assert p1[i, j] == 3.0


class TestSolveZeroSumLp:
    def test_matching_pennies_mixed(self):
        p1 = np.array([[1.0, -1.0], [-1.0, 1.0]])
        result = solve_zero_sum_lp(p1)
        assert "p1_strategy" in result
        assert "p2_strategy" in result
        assert "game_value" in result
        assert len(result["p1_strategy"]) == 2
        assert len(result["p2_strategy"]) == 2
        assert result["p1_strategy"][0] == pytest.approx(0.5, abs=1e-5)
        assert result["p1_strategy"][1] == pytest.approx(0.5, abs=1e-5)
        assert result["p2_strategy"][0] == pytest.approx(0.5, abs=1e-5)
        assert result["p2_strategy"][1] == pytest.approx(0.5, abs=1e-5)
        assert result["game_value"] == pytest.approx(0.0, abs=1e-5)


class TestZeroSumSolver:
    @pytest.fixture
    def solver(self):
        return ZeroSumSolver()

    def test_matching_pennies_mixed(self, solver):
        context = _matching_pennies_context()
        result = solver.solve(context, GameType.MATCHING_PENNIES)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.equilibrium_type == "minimax"
        assert result.equilibrium.payoffs["player_1"] == pytest.approx(0.0, abs=1e-5)
        assert result.equilibrium.payoffs["player_2"] == pytest.approx(0.0, abs=1e-5)
        assert result.equilibrium.is_pure_strategy is False

    def test_saddle_point_detection(self, solver):
        # Zero-sum game with saddle: P1 = [[1,2],[3,4]], P2 = -P1
        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=1.0),
            Payoff(player="player_2", outcome="0_0", value=-1.0),
            Payoff(player="player_1", outcome="0_1", value=2.0),
            Payoff(player="player_2", outcome="0_1", value=-2.0),
            Payoff(player="player_1", outcome="1_0", value=3.0),
            Payoff(player="player_2", outcome="1_0", value=-3.0),
            Payoff(player="player_1", outcome="1_1", value=4.0),
            Payoff(player="player_2", outcome="1_1", value=-4.0),
        ]
        context = GameContext(
            raw_scenario="",
            players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
            actions={"player_1": ["A", "B"], "player_2": ["X", "Y"]},
            payoffs=payoffs,
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        result = solver.solve(context, GameType.MATCHING_PENNIES)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.is_pure_strategy is True
        assert result.equilibrium.payoffs["player_1"] == 3.0
        assert result.equilibrium.payoffs["player_2"] == -3.0

    def test_rejects_non_zero_sum(self, solver):
        context = _pd_context()
        can_solve = solver.can_solve(context, GameType.MATCHING_PENNIES)
        assert can_solve is False
        result = solver.solve(context, GameType.MATCHING_PENNIES)
        assert result.success is False
        assert result.error_message is not None
        assert "zero-sum" in result.error_message.lower()
