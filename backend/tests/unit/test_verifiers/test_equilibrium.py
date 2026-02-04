"""
Unit tests for Nash equilibrium verification.
"""

from backend.src.solvers.payoff_matrix import PD_MATRIX
from backend.src.verifiers.equilibrium import (
    verify_nash_equilibrium,
    verify_no_profitable_deviation,
)


class TestValidEquilibriumPasses:
    def test_valid_equilibrium_passes(self):
        strategies = {"player_1": "Defect", "player_2": "Defect"}
        result = verify_nash_equilibrium(strategies, PD_MATRIX)
        assert result.is_valid is True
        assert result.reason is None
        assert result.deviations_checked >= 0
        assert result.verification_time_ms >= 0


class TestInvalidEquilibriumFails:
    def test_invalid_equilibrium_fails(self):
        strategies = {"player_1": "Cooperate", "player_2": "Cooperate"}
        result = verify_nash_equilibrium(strategies, PD_MATRIX)
        assert result.is_valid is False
        assert result.reason is not None
        assert "improve" in result.reason.lower() or "devi" in result.reason.lower()


class TestIdentifiesDeviation:
    def test_identifies_deviation(self):
        strategies = {"player_1": "Cooperate", "player_2": "Cooperate"}
        result = verify_nash_equilibrium(strategies, PD_MATRIX)
        assert result.is_valid is False
        assert "player_1" in result.reason or "player_2" in result.reason
        assert "5" in result.reason or "3" in result.reason


class TestVerifyNoProfitableDeviation:
    def test_defect_defect_no_deviation(self):
        strategies = {"player_1": "Defect", "player_2": "Defect"}
        assert verify_no_profitable_deviation("player_1", strategies, PD_MATRIX) is True
        assert verify_no_profitable_deviation("player_2", strategies, PD_MATRIX) is True

    def test_cooperate_cooperate_player_can_deviate(self):
        strategies = {"player_1": "Cooperate", "player_2": "Cooperate"}
        assert verify_no_profitable_deviation("player_1", strategies, PD_MATRIX) is False
        assert verify_no_profitable_deviation("player_2", strategies, PD_MATRIX) is False
