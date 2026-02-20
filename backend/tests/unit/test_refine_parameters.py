"""
Tests for Analyzer._apply_parameter_updates and the refine pipeline.

Verifies that What-If parameter adjustments are correctly applied
to game context before solver re-execution.
"""

import pytest
from backend.src.core.analyzer import Analyzer, AnalysisResult, AnalysisStep
from backend.src.models.game import (
    GameContext,
    GameClassification,
    Player,
    Payoff,
    EquilibriumResult,
    BargainingSolution,
)
from backend.src.solvers.base import SolverResult


# ---------------------------------------------------------------------------
# Helpers — minimal test doubles
# ---------------------------------------------------------------------------

def _make_context(
    payoff_values=None,
    outside_options=None,
    timing="simultaneous",
    information="complete",
) -> GameContext:
    """Build a minimal GameContext for testing."""
    payoffs = []
    if payoff_values:
        for player, outcome, value in payoff_values:
            payoffs.append(Payoff(player=player, outcome=outcome, value=value))
    return GameContext(
        raw_scenario="test scenario for what-if",
        players=[
            Player(id="player_1", label="Alice"),
            Player(id="player_2", label="Bob"),
        ],
        actions={
            "player_1": ["Cooperate", "Defect"],
            "player_2": ["Cooperate", "Defect"],
        },
        payoffs=payoffs,
        timing=timing,
        information=information,
        outside_options=outside_options,
        confidence=0.9,
    )


class _StubLLM:
    """Minimal LLM double for testing refine (no real LLM calls)."""

    async def surface_assumptions(self, context, solver_result):
        return {"critical_assumptions": [], "adjustable_parameters": []}

    async def explain_solution(self, context, game_type, solution, assumptions, **kw):
        return "## Situation Summary\nTest explanation."


class _StubSolverFactory:
    """Solver that returns deterministic result based on payoff sum."""

    def solve(self, context, game_type):
        total = sum(p.value for p in context.payoffs) if context.payoffs else 0
        return SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="nash",
                strategies={"player_1": "Cooperate", "player_2": "Cooperate"},
                payoffs={"player_1": total / 2, "player_2": total / 2},
                is_pure_strategy=True,
                stability_explanation=f"Stub equilibrium, total={total}",
            ),
            solver_name="StubSolver",
        )


class _StubVerifier:
    def verify_equilibrium(self, eq, context):
        from backend.src.verifiers.equilibrium import VerificationResult
        from backend.src.verifiers.status import VerificationStatus
        return VerificationResult(
            is_valid=True,
            reason="Stub verification",
            status=VerificationStatus.VERIFIED,
            scope="test",
        )

    def verify_bargaining(self, bs):
        from backend.src.verifiers.equilibrium import VerificationResult
        from backend.src.verifiers.status import VerificationStatus
        return VerificationResult(
            is_valid=True,
            reason="Stub verification",
            status=VerificationStatus.VERIFIED,
            scope="test",
        )


class _StubSessionStore:
    """Minimal session store."""

    def __init__(self):
        self._store = {}

    def save(self, result):
        self._store[result.session_id] = result
        return result.session_id

    def get(self, session_id):
        return self._store.get(session_id)


# ---------------------------------------------------------------------------
# Tests: _apply_parameter_updates
# ---------------------------------------------------------------------------

