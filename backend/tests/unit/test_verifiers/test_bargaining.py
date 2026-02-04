"""
Unit tests for bargaining solution verification.
"""

from backend.src.models.game import BargainingSolution
from backend.src.verifiers.bargaining import (
    verify_bargaining_solution,
    verify_individual_rationality,
    verify_pareto_efficiency,
)


def _valid_nash_solution() -> BargainingSolution:
    """Correct Nash solution: d1=30, d2=20, surplus=50, power 0.5/0.5 -> (55, 45)."""
    return BargainingSolution(
        equilibrium_split={"player_1": 55.0, "player_2": 45.0},
        bargaining_power={"player_1": 0.5, "player_2": 0.5},
        reservation_values={"player_1": 30.0, "player_2": 20.0},
        total_surplus=50.0,
        deal_reached=True,
    )


class TestValidBargainingPasses:
    def test_valid_bargaining_passes(self):
        solution = _valid_nash_solution()
        result = verify_bargaining_solution(solution)
        assert result.is_valid is True
        assert result.reason is None


class TestIndividualRationalityFailure:
    def test_individual_rationality_failure(self):
        solution = BargainingSolution(
            equilibrium_split={"player_1": 25.0, "player_2": 45.0},
            bargaining_power={"player_1": 0.5, "player_2": 0.5},
            reservation_values={"player_1": 30.0, "player_2": 20.0},
            total_surplus=50.0,
            deal_reached=True,
        )
        assert verify_individual_rationality(solution) is False
        result = verify_bargaining_solution(solution)
        assert result.is_valid is False
        assert "reservation" in result.reason.lower() or "30" in result.reason


class TestParetoEfficiency:
    def test_pareto_efficiency_pass(self):
        solution = _valid_nash_solution()
        assert verify_pareto_efficiency(solution) is True

    def test_pareto_efficiency_fail(self):
        solution = BargainingSolution(
            equilibrium_split={"player_1": 40.0, "player_2": 40.0},
            bargaining_power={"player_1": 0.5, "player_2": 0.5},
            reservation_values={"player_1": 30.0, "player_2": 20.0},
            total_surplus=50.0,
            deal_reached=True,
        )
        assert verify_pareto_efficiency(solution) is False
