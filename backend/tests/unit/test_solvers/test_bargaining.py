"""
Unit tests for bargaining solver (Nash bargaining solution).
"""

import pytest

from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.bargaining import (
    BargainingSetup,
    BargainingSolver,
    compute_nash_bargaining,
    estimate_bargaining_power,
)


class TestBargainingSetup:
    def test_surplus_and_deal_possible(self):
        setup = BargainingSetup(total_value=100.0, player_1_batna=30.0, player_2_batna=20.0)
        assert setup.surplus == 50.0
        assert setup.deal_possible is True

    def test_no_deal_when_negative_surplus(self):
        setup = BargainingSetup(total_value=40.0, player_1_batna=30.0, player_2_batna=20.0)
        assert setup.surplus == -10.0
        assert setup.deal_possible is False


class TestComputeNashBargaining:
    def test_equal_power_splits_evenly(self):
        setup = BargainingSetup(
            total_value=100.0,
            player_1_batna=30.0,
            player_2_batna=20.0,
            player_1_power=0.5,
        )
        result = compute_nash_bargaining(setup)
        assert result.deal_reached is True
        assert result.total_surplus == 50.0
        assert result.equilibrium_split["player_1"] == pytest.approx(55.0, abs=1e-9)
        assert result.equilibrium_split["player_2"] == pytest.approx(45.0, abs=1e-9)
        assert result.reservation_values["player_1"] == 30.0
        assert result.reservation_values["player_2"] == 20.0

    def test_asymmetric_power(self):
        setup = BargainingSetup(
            total_value=100.0,
            player_1_batna=30.0,
            player_2_batna=20.0,
            player_1_power=0.7,
        )
        result = compute_nash_bargaining(setup)
        assert result.deal_reached is True
        assert result.total_surplus == 50.0
        assert result.equilibrium_split["player_1"] == pytest.approx(65.0, abs=1e-9)
        assert result.equilibrium_split["player_2"] == pytest.approx(35.0, abs=1e-9)

    def test_no_deal_when_negative_surplus(self):
        setup = BargainingSetup(
            total_value=40.0,
            player_1_batna=30.0,
            player_2_batna=20.0,
            player_1_power=0.5,
        )
        result = compute_nash_bargaining(setup)
        assert result.deal_reached is False
        assert result.equilibrium_split["player_1"] == 30.0
        assert result.equilibrium_split["player_2"] == 20.0
        assert result.total_surplus == 0.0 or result.total_surplus == max(0.0, setup.surplus)


class TestEstimateBargainingPower:
    def test_default_without_batna(self):
        context = GameContext(
            raw_scenario="",
            players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
            actions={"player_1": ["Accept", "Reject"], "player_2": ["Offer", "Withdraw"]},
            payoffs=[],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        power = estimate_bargaining_power(context)
        assert 0.0 <= power <= 1.0

    def test_batna_ratio(self):
        context = GameContext(
            raw_scenario="",
            players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
            actions={"player_1": ["A"], "player_2": ["B"]},
            payoffs=[],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
            outside_options={"player_1": 60.0, "player_2": 40.0},
        )
        power = estimate_bargaining_power(context)
        assert power == pytest.approx(0.6, abs=1e-5)


class TestBargainingSolver:
    @pytest.fixture
    def solver(self):
        return BargainingSolver()

    def _context_with_total(self, total_value: float, d1: float, d2: float) -> GameContext:
        payoffs = [
            Payoff(player="player_1", outcome="agreement", value=total_value / 2),
            Payoff(player="player_2", outcome="agreement", value=total_value / 2),
        ]
        return GameContext(
            raw_scenario="",
            players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
            actions={"player_1": ["Accept", "Reject"], "player_2": ["Offer", "Withdraw"]},
            payoffs=payoffs,
            timing="simultaneous",
            information="complete",
            confidence=0.9,
            outside_options={"player_1": d1, "player_2": d2},
        )

    def test_solve_equal_power(self, solver):
        from backend.src.game_theory.definitions import GameType

        context = self._context_with_total(100.0, 30.0, 20.0)
        result = solver.solve(context, GameType.NASH_BARGAINING)
        assert result.success
        assert result.bargaining_solution is not None
        assert result.bargaining_solution.deal_reached is True
        assert result.bargaining_solution.total_surplus == 50.0
        assert result.bargaining_solution.equilibrium_split["player_1"] == pytest.approx(60.0, abs=1e-5)
        assert result.bargaining_solution.equilibrium_split["player_2"] == pytest.approx(40.0, abs=1e-5)

    def test_solve_no_deal(self, solver):
        from backend.src.game_theory.definitions import GameType

        context = self._context_with_total(40.0, 30.0, 20.0)
        result = solver.solve(context, GameType.NASH_BARGAINING)
        assert result.success
        assert result.bargaining_solution is not None
        assert result.bargaining_solution.deal_reached is False
        assert result.bargaining_solution.equilibrium_split["player_1"] == 30.0
        assert result.bargaining_solution.equilibrium_split["player_2"] == 20.0
