"""
Classification on real parser output for varied user input.

fixtures/live_parses_2026-10-14.json holds what the production model (Qwen3-235B-Instruct,
with the October parse prompt) extracted from the 24 site examples plus 38 scenarios written
in different styles: terse, casual, typos, Spanish, misleading keywords ("deal", "alliance",
"market"), qualitative payoffs, and every game family. Each must classify into an
acceptable type from the rules alone, without the LLM tie-breaker, and the exact solver
must accept every case whose parse carries the payoffs it needs.

Re-generate this file (scratchpad live_robust.py) when the parse prompt or model changes.
"""

import json
from pathlib import Path

import pytest

from backend.src.core.analyzer import DISAMBIGUATION_THRESHOLD
from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.validation_rules import is_valid_result

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "live_parses_2026-10-14.json").read_text(encoding="utf-8")
)
# Parses whose structure an exact solver cannot use, so the AI fallback answers (by design):
# a multi-stage centipede and a 100-person bar game (the parse is capped at 5 players)
LLM_BY_DESIGN = {"centipede", "minority"}


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_live_parse_classifies_correctly(case_id):
    case = CASES[case_id]
    result = GameClassifier().classify(case["context"])
    assert result.game_type.value in case["expected"], result.reasoning
    assert result.confidence >= DISAMBIGUATION_THRESHOLD, (result.confidence, result.reasoning)


@pytest.mark.parametrize("case_id", sorted(set(CASES) - LLM_BY_DESIGN))
def test_live_parse_is_solved_exactly(case_id):
    case = CASES[case_id]
    context = GameContext(**case["context"])
    game_type = GameClassifier().classify(case["context"]).game_type
    result = SolverFactory().solve(context, game_type)
    assert is_valid_result(result, game_type), result.error_message