class TestApplyParameterUpdates:
    """Unit tests for Analyzer._apply_parameter_updates."""

    def _make_analyzer(self):
        return Analyzer(
            llm_service=_StubLLM(),
            solver_factory=_StubSolverFactory(),
            verifier=_StubVerifier(),
        )

    def test_payoff_scale_multiplies_all_payoffs(self):
        analyzer = self._make_analyzer()
        ctx = _make_context(payoff_values=[
            ("player_1", "Cooperate, Cooperate", 3.0),
            ("player_2", "Cooperate, Cooperate", 3.0),
            ("player_1", "Defect, Cooperate", 5.0),
            ("player_2", "Defect, Cooperate", 0.0),
        ])
        result = analyzer._apply_parameter_updates(ctx, {"payoff_scale": 2.0})
        values = [p.value for p in result.payoffs]
        assert values == [6.0, 6.0, 10.0, 0.0]

    def test_payoff_scale_zero_is_no_op(self):
        """Scale of 0 should not be applied (guard against zeroing everything)."""
        analyzer = self._make_analyzer()
        ctx = _make_context(payoff_values=[
            ("player_1", "Cooperate, Cooperate", 3.0),
        ])
        result = analyzer._apply_parameter_updates(ctx, {"payoff_scale": 0.0})
        assert result.payoffs[0].value == 3.0  # unchanged

    def test_outside_options_dotted_key(self):
        analyzer = self._make_analyzer()
        ctx = _make_context(outside_options={"player_1": 50.0, "player_2": 5.0})
        result = analyzer._apply_parameter_updates(
            ctx, {"outside_options.player_1": 75.0}
        )
        assert result.outside_options["player_1"] == 75.0
        assert result.outside_options["player_2"] == 5.0  # unchanged

    def test_outside_options_dotted_key_creates_dict_if_none(self):
        analyzer = self._make_analyzer()
        ctx = _make_context(outside_options=None)
        result = analyzer._apply_parameter_updates(
            ctx, {"outside_options.player_1": 100.0}
        )
        assert result.outside_options == {"player_1": 100.0}

    def test_outside_options_full_dict_replacement(self):
        analyzer = self._make_analyzer()
        ctx = _make_context(outside_options={"player_1": 50.0, "player_2": 5.0})
        result = analyzer._apply_parameter_updates(
            ctx, {"outside_options": {"player_1": 10.0, "player_2": 20.0}}
        )
        assert result.outside_options == {"player_1": 10.0, "player_2": 20.0}

    def test_direct_context_field_confidence(self):
        analyzer = self._make_analyzer()
        ctx = _make_context()
        result = analyzer._apply_parameter_updates(ctx, {"confidence": 0.5})
        assert result.confidence == 0.5

    def test_unknown_param_is_skipped(self):
        """Unknown parameters should not raise and should not modify context."""
        analyzer = self._make_analyzer()
        ctx = _make_context(payoff_values=[
            ("player_1", "Cooperate, Cooperate", 3.0),
        ])
        # Should not raise
        result = analyzer._apply_parameter_updates(ctx, {"unknown_param": 42.0})
        assert result.payoffs[0].value == 3.0

    def test_protected_fields_not_overwritten(self):
        """Fields like 'payoffs', 'players', 'actions' should not be directly set."""
        analyzer = self._make_analyzer()
        ctx = _make_context(payoff_values=[
            ("player_1", "Cooperate, Cooperate", 3.0),
        ])
        result = analyzer._apply_parameter_updates(ctx, {"payoffs": "garbage"})
        # payoffs should remain a list of Payoff objects
        assert isinstance(result.payoffs[0], Payoff)

    def test_multiple_params_applied_together(self):
        analyzer = self._make_analyzer()
        ctx = _make_context(
            payoff_values=[
                ("player_1", "Cooperate, Cooperate", 10.0),
                ("player_2", "Cooperate, Cooperate", 10.0),
            ],
            outside_options={"player_1": 5.0, "player_2": 2.0},
        )
        result = analyzer._apply_parameter_updates(ctx, {
            "payoff_scale": 0.5,
            "outside_options.player_1": 8.0,
        })
        assert result.payoffs[0].value == 5.0
        assert result.payoffs[1].value == 5.0
        assert result.outside_options["player_1"] == 8.0
        assert result.outside_options["player_2"] == 2.0


# ---------------------------------------------------------------------------
# Tests: Full refine pipeline
# ---------------------------------------------------------------------------

