"""
Unit tests for LLM hybrid solver system.

Tests cover:
1. Validation rules for each game type category
2. HybridSolverFactory deterministic-first, LLM-fallback pattern
3. LLMSolver prompt generation and result conversion
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import (
    BargainingSolution,
    EquilibriumResult,
    GameContext,
    Payoff,
    Player,
)
from backend.src.solvers.base import SolverResult
from backend.src.solvers.validation_rules import (
    is_valid_result,
    _has_bargaining_solution,
    _has_equilibrium,
    _has_shapley_values,
    _has_auction_result,
)
from backend.src.solvers.llm_solver import LLMSolver, SUPPORTED_TYPES
from backend.src.solvers.factory import HybridSolverFactory


def _make_context(**kwargs) -> GameContext:
    defaults = {
        "raw_scenario": "Test scenario",
        "players": [
            Player(id="player_1", label="Alice"),
            Player(id="player_2", label="Bob"),
        ],
        "actions": {"player_1": ["A", "B"], "player_2": ["X", "Y"]},
        "payoffs": [],
        "timing": "simultaneous",
        "information": "complete",
        "outside_options": None,
        "power_dynamics": None,
        "constraints": [],
        "confidence": 0.9,
        "ambiguities": [],
    }
    defaults.update(kwargs)
    return GameContext(**defaults)


# --- Validation rules ---

class TestValidationRules:
    def test_bargaining_valid(self):
        result = SolverResult(
            success=True,
            bargaining_solution=BargainingSolution(
                equilibrium_split={"player_1": 60, "player_2": 40},
                bargaining_power={"player_1": 0.5, "player_2": 0.5},
                reservation_values={"player_1": 10, "player_2": 0},
                total_surplus=90,
                deal_reached=True,
            ),
            solver_name="Bargaining",
        )
        assert _has_bargaining_solution(result) is True
        assert is_valid_result(result, GameType.NASH_BARGAINING) is True

    def test_bargaining_missing(self):
        result = SolverResult(success=True, solver_name="Bargaining")
        assert _has_bargaining_solution(result) is False

    def test_bargaining_zero_splits_with_deal(self):
        result = SolverResult(
            success=True,
            bargaining_solution=BargainingSolution(
                equilibrium_split={"player_1": 0, "player_2": 0},
                bargaining_power={"player_1": 0.5, "player_2": 0.5},
                reservation_values={"player_1": 0, "player_2": 0},
                total_surplus=0,
                deal_reached=True,
            ),
            solver_name="Bargaining",
        )
        assert _has_bargaining_solution(result) is False

    def test_equilibrium_valid(self):
        result = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="subgame_perfect",
                strategies={"player_1": "High", "player_2": "Match"},
                payoffs={"player_1": 5, "player_2": 3},
                is_pure_strategy=True,
                stability_explanation="Backward induction.",
            ),
            solver_name="Extensive",
        )
        assert _has_equilibrium(result) is True
        assert is_valid_result(result, GameType.STACKELBERG) is True

    def test_equilibrium_missing_strategies(self):
        result = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="subgame_perfect",
                strategies={},
                payoffs={"player_1": 5},
                is_pure_strategy=True,
                stability_explanation="n/a",
            ),
            solver_name="Extensive",
        )
        assert _has_equilibrium(result) is False

    def test_shapley_valid(self):
        result = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="shapley_value",
                strategies={"player_1": "Shapley", "player_2": "Shapley"},
                payoffs={"player_1": 40, "player_2": 60},
                is_pure_strategy=True,
                stability_explanation="Shapley allocation.",
            ),
            solver_name="Cooperative",
        )
        assert _has_shapley_values(result) is True
        assert is_valid_result(result, GameType.COALITION_GAME) is True

    def test_shapley_all_zero(self):
        result = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="shapley_value",
                strategies={"player_1": "Shapley", "player_2": "Shapley"},
                payoffs={"player_1": 0, "player_2": 0},
                is_pure_strategy=True,
                stability_explanation="Shapley allocation.",
            ),
            solver_name="Cooperative",
        )
        assert _has_shapley_values(result) is False

    def test_auction_valid(self):
        result = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="bayesian_nash",
                strategies={"player_1": "Bid 75", "player_2": "Bid 60"},
                payoffs={"player_1": 25, "player_2": 0},
                is_pure_strategy=True,
                stability_explanation="Bayesian Nash equilibrium.",
            ),
            solver_name="Auction",
        )
        assert _has_auction_result(result) is True
        assert is_valid_result(result, GameType.FIRST_PRICE_AUCTION) is True

    def test_failed_result(self):
        result = SolverResult(success=False, error_message="No solver")
        assert is_valid_result(result, GameType.NASH_BARGAINING) is False
        assert is_valid_result(result, GameType.STACKELBERG) is False

    def test_unknown_type_uses_default(self):
        result = SolverResult(success=True, solver_name="Matrix")
        assert is_valid_result(result, GameType.PRISONERS_DILEMMA) is True


# --- LLM Solver ---

class TestLLMSolver:
    def test_supported_types_comprehensive(self):
        assert GameType.NASH_BARGAINING in SUPPORTED_TYPES
        assert GameType.STACKELBERG in SUPPORTED_TYPES
        assert GameType.COALITION_GAME in SUPPORTED_TYPES
        assert GameType.COST_SHARING_GAME in SUPPORTED_TYPES
        assert GameType.VOTING_GAME in SUPPORTED_TYPES
        assert GameType.FIRST_PRICE_AUCTION in SUPPORTED_TYPES
        assert GameType.VOLUNTEER_DILEMMA in SUPPORTED_TYPES
        assert GameType.TRAGEDY_OF_COMMONS in SUPPORTED_TYPES
        # Matrix games too: an incomplete payoff table is refused, never filled with textbook payoffs
        assert GameType.PRISONERS_DILEMMA in SUPPORTED_TYPES
        assert GameType.REPEATED_PRISONERS_DILEMMA in SUPPORTED_TYPES

    @pytest.mark.asyncio
    async def test_solve_bargaining(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "player_1_share": 60000,
            "player_2_share": 40000,
            "total_surplus": 50000,
            "player_1_batna": 50000,
            "player_2_batna": 0,
            "player_1_power": 0.6,
            "deal_reached": True,
            "reasoning": "Nash bargaining with asymmetric BATNAs",
        }
        solver = LLMSolver(mock_provider)
        ctx = _make_context(
            outside_options={"player_1": 50000, "player_2": 0},
        )
        result = await solver.solve(ctx, GameType.NASH_BARGAINING)
        assert result.success is True
        assert result.bargaining_solution is not None
        assert result.bargaining_solution.deal_reached is True
        assert result.bargaining_solution.equilibrium_split["player_1"] == 60000

    @pytest.mark.asyncio
    async def test_solve_stackelberg(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "strategies": {"player_1": "High", "player_2": "Match"},
            "payoffs": {"player_1": 5, "player_2": 3},
            "equilibrium_type": "subgame_perfect",
            "is_pure_strategy": True,
            "reasoning": "Backward induction",
        }
        solver = LLMSolver(mock_provider)
        ctx = _make_context()
        result = await solver.solve(ctx, GameType.STACKELBERG)
        assert result.success is True
        assert result.equilibrium is not None
        assert result.equilibrium.strategies["player_1"] == "High"

    @pytest.mark.asyncio
    async def test_solve_cooperative(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "allocations": {"player_1": 40, "player_2": 60},
            "grand_coalition_value": 100,
            "reasoning": "Shapley value computation",
        }
        solver = LLMSolver(mock_provider)
        ctx = _make_context(
            players=[
                Player(id="player_1", label="Town 1"),
                Player(id="player_2", label="Town 2"),
            ],
        )
        result = await solver.solve(ctx, GameType.COALITION_GAME)
        assert result.success is True
        assert result.equilibrium is not None
        assert result.equilibrium.payoffs["player_1"] == 40

    @pytest.mark.parametrize("game_type", [
        GameType.PUBLIC_GOODS,
        GameType.TRAGEDY_OF_COMMONS,
        GameType.VOLUNTEER_DILEMMA,
        GameType.MINORITY_GAME,
    ])
    @pytest.mark.asyncio
    async def test_solve_multiplayer_social_dilemmas(self, game_type):
        """3+ player social dilemmas must solve for Nash equilibrium (not Shapley, not crash)."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "strategies": {"player_1": "Volunteer", "player_2": "Wait", "player_3": "Wait"},
            "payoffs": {"player_1": 40, "player_2": 60, "player_3": 60},
            "equilibrium_type": "nash_equilibrium",
            "is_pure_strategy": True,
            "reasoning": "One volunteer suffices; nobody gains by deviating",
        }
        solver = LLMSolver(mock_provider)
        ctx = _make_context(
            players=[Player(id=f"player_{i}", label=f"P{i}") for i in (1, 2, 3)],
            actions={f"player_{i}": ["Volunteer", "Wait"] for i in (1, 2, 3)},
        )
        result = await solver.solve(ctx, game_type)
        assert result.success is True
        assert result.equilibrium.equilibrium_type == "nash_equilibrium"
        assert result.equilibrium.strategies["player_1"] == "Volunteer"
        prompt = mock_provider.complete_json.call_args.kwargs["prompt"]
        assert "Nash equilibrium" in prompt and "Shapley" not in prompt

    @pytest.mark.parametrize("game_type", [
        GameType.CHEAP_TALK,
        GameType.JOB_MARKET_SIGNALING,
        GameType.BEER_QUICHE,
    ])
    @pytest.mark.asyncio
    async def test_solve_signaling_games(self, game_type):
        """Signaling parses without type payoffs are refused deterministically; the LLM must take them."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "strategies": {"player_1": "Signal truthfully", "player_2": "Follow the message"},
            "payoffs": {"player_1": 10, "player_2": 10},
            "equilibrium_type": "perfect_bayesian",
            "is_pure_strategy": True,
            "reasoning": "Aligned interests make the message credible (separating)",
        }
        result = await LLMSolver(mock_provider).solve(_make_context(timing="sequential"), game_type)
        assert result.success is True
        assert result.solver_name == "LLM Solver (Signaling)"
        assert result.equilibrium.equilibrium_type == "perfect_bayesian"
        prompt = mock_provider.complete_json.call_args.kwargs["prompt"]
        assert "perfect Bayesian" in prompt

    def test_every_refusable_type_has_llm_fallback(self):
        """A type the deterministic solvers can refuse must be one the LLM solver accepts (else HTTP 500)."""
        from backend.src.solvers.factory import SolverFactory

        # Every type, matrix games included: an incomplete payoff table is refused, never
        # filled with textbook payoffs
        from backend.src.solvers.factory import _FALLBACK_ROUTING

        refusable = {t for solver in SolverFactory()._solvers for t in solver.supported_game_types}
        refusable |= set(_FALLBACK_ROUTING)  # types routed to another solver can be refused too
        assert refusable <= SUPPORTED_TYPES, refusable - SUPPORTED_TYPES

    @pytest.mark.asyncio
    async def test_solve_auction(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "strategies": {"player_1": "Bid 75", "player_2": "Bid 60"},
            "payoffs": {"player_1": 25, "player_2": 0},
            "winner": "player_1",
            "equilibrium_type": "bayesian_nash",
            "reasoning": "First-price auction equilibrium",
        }
        solver = LLMSolver(mock_provider)
        ctx = _make_context()
        result = await solver.solve(ctx, GameType.FIRST_PRICE_AUCTION)
        assert result.success is True
        assert result.equilibrium is not None
        assert result.equilibrium.payoffs["player_1"] == 25

    @pytest.mark.asyncio
    async def test_every_game_type_has_a_fallback(self):
        """No game type can end in 'LLM solver does not support' (an HTTP 500 for the user)."""
        assert set(GameType) <= SUPPORTED_TYPES, set(GameType) - SUPPORTED_TYPES

    @pytest.mark.asyncio
    async def test_solve_provider_error(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.side_effect = RuntimeError("Model timeout")
        solver = LLMSolver(mock_provider)
        ctx = _make_context(outside_options={"player_1": 50000, "player_2": 0})
        result = await solver.solve(ctx, GameType.NASH_BARGAINING)
        assert result.success is False
        assert "LLM solver error" in result.error_message


# --- HybridSolverFactory ---

class TestHybridSolverFactory:
    @pytest.mark.asyncio
    async def test_deterministic_succeeds_no_llm_call(self):
        mock_llm = AsyncMock()
        factory = HybridSolverFactory(mock_llm)
        ctx = _make_context(
            payoffs=[
                Payoff(player="player_1", outcome="A, X", value=3),
                Payoff(player="player_2", outcome="A, X", value=3),
                Payoff(player="player_1", outcome="A, Y", value=0),
                Payoff(player="player_2", outcome="A, Y", value=5),
                Payoff(player="player_1", outcome="B, X", value=5),
                Payoff(player="player_2", outcome="B, X", value=0),
                Payoff(player="player_1", outcome="B, Y", value=1),
                Payoff(player="player_2", outcome="B, Y", value=1),
            ],
        )
        result = await factory.solve(ctx, GameType.PRISONERS_DILEMMA)
        assert result.success is True
        mock_llm.solve.assert_not_called()

    @pytest.mark.asyncio
    async def test_fallback_to_llm_on_failure(self):
        mock_llm = AsyncMock()
        mock_llm.solve.return_value = SolverResult(
            success=True,
            bargaining_solution=BargainingSolution(
                equilibrium_split={"player_1": 60, "player_2": 40},
                bargaining_power={"player_1": 0.5, "player_2": 0.5},
                reservation_values={"player_1": 0, "player_2": 0},
                total_surplus=100,
                deal_reached=True,
            ),
            solver_name="LLM Solver",
        )
        factory = HybridSolverFactory(mock_llm)
        ctx = _make_context(
            outside_options=None,
            payoffs=[],
        )
        result = await factory.solve(ctx, GameType.NASH_BARGAINING)
        assert result.success is True
        assert result.bargaining_solution is not None
        mock_llm.solve.assert_called_once()
