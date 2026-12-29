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
    previous.original_game_context = context.model_copy(deep=True)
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
    assert result.original_game_context.payoffs[1].value == -4
    assert result.solution.metadata.solver_type == "deterministic"
    assert result.verification.is_valid


def _food_trucks():
    """Two food trucks choose a place: a game of chicken until one number changes."""
    places = ["Park", "Station"]
    values = {"Park, Park": (300, 300), "Park, Station": (500, 400),
              "Station, Park": (400, 500), "Station, Station": (200, 200)}
    return {
        "raw_scenario": "Two food trucks choose between the park and the station.",
        "players": [{"id": "player_1", "label": "You"}, {"id": "player_2", "label": "Rosa"}],
        "actions": {"player_1": places, "player_2": places},
        "payoffs": [{"player": f"player_{i + 1}", "outcome": outcome, "value": pair[i]}
                    for outcome, pair in values.items() for i in (0, 1)],
        "timing": "simultaneous",
        "information": "complete",
        "confidence": 0.9,
    }


def test_a_game_type_that_no_longer_fits_is_not_shown_as_a_good_match():
    store = SessionStore()
    sid = _session(store, _food_trucks())
    analyzer = _analyzer(store)
    result = asyncio.run(analyzer.correct_reading(sid, {"P0": 450}))
    assert result.success, result.error_message
    # The Park is now always better for the user, so one stable outcome is left
    assert result.solution.equilibrium.strategies == {"player_1": "Park", "player_2": "Station"}
    assert result.verification.is_valid
    note = "Your corrected numbers no longer show the usual pattern of this type of game"
    assert result.classification.confidence < 0.6
    assert result.classification.reasoning.startswith(note)
    assert sum(w.startswith(note) for w in result.warnings) == 1

    # A further correction that still does not fit keeps the note; the original numbers remove it
    store.save(result)
    again = asyncio.run(analyzer.correct_reading(sid, {"P0": 460}))
    assert again.classification.confidence < 0.6 and any(w.startswith(note) for w in again.warnings)
    store.save(again)
    back = asyncio.run(analyzer.correct_reading(sid, {"P0": 300}))
    assert back.classification.primary_classification == "chicken" and back.classification.confidence >= 0.8
    assert not any(w.startswith(note) for w in back.warnings)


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
    stray = {"player": "player_1", "outcome": "Leave the city", "value": 3}
    sid = _session(store, dict(PARKING, payoffs=PARKING["payoffs"] + [stray]), game_type="prisoners_dilemma")
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P0": -5}))
    assert result.success, result.error_message
    assert any("Leave the city" in w for w in result.warnings), result.warnings


def _estimate(context_dict, game_type):
    """The reading shown next to an AI estimate, which is what a game with missing numbers gets."""
    return build_reading(GameContext.model_validate(context_dict), game_type=game_type, solved_exactly=False)


def test_a_missing_payoff_is_never_filled_in():
    store = SessionStore()
    sid = _session(store, dict(PARKING, payoffs=PARKING["payoffs"][:7]), game_type="prisoners_dilemma")
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P0": -5}))
    assert not result.success and result.solution is None
    assert "City" in result.error_message and "for an exact answer" in result.error_message


def test_missing_payoffs_get_empty_boxes_that_lead_to_an_exact_answer():
    partial = dict(PARKING, payoffs=PARKING["payoffs"][:6])
    reading = _estimate(partial, "chicken")
    missing = [e for e in reading.entries if e.source == "missing"]
    assert [(e.id, e.value, e.label) for e in missing] == [
        ("M0-1-1", None, "Driver when: Evade, Don't check"), ("M1-1-1", None, "City when: Evade, Don't check"),
    ]
    assert (reading.matrix.cells[1][1].p1, reading.matrix.cells[1][1].p2) == ("M0-1-1", "M1-1-1")

    store = SessionStore()
    sid = _session(store, partial)
    result = asyncio.run(_analyzer(store).correct_reading(sid, {"P1": -4, "M0-1-1": 0, "M1-1-1": 0}))
    assert result.success, result.error_message
    assert abs(result.solution.equilibrium.mixed_strategy["player_1"]["Pay"] - 0.75) < 1e-6
    after = asyncio.run(_format_response(result)).reading
    assert {e.id for e in after.entries if e.source == "changed"} == {"P1", "P6", "P7"}
    assert not [e for e in after.entries if e.source == "missing"]


