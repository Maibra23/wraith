"""
"Check our reading": the numbers read from a scenario are shown to the user, and a correction
re-solves the game with the exact solver only (no AI call, explanation flagged as stale).
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

from backend.src.api.reading import build_reading
from backend.src.api.routes.analyze import _format_response
from backend.src.core.analyzer import AnalysisResult, Analyzer
from backend.src.models.game import GameClassification, GameContext
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.utils.session import SessionStore
from backend.src.verifiers import EquilibriumVerifier

# The parking scenario as the model misread it on 14 Oct: checking a driver who paid
# should cost the city its $10 (6 - 10 = -4), but was read as +6.
PARKING = {
    "raw_scenario": "Pay $6 for parking or risk a $40 ticket; checking costs the city $10.",
    "players": [{"id": "player_1", "label": "Driver"}, {"id": "player_2", "label": "City"}],
    "actions": {"player_1": ["Pay", "Evade"], "player_2": ["Check", "Don't check"]},
    "payoffs": [
        {"player": "player_1", "outcome": "Pay, Check", "value": -6},
        {"player": "player_2", "outcome": "Pay, Check", "value": 6},
        {"player": "player_1", "outcome": "Pay, Don't check", "value": -6},
        {"player": "player_2", "outcome": "Pay, Don't check", "value": 6},
        {"player": "player_1", "outcome": "Evade, Check", "value": -40},
        {"player": "player_2", "outcome": "Evade, Check", "value": 30},
        {"player": "player_1", "outcome": "Evade, Don't check", "value": 0},
        {"player": "player_2", "outcome": "Evade, Don't check", "value": 0},
    ],
    "timing": "simultaneous",
    "information": "complete",
    "confidence": 0.9,
}


def _session(store, context_dict, game_type="chicken"):
    context = GameContext.model_validate(context_dict)
    previous = AnalysisResult(session_id="11111111-1111-4111-8111-111111111111", success=True)
    previous.game_context = context
    previous.classification = GameClassification(
        primary_classification=game_type, confidence=0.85, reasoning="read", alternative_classifications=[],
    )
    previous.explanation = "## Summary\nOriginal explanation."
    store.save(previous)
    return previous.session_id


def _analyzer(store):
    llm = MagicMock()
    llm.explain_solution = AsyncMock(side_effect=AssertionError("a correction must not call the AI"))
    llm.surface_assumptions = AsyncMock(side_effect=AssertionError("a correction must not call the AI"))
    llm_solver = MagicMock()
    llm_solver.solve = AsyncMock(side_effect=AssertionError("a correction must not use the AI fallback"))
    return Analyzer(llm_service=llm, solver_factory=HybridSolverFactory(llm_solver),
                    verifier=EquilibriumVerifier(), session_store=store)


def test_reading_lists_every_number_as_a_table():
    reading = build_reading(GameContext.model_validate(PARKING))
    assert len(reading.entries) == 8
    m = reading.matrix
    assert (m.row_player, m.col_player, m.rows, m.cols) == ("Driver", "City", ["Pay", "Evade"], ["Check", "Don't check"])
    # Cell (Pay, Check) points at the entries P0 (driver) and P1 (city)
    assert (m.cells[0][0].p1, m.cells[0][0].p2) == ("P0", "P1")
    assert next(e for e in reading.entries if e.id == "P1").label == "City when: Pay, Check"


def test_reading_falls_back_to_a_list_when_the_table_is_incomplete():
    partial = dict(PARKING, payoffs=PARKING["payoffs"][:6])
    reading = build_reading(GameContext.model_validate(partial))
    assert reading.matrix is None and len(reading.entries) == 6


def test_correction_resolves_without_ai_and_flags_explanation():
    store = SessionStore()
    sid = _session(store, PARKING)
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P1": -4}))
    assert result.success, result.error_message
    # With the city's checking cost included there is no pure equilibrium: driver pays 75%, city checks 15%
    eq = result.solution.equilibrium
    assert eq.mixed_strategy is not None
    mix = eq.mixed_strategy
    assert abs(mix["player_1"]["Pay"] - 0.75) < 1e-6 and abs(mix["player_2"]["Check"] - 0.15) < 1e-6
    assert result.reading_edited and result.explanation_stale
    assert result.explanation == "## Summary\nOriginal explanation."
    assert result.game_context.payoffs[1].value == -4
    assert result.original_game_context.payoffs[1].value == -4  # sliders start from the corrected numbers
    assert result.solution.metadata.solver_type == "deterministic"
    assert result.verification.is_valid


def test_correction_response_carries_flags_and_reading():
    store = SessionStore()
    sid = _session(store, PARKING)
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P1": -4}))
    response = asyncio.run(_format_response(result))
    assert response.metadata.reading_edited and response.metadata.explanation_stale
    assert next(e for e in response.reading.entries if e.id == "P1").value == -4


def test_unknown_entries_and_unsolvable_corrections_are_reported():
    store = SessionStore()
    sid = _session(store, PARKING)
    bad = asyncio.run(_analyzer(store).correct_reading(sid, {"P99": 1}))
    assert not bad.success and "Unknown reading entries" in bad.error_message
    # Half the table missing: the exact solver refuses, and no AI fallback is tried
    store2 = SessionStore()
    sid2 = _session(store2, dict(PARKING, payoffs=PARKING["payoffs"][:4]), game_type="prisoners_dilemma")
    unsolved = asyncio.run(_analyzer(store2).correct_reading(sid2, {"P0": -5}))
    assert not unsolved.success
    assert "exact solver could not use the corrected numbers" in unsolved.error_message


def test_solver_notes_reach_the_user_after_a_correction():
    store = SessionStore()
    sid = _session(store, dict(PARKING, payoffs=PARKING["payoffs"][:6]), game_type="prisoners_dilemma")
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P0": -5}))
    assert any("missing" in w and "0.0" in w for w in result.warnings), result.warnings


def test_group_plan_wording():
    from backend.src.api.routes.analyze import _group_plan
    from backend.src.models.game import EquilibriumResult

    def eq(strategies, kind="nash", pure=True):
        return EquilibriumResult(equilibrium_type=kind, strategies=strategies,
                                 payoffs={k: 0.0 for k in strategies}, is_pure_strategy=pure,
                                 stability_explanation="")
    five = {f"p{i}": ("Go" if i < 3 else "Stay") for i in range(5)}
    assert _group_plan(eq(five)) == "Agree in advance who does what: 3 of 5 choose 'Go', 2 of 5 choose 'Stay'."
    # The scenario's own action order wins over head count
    volunteer = {"a": "Wait", "b": "Volunteer", "c": "Wait"}
    assert _group_plan(eq(volunteer), ["Volunteer", "Wait"]) == (
        "Agree in advance who does what: 1 of 3 choose 'Volunteer', 2 of 3 choose 'Wait'.")
    assert _group_plan(eq({f"p{i}": "Go" for i in range(3)})) is None          # everyone the same
    assert _group_plan(eq({"a": "Bid 60", "b": "Bid 50", "c": "Bid 40"})) is None  # own bids
    assert _group_plan(eq(five, kind="bayesian_nash")) is None
    assert _group_plan(eq({"a": "Go", "b": "Stay"})) is None                   # two players


def test_inspection_game_is_an_outguessing_game():
    """The corrected parking table: no pure equilibrium, not zero-sum -> classified by structure."""
    from backend.src.game_theory.rules import GameClassifier

    corrected = dict(PARKING, payoffs=[dict(p) for p in PARKING["payoffs"]])
    corrected["payoffs"][1]["value"] = -4
    result = GameClassifier().classify(corrected)
    assert result.game_type.value == "matching_pennies"
    # Above the tie-breaker threshold: decided by structure, no AI guess
    assert result.confidence >= 0.6 and "keeping the other guessing" in result.reasoning


def test_mixed_strategies_are_described_in_words():
    from backend.src.api.routes.analyze import _describe_mix

    store = SessionStore()
    sid = _session(store, PARKING)
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P1": -4}))
    response = asyncio.run(_format_response(result))
    assert response.solution.recommended_strategy == "Pay 75% of the time, otherwise Evade"
    assert response.solution.equilibrium.strategies["player_2"] == "Don't check 85% of the time, otherwise Check"
    assert _describe_mix({"A": 0.5, "B": 0.3, "C": 0.2}) == "A 50%, B 30%, C 20%"
