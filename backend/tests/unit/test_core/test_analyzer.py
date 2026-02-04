"""
Unit tests for the Analyzer engine.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from backend.src.core.analyzer import AnalysisResult, AnalysisStep, Analyzer
from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import ClassificationResult
from backend.src.models.game import GameClassification, GameContext, Player
from backend.src.solvers.base import SolverResult
from backend.src.verifiers.equilibrium import VerificationResult


def _minimal_context() -> GameContext:
    return GameContext(
        raw_scenario="Two players cooperate or defect.",
        players=[
            Player(id="player_1", label="P1"),
            Player(id="player_2", label="P2"),
        ],
        actions={"player_1": ["Cooperate", "Defect"], "player_2": ["Cooperate", "Defect"]},
        payoffs=[],
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _high_confidence_classification() -> ClassificationResult:
    return ClassificationResult(
        game_type=GameType.PRISONERS_DILEMMA,
        confidence=0.85,
        matched_keywords=[],
        matched_features=[],
        reasoning="test",
    )


def test_analyze_full_pipeline():
    """Mock all dependencies; verify all steps called in order."""
    llm = MagicMock()
    llm.parse_scenario = AsyncMock(return_value=_minimal_context())
    llm.disambiguate_classification = AsyncMock()
    llm.explain_solution = AsyncMock(return_value="Explanation text.")
    llm.surface_assumptions = AsyncMock(
        return_value={"critical_assumptions": [], "adjustable_parameters": []}
    )

    solver_result = SolverResult(success=True, solver_name="matrix")
    solvers = MagicMock()
    solvers.solve = MagicMock(return_value=solver_result)

    verifier = MagicMock()
    verifier.verify_equilibrium = MagicMock(return_value=VerificationResult(is_valid=True))
    verifier.verify_bargaining = MagicMock(return_value=VerificationResult(is_valid=True))

    analyzer = Analyzer(llm_service=llm, solver_factory=solvers, verifier=verifier)

    with patch.object(analyzer, "_classify", return_value=_high_confidence_classification()):
        result = asyncio.run(analyzer.analyze("Cooperate or defect scenario."))

    assert result.success is True
    assert result.session_id
    assert result.game_context is not None
    assert result.classification is not None
    assert result.solution is not None
    assert result.verification is not None
    assert result.explanation == "Explanation text."
    assert result.current_step == AnalysisStep.EXPLANATION
    assert result.total_time_ms >= 0

    llm.parse_scenario.assert_called_once_with("Cooperate or defect scenario.")
    solvers.solve.assert_called_once()
    llm.explain_solution.assert_called_once()
    llm.surface_assumptions.assert_called_once()
    llm.disambiguate_classification.assert_not_called()


def test_analyze_handles_parse_error():
    """LLM parse fails; result has error_message, step=PARSING."""
    llm = MagicMock()
    llm.parse_scenario = AsyncMock(side_effect=Exception("Parse failed"))

    solvers = MagicMock()
    verifier = MagicMock()

    analyzer = Analyzer(llm_service=llm, solver_factory=solvers, verifier=verifier)
    result = asyncio.run(analyzer.analyze("Some scenario."))

    assert result.success is False
    assert result.error_message == "Parse failed"
    assert result.current_step == AnalysisStep.PARSING
    assert result.game_context is None
    solvers.solve.assert_not_called()


def test_analyze_handles_solve_error():
    """Solver fails; result has error_message, step=SOLVING."""
    llm = MagicMock()
    llm.parse_scenario = AsyncMock(return_value=_minimal_context())
    llm.disambiguate_classification = AsyncMock()
    llm.explain_solution = AsyncMock()
    llm.surface_assumptions = AsyncMock()

    failed_solver_result = SolverResult(
        success=False,
        solver_name="matrix",
        error_message="No equilibrium found",
    )
    solvers = MagicMock()
    solvers.solve = MagicMock(return_value=failed_solver_result)

    verifier = MagicMock()

    analyzer = Analyzer(llm_service=llm, solver_factory=solvers, verifier=verifier)

    with patch.object(analyzer, "_classify", return_value=_high_confidence_classification()):
        result = asyncio.run(analyzer.analyze("Scenario."))

    assert result.success is False
    assert result.error_message == "No equilibrium found"
    assert result.current_step == AnalysisStep.SOLVING
    assert result.game_context is not None
    assert result.classification is not None
    llm.explain_solution.assert_not_called()


def test_refine_skips_parse():
    """Refine does not call parse_scenario again."""
    llm = MagicMock()
    llm.parse_scenario = AsyncMock()
    llm.disambiguate_classification = AsyncMock()
    llm.explain_solution = AsyncMock(return_value="Refined explanation.")
    llm.surface_assumptions = AsyncMock(
        return_value={"critical_assumptions": [], "adjustable_parameters": []}
    )

    solvers = MagicMock()
    solvers.solve = MagicMock(return_value=SolverResult(success=True, solver_name="matrix"))

    verifier = MagicMock()
    verifier.verify_equilibrium = MagicMock(return_value=VerificationResult(is_valid=True))
    verifier.verify_bargaining = MagicMock(return_value=VerificationResult(is_valid=True))

    previous = AnalysisResult(
        session_id="session-123",
        success=True,
        game_context=_minimal_context(),
        classification=GameClassification(
            primary_classification=GameType.PRISONERS_DILEMMA.value,
            confidence=0.85,
            reasoning="test",
        ),
    )

    session_store = MagicMock()
    session_store.get = MagicMock(return_value=previous)

    analyzer = Analyzer(
        llm_service=llm,
        solver_factory=solvers,
        verifier=verifier,
        session_store=session_store,
    )

    result = asyncio.run(analyzer.refine("session-123", {}))

    llm.parse_scenario.assert_not_called()
    llm.disambiguate_classification.assert_not_called()
    solvers.solve.assert_called_once()
    assert result.success is True
    assert result.session_id == "session-123"
    assert result.game_context is not None
