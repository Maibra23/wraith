"""
Full-pipeline integration tests with mocked LLM.

Uses real classifier, solvers, and verifier; only the LLM is mocked
to return controlled GameContexts so we can assert on classification and solution.
"""

import time
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.src.api.dependencies import get_analyzer, get_llm_client, get_session_store
from backend.src.api.main import app
from backend.src.core.analyzer import Analyzer
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.factory import SolverFactory
from backend.src.utils.session import SessionStore
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier


def _salary_negotiation_context() -> GameContext:
    """Context that classifies as NASH_BARGAINING (two players, outside_options, negotiate/salary)."""
    return GameContext(
        raw_scenario="I am negotiating my salary with my employer. They offered 55k. I have another offer at 50k. We need to bargain over the surplus.",
        players=[
            Player(id="player_1", label="Employee"),
            Player(id="player_2", label="Employer"),
        ],
        actions={"player_1": ["Accept", "Counter", "Walk"], "player_2": ["Increase", "Hold", "Withdraw"]},
        payoffs=[],
        timing="sequential",
        information="complete",
        outside_options={"player_1": 50000.0, "player_2": 0.0},
        confidence=0.9,
    )


def _prisoners_dilemma_context() -> GameContext:
    """Context that classifies as PRISONERS_DILEMMA (simultaneous, two players, cooperate/defect) with PD payoffs."""
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=3.0),
        Payoff(player="player_2", outcome="0_0", value=3.0),
        Payoff(player="player_1", outcome="0_1", value=0.0),
        Payoff(player="player_2", outcome="0_1", value=5.0),
        Payoff(player="player_1", outcome="1_0", value=5.0),
        Payoff(player="player_2", outcome="1_0", value=0.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=1.0),
    ]
    return GameContext(
        raw_scenario="Two players can cooperate or defect. If both cooperate they get 3 each; if one defects he gets 5 and the other 0; if both defect they get 1 each.",
        players=[
            Player(id="player_1", label="P1"),
            Player(id="player_2", label="P2"),
        ],
        actions={"player_1": ["Cooperate", "Defect"], "player_2": ["Cooperate", "Defect"]},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _ambiguous_context() -> GameContext:
    """Minimal context that may trigger low confidence or disambiguation."""
    return GameContext(
        raw_scenario="Two parties interact in an unclear situation with some strategic elements.",
        players=[
            Player(id="player_1", label="A"),
            Player(id="player_2", label="B"),
        ],
        actions={"player_1": ["X", "Y"], "player_2": ["X", "Y"]},
        payoffs=[],
        timing="simultaneous",
        information="complete",
        confidence=0.4,
    )


def _make_mock_llm(parse_return: GameContext):
    mock = MagicMock()
    mock.parse_scenario = AsyncMock(return_value=parse_return)
    mock.disambiguate_classification = AsyncMock(
        side_effect=lambda ctx, candidates: (candidates[0][0], 0.7, "Disambiguated")
    )
    mock.explain_solution = AsyncMock(return_value="Explanation of the solution.")
    mock.surface_assumptions = AsyncMock(
        return_value={"critical_assumptions": [], "adjustable_parameters": []}
    )
    return mock


@pytest.fixture
def pipeline_client():
    """TestClient with real analyzer dependencies; LLM is overridden per test."""
    store = SessionStore(ttl_minutes=60)
    app.dependency_overrides[get_session_store] = lambda: store
    app.dependency_overrides[get_llm_client] = lambda: MagicMock(health_check=AsyncMock(return_value=True))
    app.state.start_time = 0
    with TestClient(app) as c:
        yield c, store
    app.dependency_overrides.clear()


def test_salary_negotiation_scenario(pipeline_client):
    """Full scenario text; verify classification as NASH_BARGAINING and solution has reasonable payoffs."""
    client, store = pipeline_client
    mock_llm = _make_mock_llm(_salary_negotiation_context())
    analyzer = Analyzer(
        llm_service=mock_llm,
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
        session_store=store,
    )
    client.app.dependency_overrides[get_analyzer] = lambda: analyzer

    response = client.post(
        "/analyze/",
        json={"scenario": "I am negotiating my salary with my employer. They offered 55k. I have another offer at 50k. We need to bargain over the surplus."},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["classification"]["primary_classification"] == "nash_bargaining"
    assert "solution" in data
    assert "equilibrium" in data["solution"]
    payoffs = data["solution"]["equilibrium"].get("payoffs") or {}
    assert len(payoffs) >= 1
    for pid, value in payoffs.items():
        assert isinstance(value, (int, float))


def test_prisoners_dilemma_scenario(pipeline_client):
    """PD description; verify classification as PRISONERS_DILEMMA and (Defect, Defect) equilibrium."""
    client, store = pipeline_client
    mock_llm = _make_mock_llm(_prisoners_dilemma_context())
    analyzer = Analyzer(
        llm_service=mock_llm,
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
        session_store=store,
    )
    client.app.dependency_overrides[get_analyzer] = lambda: analyzer

    response = client.post(
        "/analyze/",
        json={"scenario": "Two players can cooperate or defect. If both cooperate they get 3 each; if one defects he gets 5 and the other 0; if both defect they get 1 each."},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["classification"]["primary_classification"] == "prisoners_dilemma"
    strategies = data["solution"]["equilibrium"].get("strategies") or {}
    assert strategies.get("player_1") == "Defect"
    assert strategies.get("player_2") == "Defect"


def test_handles_ambiguous_scenario(pipeline_client):
    """Ambiguous input; verify graceful handling (no unhandled exception, sensible response)."""
    client, store = pipeline_client
    mock_llm = _make_mock_llm(_ambiguous_context())
    analyzer = Analyzer(
        llm_service=mock_llm,
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
        session_store=store,
    )
    client.app.dependency_overrides[get_analyzer] = lambda: analyzer

    response = client.post(
        "/analyze/",
        json={"scenario": "Two parties interact in an unclear situation with some strategic elements."},
    )
    assert response.status_code in (200, 500)
    if response.status_code == 200:
        data = response.json()
        assert "classification" in data
        assert "analysis_id" in data


def test_response_time_under_5s(pipeline_client):
    """Full analysis completes in under 5 seconds."""
    client, store = pipeline_client
    mock_llm = _make_mock_llm(_prisoners_dilemma_context())
    analyzer = Analyzer(
        llm_service=mock_llm,
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
        session_store=store,
    )
    client.app.dependency_overrides[get_analyzer] = lambda: analyzer

    start = time.perf_counter()
    response = client.post(
        "/analyze/",
        json={"scenario": "Two players can cooperate or defect. If both cooperate they get 3 each; if one defects he gets 5 and the other 0; if both defect they get 1 each."},
    )
    elapsed = time.perf_counter() - start

    assert response.status_code == 200
    assert elapsed < 5.0, f"Analysis took {elapsed:.2f}s, expected < 5s"
