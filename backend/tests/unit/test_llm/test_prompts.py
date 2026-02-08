"""Unit tests for LLM prompt templates."""

from backend.src.llm.prompts import ClassifyPrompt, ExplainPrompt, ParsePrompt


def test_parse_prompt_format_includes_scenario():
    p = ParsePrompt()
    out = p.format(scenario="Two firms set prices.")
    assert "Two firms set prices." in out
    assert "Analyze this scenario" in out


def test_parse_prompt_system_prompt_exists():
    p = ParsePrompt()
    assert p.system_prompt
    assert "game theory expert" in p.system_prompt.lower()
    assert "extract" in p.system_prompt.lower()


def test_parse_prompt_schema_valid():
    p = ParsePrompt()
    schema = p.output_schema
    assert schema is not None
    assert "raw_scenario" in schema.get("required", [])
    assert "players" in schema.get("properties", {})


def test_classify_prompt_format_includes_candidates():
    p = ClassifyPrompt()
    out = p.format(
        raw_scenario="Negotiation.",
        players_summary="A, B",
        timing="sequential",
        information="complete",
        outside_options="None",
        candidates_formatted="1. nash_bargaining (0.8)\n2. ultimatum (0.6)",
    )
    assert "1. nash_bargaining" in out
    assert "2. ultimatum" in out
    assert "Negotiation." in out


def test_explain_prompt_format_includes_solution():
    p = ExplainPrompt()
    out = p.format(
        raw_scenario="Salary negotiation.",
        game_type_display_name="Nash Bargaining",
        game_type_description="Two-party division.",
        solution_formatted='{"strategies": {}}',
        assumptions="BATNA known.",
    )
    assert "Salary negotiation." in out
    assert "Nash Bargaining" in out
    assert '{"strategies": {}}' in out
    assert "BATNA known." in out


def test_explain_prompt_no_json_schema():
    p = ExplainPrompt()
    assert p.output_schema is None
