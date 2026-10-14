"""
Classification on real parser output for varied user input.

fixtures/live_parses_2026-10-14.json holds what the production model (Qwen3-Next-80B-Instruct,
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

from backend.src.core.analyzer import DISAMBIGUATION_THRESHOLD, _has_quantitative_detail
from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.models.game import GameContext
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.validation_rules import is_valid_result

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "live_parses_2026-10-14.json").read_text(encoding="utf-8")
)
# Parses whose structure an exact solver cannot use (by design): a multi-stage centipede, and a
# 100-person bar game, which the parse reduces to 3 representative players and no numbers
LLM_BY_DESIGN = {"centipede", "minority"}
# The bar scenario gives no payoff numbers at all ("fun" vs "too crowded"); with no rule match
# the analyzer asks the user for detail instead of guessing an answer
ASKS_FOR_DETAIL = {"minority"}


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_live_parse_classifies_correctly(case_id):
    case = CASES[case_id]
    result = GameClassifier().classify(case["context"])
    assert result.game_type.value in case["expected"], result.reasoning
    if case_id in ASKS_FOR_DETAIL:
        context = GameContext(**case["context"])
        assert result.confidence < DISAMBIGUATION_THRESHOLD and not _has_quantitative_detail(context)
    else:
        assert result.confidence >= DISAMBIGUATION_THRESHOLD, (result.confidence, result.reasoning)


@pytest.mark.parametrize("case_id", sorted(set(CASES) - LLM_BY_DESIGN))
def test_live_parse_is_solved_exactly(case_id):
    case = CASES[case_id]
    context = GameContext(**case["context"])
    game_type = GameClassifier().classify(case["context"]).game_type
    result = SolverFactory().solve(context, game_type)
    assert is_valid_result(result, game_type), result.error_message
