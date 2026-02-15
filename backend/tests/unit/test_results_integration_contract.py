"""
Tests that the backend analysis response shape matches the frontend contract.

Ensures explanation has the six section keys + assumptions, and that the
full AnalysisResponse structure is what the frontend expects.
"""

import pytest
from backend.src.api.routes.analyze import _parse_explanation_sections
from backend.src.models.responses import (
    AnalysisResponse,
    Classification,
    Equilibrium,
    Explanation,
    Metadata,
    Solution,
    InteractiveParam,
    Visualization,
)


# Keys the frontend ExplanationPanel and types/analysis.ts expect
FRONTEND_EXPLANATION_KEYS = {
    "summary",
    "action",
    "opponent_perspective",
    "outcome",
    "insights",
    "caveats",
    "assumptions",
}


def test_parse_explanation_sections_returns_six_parts_plus_assumptions_from_frontend():
    """Parser produces keys that map to frontend ExplanationResult (assumptions come from API separately)."""
    text = """
## Situation Summary
This is a two-player game.

## Recommended Action
You should cooperate.

## Opponent's Perspective
The other party will defect.

## Expected Outcome
Payoffs will be (3, 3).

## Key Insights
Nash equilibrium applies.

## Important Caveats
Rationality is assumed.
"""
    sections = _parse_explanation_sections(text)
    assert "summary" in sections
    assert "action" in sections
    assert "opponent_perspective" in sections
    assert "outcome" in sections
    assert "insights" in sections
    assert "caveats" in sections
    assert "This is a two-player game." in sections["summary"]
    assert "You should cooperate." in sections["action"]


def test_parse_explanation_sections_fallback_when_no_headers():
    """When LLM returns no ## headers, everything goes into summary."""
    text = "Just one paragraph from the LLM."
    sections = _parse_explanation_sections(text)
    assert sections.get("summary") == "Just one paragraph from the LLM."
    # Other keys are not present when no ## headers; frontend uses defaults for missing keys
    assert "action" not in sections or sections.get("action", "").strip() == ""


def test_explanation_model_has_frontend_keys():
    """Explanation Pydantic model serializes to the keys frontend expects."""
    explanation = Explanation(
        summary="S",
        action="A",
        opponent_perspective="O",
        outcome="Out",
        insights="I",
        caveats="C",
        assumptions=["a1", "a2"],
    )
    d = explanation.model_dump()
    for key in FRONTEND_EXPLANATION_KEYS:
        assert key in d, f"Frontend expects explanation.{key}"
    assert isinstance(d["assumptions"], list)
    assert d["assumptions"] == ["a1", "a2"]


def test_analysis_response_has_all_top_level_keys_frontend_expects():
    """AnalysisResponse has the top-level keys the frontend uses (AnalysisResult)."""
    response = AnalysisResponse(
        analysis_id="test-id",
        classification=Classification(
            primary_classification="prisoners_dilemma",
            confidence=0.9,
            reasoning="Two players, two actions.",
        ),
        solution=Solution(
            recommended_strategy="Cooperate",
            expected_outcome="Both get 3",
            equilibrium=Equilibrium(strategies={"p1": "C", "p2": "C"}, payoffs={"p1": 3.0, "p2": 3.0}, type="nash"),
        ),
        explanation=Explanation(
            summary="S",
            action="A",
            opponent_perspective="O",
            outcome="Out",
            insights="I",
            caveats="C",
            assumptions=[],
        ),
        interactive_params={},
        visualization=[
            Visualization(type="matrix", title="Matrix", description="Payoff matrix", data={"rows": [], "cols": [], "cells": []}),
        ],
        metadata=Metadata(processing_time_ms=100, model_used="test", verification_passed=True),
        warnings=[],
    )
    d = response.model_dump(mode="json")
    frontend_top_level = {
        "analysis_id",
        "classification",
        "solution",
        "explanation",
        "interactive_params",
        "visualization",
        "metadata",
        "warnings",
    }
    for key in frontend_top_level:
        assert key in d, f"Frontend expects response.{key}"
    # Frontend reads explanation.* for ExplanationPanel
    for key in FRONTEND_EXPLANATION_KEYS:
        assert key in d["explanation"], f"Frontend expects response.explanation.{key}"
