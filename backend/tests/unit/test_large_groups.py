"""
Suggestion 11: large groups (a 100-person bar, a town) are parsed as 3 representative players
plus a group rule with `group_size`, and solved by head-count instead of handed to the AI.
"""

import time

import pytest

from backend.src.api.visualization_builder import build_visualizations
from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.llm.prompts.parse import ParsePrompt, _is_large_group
from backend.src.models.game import GameContext
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.nplayer import NPlayerGameSolver
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier
from backend.src.verifiers.status import VerificationStatus

BAR = ("100 people decide independently whether to go to a bar on Thursday. Going is fun (+10) "
       "unless more than 60 go; then it's too crowded (-10). Staying home is worth 0.")


def _group(actions, rule, raw=BAR):
    return GameContext.model_validate({
        "raw_scenario": raw,
        "players": [{"id": f"player_{i}", "label": f"Person {i}"} for i in (1, 2, 3)],
        "actions": {f"player_{i}": list(actions) for i in (1, 2, 3)},
        "payoffs": [],
        "timing": "simultaneous",
        "information": "complete",
        "confidence": 0.8,
        "group_payoff_rule": rule,
    })


def _bar(size=100, limit=60):
    return _group(["Go", "Stay home"], {
        "counted_action": "Go", "group_size": size, "payoffs": [],
        "amounts": {"own_amount": 10, "crowd_limit": limit, "crowd_amount": -20},
    })


def _volunteer(size=50):
    return _group(["Volunteer", "Wait"], {
        "counted_action": "Volunteer", "group_size": size, "payoffs": [],
        "amounts": {"own_amount": -20, "threshold": 1, "threshold_amount": 60},
    }, raw=f"{size} neighbours: one volunteer is enough to fix the road.")


class TestParseExpansion:
    def test_amounts_cover_every_head_count_of_the_whole_group(self):
        rule = _bar().group_payoff_rule
        assert rule.group_size == 100 and len(rule.payoffs) == 200
        pay = {(e.action, e.total): e.value for e in rule.payoffs}
        assert pay[("Go", 60)] == 10 and pay[("Go", 61)] == -10  # crowded only above the limit
        assert pay[("Stay home", 99)] == 0

    @pytest.mark.parametrize("size", [3, 2, 0, -5, 50_000, "many"])
    def test_unusable_group_size_is_dropped_not_fatal(self, size):
        rule = _group(["Go", "Stay home"], {
            "counted_action": "Go", "group_size": size, "payoffs": [],
            "amounts": {"own_amount": 10, "crowd_limit": 2, "crowd_amount": -20},
        }).group_payoff_rule
        assert rule is not None and rule.group_size is None
        assert max(e.total for e in rule.payoffs) == 3  # just the 3 listed players


class TestHeadCountSolver:
    def test_bar_fills_up_to_the_limit(self):
        ctx = _bar()
        result = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME)
        assert result.success, result.error_message
        eq = result.equilibrium
        assert eq.group_counts == {"Go": 60, "Stay home": 40}
        assert eq.group_plan == "Agree in advance who does what: 60 of 100 choose 'Go', 40 of 100 choose 'Stay home'."
        assert eq.payoffs == {"60 of 100": 10, "40 of 100": 0}
        assert "group of 100" in result.warnings[0]
        # Without coordination, everyone mixes; the mixed answer is listed too
        mixed = [e for e in result.all_equilibria if not e.is_pure_strategy]
        assert len(mixed) == 1
        p = mixed[0].mixed_strategy["Each of the 100"]["Go"]
        assert 0.55 < p < 0.62

    def test_large_volunteer_dilemma(self):
        result = NPlayerGameSolver().solve(_volunteer(), GameType.VOLUNTEER_DILEMMA)
        eq = result.equilibrium
        assert eq.group_counts == {"Volunteer": 1, "Wait": 49}
        assert eq.payoffs == {"1 of 50": 40, "49 of 50": 60}

    def test_public_good_where_free_riding_dominates(self):
        ctx = _group(["Contribute", "Skip"], {
            "counted_action": "Contribute", "group_size": 200, "payoffs": [],
            "amounts": {"own_amount": -10, "per_count_amount": 2},
        }, raw="200 residents can each pay $10 into a park fund; every $10 adds $2 of value for everyone.")
        eq = NPlayerGameSolver().solve(ctx, GameType.PUBLIC_GOODS).equilibrium
        assert eq.group_counts == {"Contribute": 0, "Skip": 200}
        assert eq.group_plan == "Everyone chooses 'Skip'."

    def test_incomplete_rule_refuses_instead_of_guessing(self):
        ctx = _group(["Go", "Stay home"], {
            "counted_action": "Go", "group_size": 100,
            "payoffs": [{"action": "Go", "total": 1, "value": 10}, {"action": "Stay home", "total": 0, "value": 0}],
        })
        result = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME)
        assert not result.success and "2 of the 200 cases" in result.error_message

    def test_a_town_of_ten_thousand_is_fast(self):
        start = time.perf_counter()
        result = NPlayerGameSolver().solve(_bar(size=10_000, limit=6_000), GameType.MINORITY_GAME)
        assert result.success and result.equilibrium.group_counts["Go"] == 6_000
        assert time.perf_counter() - start < 10