class TestRefinePipeline:
    """Integration tests for the refine() method."""

    def _make_analyzer_with_store(self):
        store = _StubSessionStore()
        analyzer = Analyzer(
            llm_service=_StubLLM(),
            solver_factory=_StubSolverFactory(),
            verifier=_StubVerifier(),
            session_store=store,
        )
        return analyzer, store

    def _make_initial_result(self, session_id="test-session") -> AnalysisResult:
        ctx = _make_context(payoff_values=[
            ("player_1", "Cooperate, Cooperate", 3.0),
            ("player_2", "Cooperate, Cooperate", 3.0),
            ("player_1", "Defect, Cooperate", 5.0),
            ("player_2", "Defect, Cooperate", 0.0),
        ])
        return AnalysisResult(
            session_id=session_id,
            success=True,
            game_context=ctx,
            original_game_context=ctx.model_copy(deep=True),
            classification=GameClassification(
                primary_classification="prisoners_dilemma",
                confidence=0.9,
                reasoning="test",
            ),
        )

    @pytest.mark.asyncio
    async def test_refine_applies_payoff_scale(self):
        analyzer, store = self._make_analyzer_with_store()
        initial = self._make_initial_result()
        store.save(initial)

        result = await analyzer.refine("test-session", {"payoff_scale": 2.0})
        assert result.success is True
        # Solver receives scaled payoffs; stub returns total/2 per player
        # Original total = 3+3+5+0 = 11, scaled = 22, each player gets 11
        assert result.solution.equilibrium.payoffs["player_1"] == 11.0

    @pytest.mark.asyncio
    async def test_refine_no_compound_scaling(self):
        """Two successive refines with scale=2 should NOT compound to 4x."""
        analyzer, store = self._make_analyzer_with_store()
        initial = self._make_initial_result()
        store.save(initial)

        # First refine: scale 2x
        result1 = await analyzer.refine("test-session", {"payoff_scale": 2.0})
        store.save(result1)

        # Second refine: scale 3x (should apply to ORIGINAL, not to 2x result)
        result2 = await analyzer.refine("test-session", {"payoff_scale": 3.0})
        # Original total = 11, 3x = 33, each player gets 16.5
        assert result2.solution.equilibrium.payoffs["player_1"] == 16.5

    @pytest.mark.asyncio
    async def test_refine_preserves_original_context(self):
        analyzer, store = self._make_analyzer_with_store()
        initial = self._make_initial_result()
        store.save(initial)

        result = await analyzer.refine("test-session", {"payoff_scale": 2.0})
        store.save(result)

        # original_game_context should still have original payoff values
        original_payoffs = [p.value for p in result.original_game_context.payoffs]
        assert original_payoffs == [3.0, 3.0, 5.0, 0.0]

    @pytest.mark.asyncio
    async def test_refine_session_not_found(self):
        analyzer, store = self._make_analyzer_with_store()
        result = await analyzer.refine("nonexistent", {"payoff_scale": 2.0})
        assert result.success is False
        assert "not found" in result.error_message.lower()

    @pytest.mark.asyncio
    async def test_refine_outside_options_update(self):
        analyzer, store = self._make_analyzer_with_store()
        ctx = _make_context(
            payoff_values=[
                ("player_1", "Cooperate, Cooperate", 10.0),
                ("player_2", "Cooperate, Cooperate", 10.0),
            ],
            outside_options={"player_1": 50.0, "player_2": 5.0},
        )
        initial = AnalysisResult(
            session_id="bargain-session",
            success=True,
            game_context=ctx,
            original_game_context=ctx.model_copy(deep=True),
            classification=GameClassification(
                primary_classification="prisoners_dilemma",
                confidence=0.9,
                reasoning="test",
            ),
        )
        store.save(initial)

        result = await analyzer.refine(
            "bargain-session", {"outside_options.player_1": 75.0}
        )
        assert result.success is True
        assert result.game_context.outside_options["player_1"] == 75.0
        assert result.game_context.outside_options["player_2"] == 5.0
