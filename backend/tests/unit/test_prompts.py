# backend/tests/unit/test_prompts.py
"""Unit tests for LLM prompt templates (class-based API)."""

from backend.src.llm.prompts import ClassifyPrompt, ExplainPrompt, ParsePrompt


def test_parse_prompt_structure():
    """Parse prompt includes scenario and game theory / JSON guidance."""
    p = ParsePrompt()
    out = p.format(scenario="Test scenario")
    assert "game theory" in out.lower() or "extract" in out.lower()
    assert "JSON" in out or "json" in out.lower()
    assert "Test scenario" in out


def test_all_prompts_request_json_or_are_structured():
    """Parse and Classify use JSON; Explain is free-form but structured."""
    parse_p = ParsePrompt()
    parse_out = parse_p.format(scenario="test")
    assert "JSON" in parse_out or "json" in parse_out.lower()

    classify_p = ClassifyPrompt()
    classify_out = classify_p.format(
        raw_scenario="test",
        players_summary="A, B",
        timing="simultaneous",
        information="complete",
        outside_options="None",
        candidates_formatted="1. prisoners_dilemma (0.8)",
    )
    assert "JSON" in classify_out or "json" in classify_out.lower()

    explain_p = ExplainPrompt()
    explain_out = explain_p.format(
        raw_scenario="test",
        game_type_display_name="Nash Bargaining",
        game_type_description="Two-party division.",
        solution_formatted="{}",
        assumptions="None",
    )
    assert "explain" in explain_out.lower() or "analysis" in explain_out.lower()