class TestVerification:
    def test_head_count_answer_is_verified(self):
        ctx = _bar()
        result = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME)
        for eq in result.all_equilibria:
            v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
            assert v.status == VerificationStatus.VERIFIED, v.reason

    def test_wrong_head_count_fails(self):
        ctx = _bar()
        eq = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME).equilibrium
        wrong = eq.model_copy(update={"group_counts": {"Go": 70, "Stay home": 30}})
        v = EquilibriumVerifier().verify_equilibrium(wrong, ctx)
        assert v.status == VerificationStatus.FAILED and "gains" in v.reason


class TestClassificationAndCharts:
    def test_shape_of_the_whole_group_decides_the_type(self):
        assert GameClassifier().classify(_bar().model_dump()).game_type == GameType.MINORITY_GAME
        assert GameClassifier().classify(_volunteer().model_dump()).game_type == GameType.VOLUNTEER_DILEMMA

    def test_factory_solves_exactly_not_with_the_ai(self):
        ctx = _bar()
        result = SolverFactory().solve(ctx, GameType.MINORITY_GAME)
        assert result.success and "LLM" not in result.solver_name

    def test_incentive_chart_samples_head_counts_and_shows_the_answer(self):
        ctx = _bar()
        result = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME)
        vizs = build_visualizations("minority_game", ctx, result)
        chart = next(v for v in vizs if v.title == "Your payoff by what the others do")
        labels = chart.data["labels"]
        assert len(labels) <= 23
        assert "59 of 99 others: Go" in labels and "60 of 99 others: Go" in labels
        assert "sample" in chart.description


class TestPromptGate:
    @pytest.mark.parametrize("text", [
        BAR,
        "A town of 5,000 residents decides whether to conserve water.",
        "Hundreds of commuters choose between the highway and the train.",
        "30 students can each report a broken heater.",
    ])
    def test_large_groups_get_the_head_count_instructions(self, text):
        assert _is_large_group(text)
        prompt = ParsePrompt()
        assert "LARGE GROUP" in prompt.format(scenario=text)
        rule = prompt.schema_for(text)["properties"]["group_payoff_rule"]["properties"]
        assert "group_size" in rule and "crowd_limit" in rule["amounts"]["properties"]

    @pytest.mark.parametrize("text", [
        "Five neighbours each decide whether to chip in $20 for streetlights.",
        "Two firms set prices; profits are $15M vs $10M.",
        "A $100 fine for 3 drivers who speed.",
        "In 2026 students at our school ...",
        "Each of the 10 members pays $30.",
    ])
    def test_everyone_else_keeps_the_measured_prompt(self, text):
        assert not _is_large_group(text)
        prompt = ParsePrompt()
        assert "LARGE GROUP" not in prompt.format(scenario=text)
        assert prompt.schema_for(text) is prompt.output_schema


def test_results_page_leads_with_the_group_plan():
    import asyncio

    from backend.src.api.routes.analyze import _format_response
    from backend.src.core.analyzer import AnalysisResult
    from backend.src.models.game import GameClassification

    ctx = _bar()
    solution = NPlayerGameSolver().solve(ctx, GameType.MINORITY_GAME)
    result = AnalysisResult(
        session_id="00000000-0000-4000-8000-000000000000", success=True, game_context=ctx,
        classification=GameClassification(primary_classification="minority_game", confidence=0.88,
                                          reasoning="r", alternative_classifications=[]),
        solution=solution, explanation="## Summary\nx",
    )
    response = asyncio.run(_format_response(result))
    assert response.solution.recommended_strategy.startswith("Agree in advance who does what: 60 of 100")
    assert response.solution.equilibrium.payoffs == {"60 of 100": 10, "40 of 100": 0}
    assert any("Each of the 100" in eq.strategies for eq in response.solution.other_equilibria)