def test_missing_walk_away_values_and_half_a_deal_can_be_filled_in():
    deal = {
        "raw_scenario": "Ana and Ben split $100.",
        "players": [{"id": "player_1", "label": "Ana"}, {"id": "player_2", "label": "Ben"}],
        "actions": {"player_1": ["Agree"], "player_2": ["Agree"]},
        "payoffs": [
            {"player": "player_1", "outcome": "Ana gets everything", "value": 100},
            {"player": "player_2", "outcome": "Ben gets everything", "value": 100},
        ],
        "outside_options": {"player_1": 10},
        "timing": "simultaneous", "information": "complete", "confidence": 0.9,
    }
    missing = [e for e in _estimate(deal, "nash_bargaining").entries if e.source == "missing"]
    assert [(e.id, e.label) for e in missing] == [
        ("H0", "Ben when: Ana gets everything"), ("H1", "Ana when: Ben gets everything"), ("O:player_2", "Ben"),
    ]
    store = SessionStore()
    analyzer = _analyzer(store)
    half = asyncio.run(analyzer.correct_reading(_session(store, deal, "nash_bargaining"), {"O:player_2": 30}))
    assert not half.success and 'The payoff of Ben for "Ana gets everything" is missing' in half.error_message
    result = asyncio.run(analyzer.correct_reading(
        _session(store, deal, "nash_bargaining"), {"O:player_2": 30, "H0": 0, "H1": 0}))
    assert result.success, result.error_message
    split = result.solution.bargaining_solution.equilibrium_split
    assert abs(split["player_1"] - 40) < 1e-6 and abs(split["player_2"] - 60) < 1e-6


def test_missing_group_values_can_be_filled_in():
    names = ["Ana", "Ben", "Cem"]
    ids = [f"player_{i}" for i in (1, 2, 3)]
    game = {
        "raw_scenario": "Three shops can work together.",
        "players": [{"id": i, "label": n} for i, n in zip(ids, names)],
        "actions": {i: ["Join", "Stay out"] for i in ids},
        "payoffs": [{"player": i, "outcome": n, "value": 0} for i, n in zip(ids, names)] + [
            {"player": "player_1", "outcome": "Ana, Ben", "value": 60},
            {"player": "player_1", "outcome": "Ana, Cem", "value": 60},
            {"player": "player_1", "outcome": "Ana, Ben, Cem", "value": 90},
        ],
        "timing": "simultaneous", "information": "complete", "confidence": 0.9,
    }
    missing = [e for e in _estimate(game, "coalition_game").entries if e.source == "missing"]
    assert [(e.id, e.label) for e in missing] == [("C1-2", "Ben with Cem")]
    store = SessionStore()
    result = asyncio.run(_analyzer(store).correct_reading(
        _session(store, game, "coalition_game"), {"C1-2": 60}))
    assert result.success, result.error_message
    assert all(abs(v - 30) < 1e-6 for v in result.solution.equilibrium.payoffs.values())


def test_an_exact_answer_never_lists_missing_numbers():
    context = GameContext.model_validate(PARKING)
    assert all(e.source != "missing" for e in build_reading(context, game_type="chicken").entries)
    for bad in ("M0-9-9", "M7-0-0", "Mx", "C9", "C", "H99", "O:nobody"):
        store = SessionStore()
        result = asyncio.run(_analyzer(store).correct_reading(_session(store, PARKING), {bad: 1}))
        assert "Unknown reading entries" in result.error_message, bad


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
