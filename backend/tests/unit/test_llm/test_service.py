"""Unit tests for LLMService with mocked client."""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.src.llm import LLMService
from backend.src.llm.base import LLMBase
from backend.src.llm.exceptions import ClassificationError, ParsingError


@pytest.fixture
def mock_client():
    client = MagicMock(spec=LLMBase)
    client.complete = AsyncMock()
    client.complete_json = AsyncMock()
    return client


@pytest.fixture
def sample_game_context_dict():
    return {
        "raw_scenario": "Two firms set prices.",
        "players": [
            {"id": "player_1", "label": "Firm A", "role": None},
            {"id": "player_2", "label": "Firm B", "role": None},
        ],
        "actions": {"player_1": ["High", "Low"], "player_2": ["High", "Low"]},
        "payoffs": [],
        "timing": "simultaneous",
        "information": "complete",
        "outside_options": None,
        "power_dynamics": None,
        "constraints": [],
        "confidence": 0.9,
        "ambiguities": [],
    }


class _MockPlayer:
    def __init__(self, label):
        self.label = label


@pytest.fixture
def mock_context(sample_game_context_dict):
    """Context-like object with attributes used by LLMService."""
    try:
        from backend.src.models.game import GameContext
        return GameContext(**sample_game_context_dict)
    except Exception:
        ctx = MagicMock()
        ctx.raw_scenario = sample_game_context_dict["raw_scenario"]
        ctx.players = [_MockPlayer(p["label"]) for p in sample_game_context_dict["players"]]
        ctx.timing = sample_game_context_dict["timing"]
        ctx.information = sample_game_context_dict["information"]
        ctx.outside_options = sample_game_context_dict["outside_options"]
        return ctx


def test_parse_scenario_returns_game_context(mock_client, sample_game_context_dict):
    import asyncio
    mock_client.complete_json.return_value = sample_game_context_dict
    svc = LLMService(mock_client)
    ctx = asyncio.run(svc.parse_scenario("Two firms set prices."))
    assert ctx.raw_scenario == "Two firms set prices."
    assert len(ctx.players) == 2
    assert ctx.timing == "simultaneous"
    mock_client.complete_json.assert_called_once()


def test_parse_scenario_raises_on_invalid_json(mock_client):
    import asyncio
    mock_client.complete_json.side_effect = json.JSONDecodeError("Expecting value", "", 0)
    svc = LLMService(mock_client)
    with pytest.raises(ParsingError, match="invalid|failed"):
        asyncio.run(svc.parse_scenario("Some scenario."))


def test_parse_scenario_raises_on_schema_violation(mock_client):
    import asyncio
    mock_client.complete_json.return_value = {"raw_scenario": "x"}  # missing required
    svc = LLMService(mock_client)
    with pytest.raises(ParsingError):
        asyncio.run(svc.parse_scenario("Some scenario."))


def test_disambiguate_returns_selected_type(mock_client, mock_context):
    import asyncio
    from backend.src.game_theory.definitions import GameType

    mock_client.complete_json.return_value = {
        "selected_type": "nash_bargaining",
        "confidence": 0.85,
        "reasoning": "Fits best.",
    }
    svc = LLMService(mock_client)
    candidates = [(GameType.NASH_BARGAINING, 0.8), (GameType.ULTIMATUM_GAME, 0.6)]
    gt, conf, reason = asyncio.run(svc.disambiguate_classification(mock_context, candidates))
    assert gt == GameType.NASH_BARGAINING
    assert conf == 0.85
    assert "Fits" in reason


def test_disambiguate_validates_selection_in_candidates(mock_client, mock_context):
    import asyncio
    from backend.src.game_theory.definitions import GameType

    mock_client.complete_json.return_value = {
        "selected_type": "unknown_type",
        "confidence": 0.9,
        "reasoning": "Because.",
    }
    svc = LLMService(mock_client)
    candidates = [(GameType.NASH_BARGAINING, 0.8)]
    with pytest.raises(ClassificationError, match="not in the provided candidates"):
        asyncio.run(svc.disambiguate_classification(mock_context, candidates))


def test_explain_returns_markdown_string(mock_client, mock_context):
    import asyncio
    from backend.src.game_theory.definitions import GameType

    mock_client.complete.return_value = "## Situation Summary\n\nThis is a pricing game."
    svc = LLMService(mock_client)
    solution = {"strategies": {"player_1": "High", "player_2": "High"}}
    out = asyncio.run(
        svc.explain_solution(
            mock_context,
            GameType.PRISONERS_DILEMMA,
            solution,
            ["BATNA known."],
        )
    )
    assert "## Situation Summary" in out
    mock_client.complete.assert_called_once()


def test_surface_assumptions_returns_dict(mock_client, mock_context):
    import asyncio
    mock_client.complete_json.return_value = {
        "critical_assumptions": [{"assumption": "A", "impact": "B", "if_wrong": "C"}],
        "adjustable_parameters": [
            {
                "parameter": "P",
                "current_value": "v",
                "reasonable_range": "r",
                "sensitivity": "high",
            }
        ],
    }
    svc = LLMService(mock_client)
    out = asyncio.run(svc.surface_assumptions(mock_context, {"equilibrium": "Nash"}))
    assert "critical_assumptions" in out
    assert "adjustable_parameters" in out
    assert len(out["critical_assumptions"]) == 1
    assert len(out["adjustable_parameters"]) == 1
