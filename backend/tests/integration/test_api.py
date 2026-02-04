"""
Integration tests for the analysis API using FastAPI TestClient with mocked dependencies.
"""

import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.src.api.dependencies import get_analyzer, get_llm_client, get_session_store
from backend.src.api.main import app
from backend.src.core.analyzer import AnalysisResult, AnalysisStep
from backend.src.models.game import GameClassification, GameContext, Player
from backend.src.solvers.base import SolverResult
from backend.src.utils.session import SessionStore
from backend.src.verifiers.equilibrium import VerificationResult


def _make_mock_analysis_result(session_id: str, explanation: str = "Test explanation.") -> AnalysisResult:
    return AnalysisResult(
        session_id=session_id,
        success=True,
        game_context=GameContext(
            raw_scenario="Two players negotiate.",
            players=[
                Player(id="player_1", label="P1"),
                Player(id="player_2", label="P2"),
            ],
            actions={"player_1": ["A", "B"], "player_2": ["A", "B"]},
            payoffs=[],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        ),
        classification=GameClassification(
            primary_classification="prisoners_dilemma",
            confidence=0.85,
            reasoning="Test reasoning",
        ),
        solution=SolverResult(success=True, solver_name="matrix"),
        verification=VerificationResult(is_valid=True),
        explanation=explanation,
        current_step=AnalysisStep.EXPLANATION,
        assumptions=[],
        adjustable_parameters=[],
    )


@pytest.fixture
def mock_llm_client():
    client = MagicMock()
    client.health_check = AsyncMock(return_value=True)
    return client


@pytest.fixture
def shared_session_store():
    return SessionStore(ttl_minutes=60)


@pytest.fixture
def mock_analyzer(shared_session_store):
    analyzer = MagicMock()
    analyzer.analyze = AsyncMock(side_effect=lambda scenario: _make_mock_analysis_result(str(uuid.uuid4())))
    analyzer.refine = AsyncMock(
        side_effect=lambda session_id, param_updates: _make_mock_analysis_result(
            session_id, explanation="Refined explanation."
        )
    )
    analyzer.session_store = shared_session_store
    return analyzer


@pytest.fixture
def client(mock_llm_client, shared_session_store, mock_analyzer):
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_session_store] = lambda: shared_session_store
    app.dependency_overrides[get_analyzer] = lambda: mock_analyzer
    app.state.start_time = 0
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health_endpoint(client):
    """GET /health returns status."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert data["status"] in ("healthy", "degraded")
    assert "qwen" in data
    assert "uptime_seconds" in data


def test_analyze_returns_result(client):
    """POST /analyze with scenario returns session_id and results."""
    response = client.post(
        "/analyze/",
        json={"scenario": "Two firms compete on price. Each can set high or low."},
    )
    assert response.status_code == 200
    data = response.json()
    assert "analysis_id" in data
    assert data["analysis_id"]
    assert "classification" in data
    assert data["classification"]["primary_classification"]
    assert "solution" in data
    assert "explanation" in data
    assert "metadata" in data


def test_get_session(client):
    """Analyze, then GET by session_id returns same result."""
    post_response = client.post(
        "/analyze/",
        json={"scenario": "Two firms compete on price. Each can set high or low."},
    )
    assert post_response.status_code == 200
    session_id = post_response.json()["analysis_id"]

    get_response = client.get(f"/analyze/{session_id}")
    assert get_response.status_code == 200
    get_data = get_response.json()
    assert get_data["analysis_id"] == session_id
    assert get_data["classification"]["primary_classification"] == post_response.json()["classification"]["primary_classification"]


def test_refine_updates_result(client):
    """Analyze, then POST refine; result is updated."""
    post_response = client.post(
        "/analyze/",
        json={"scenario": "Two firms compete on price. Each can set high or low."},
    )
    assert post_response.status_code == 200
    session_id = post_response.json()["analysis_id"]

    refine_response = client.post(
        f"/analyze/{session_id}/refine",
        json={
            "analysis_id": session_id,
            "param_adjustments": {"bargaining_power": 0.6},
        },
    )
    assert refine_response.status_code == 200
    refine_data = refine_response.json()
    assert refine_data["analysis_id"] == session_id
    assert "explanation" in refine_data


def test_404_for_unknown_session(client):
    """GET unknown session_id returns 404."""
    response = client.get(f"/analyze/{uuid.uuid4()}")
    assert response.status_code == 404
    assert "not found" in response.json().get("detail", "").lower()
