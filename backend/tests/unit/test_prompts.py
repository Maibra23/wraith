# backend/tests/unit/test_prompts.py
from src.llm.prompts import prompt_parse_context, prompt_classify_game, prompt_solve_game, prompt_explain_solution
def test_parse_context_prompt_structure():
    prompt = prompt_parse_context("Test scenario", "en")
    assert "SYSTEM_PROMPT" in prompt or "game theory" in prompt.lower()
    assert "JSON" in prompt
    assert "Test scenario" in prompt

def test_all_prompts_request_json():
    """Ensure all prompts enforce JSON output"""
    prompts = [
        prompt_parse_context("test", "en"),
        prompt_classify_game({}),
        prompt_solve_game({}, {}),
        prompt_explain_solution({}, {}, {}, "en")
    ]
    
    for prompt in prompts:
        assert "JSON" in prompt or "json" in prompt