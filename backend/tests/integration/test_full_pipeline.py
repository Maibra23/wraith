"""
Full-pipeline integration tests with mocked LLM.

Uses real classifier, solvers, and verifier; only the LLM is mocked
to return controlled GameContexts so we can assert on classification and solution.
"""

import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.src.api.dependencies import get_analyzer, get_session_store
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


def _matching_pennies_context() -> GameContext:
    """Context for zero-sum Matching Pennies (Heads/Tails)."""
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=1.0),
        Payoff(player="player_2", outcome="0_0", value=-1.0),
        Payoff(player="player_1", outcome="0_1", value=-1.0),
        Payoff(player="player_2", outcome="0_1", value=1.0),
        Payoff(player="player_1", outcome="1_0", value=-1.0),
        Payoff(player="player_2", outcome="1_0", value=1.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=-1.0),
    ]
    return GameContext(
        raw_scenario="Two players show heads or tails simultaneously. Match or mismatch. Zero-sum game.",
        players=[
            Player(id="player_1", label="Matcher"),
            Player(id="player_2", label="Mismatcher"),
        ],
        actions={"player_1": ["Heads", "Tails"], "player_2": ["Heads", "Tails"]},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _stackelberg_context() -> GameContext:
    """Context for Stackelberg leader-follower game."""
    return GameContext(
        raw_scenario="Leader firm sets quantity first, follower observes and sets quantity. Stackelberg duopoly.",
        players=[
            Player(id="player_1", label="Leader"),
            Player(id="player_2", label="Follower"),
        ],
        actions={
            "player_1": ["High", "Low"],
            "player_2": ["High", "Low"],
        },
        payoffs=[
            Payoff(player="player_1", outcome="High, High", value=4.0),
            Payoff(player="player_2", outcome="High, High", value=3.0),
            Payoff(player="player_1", outcome="High, Low", value=2.0),
            Payoff(player="player_2", outcome="High, Low", value=4.0),
            Payoff(player="player_1", outcome="Low, High", value=3.0),
            Payoff(player="player_2", outcome="Low, High", value=2.0),
            Payoff(player="player_1", outcome="Low, Low", value=1.0),
            Payoff(player="player_2", outcome="Low, Low", value=1.0),
        ],
        timing="sequential",
        information="complete",
        confidence=0.9,
    )


def _coalition_context() -> GameContext:
    """Context for coalition game (characteristic function)."""
    return GameContext(
        raw_scenario="Three players form coalitions. Characteristic function and Shapley value.",
        players=[
            Player(id="player_1", label="A"),
            Player(id="player_2", label="B"),
            Player(id="player_3", label="C"),
        ],
        actions={"player_1": ["In"], "player_2": ["In"], "player_3": ["In"]},
        payoffs=[
            Payoff(player="player_1", outcome="player_1", value=2.0),
            Payoff(player="player_1", outcome="player_2", value=1.0),
            Payoff(player="player_1", outcome="player_3", value=1.0),
            Payoff(player="player_1", outcome="player_1,player_2", value=5.0),
            Payoff(player="player_1", outcome="player_1,player_3", value=4.0),
            Payoff(player="player_1", outcome="player_2,player_3", value=3.0),
            Payoff(player="player_1", outcome="player_1,player_2,player_3", value=8.0),
        ],
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _first_price_auction_context() -> GameContext:
    """Context for first-price sealed-bid auction (valuations as payoffs)."""
    return GameContext(
        raw_scenario="Two bidders in a first-price sealed-bid auction. Highest bid wins.",
        players=[
            Player(id="player_1", label="Bidder 1"),
            Player(id="player_2", label="Bidder 2"),
        ],
        actions={"player_1": ["Bid"], "player_2": ["Bid"]},
        payoffs=[
            Payoff(player="player_1", outcome="value", value=100.0),
            Payoff(player="player_2", outcome="value", value=80.0),
        ],
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _async_analyzer_override(analyzer):
    """Return an async dependency override for get_analyzer."""
    async def _():
        return analyzer
    return _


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
def mock_llm_provider():
    """Mock LLM provider for pipeline tests (avoids loading real model)."""
    provider = MagicMock()
    provider.health_check = AsyncMock(return_value=True)
    provider.initialize = AsyncMock(return_value=True)
    provider.close = AsyncMock(return_value=None)
    provider.is_loaded = True
    provider.get_status = MagicMock(
        return_value={"loaded": True, "active_model": "mock", "model_path": None, "config": {}}
    )
    return provider


@pytest.fixture
def pipeline_client(mock_llm_provider):
    """TestClient with real analyzer dependencies; LLM is overridden per test."""
    store = SessionStore(ttl_minutes=60)
    with patch("backend.src.llm.get_llm_provider", return_value=mock_llm_provider), patch(
        "backend.src.api.routes.health.get_llm_provider", return_value=mock_llm_provider
    ), patch("backend.src.api.main.get_llm_provider", return_value=mock_llm_provider):
        app.dependency_overrides[get_session_store] = lambda: store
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
    client.app.dependency_overrides[get_analyzer] = _async_analyzer_override(analyzer)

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
    client.app.dependency_overrides[get_analyzer] = _async_analyzer_override(analyzer)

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
    client.app.dependency_overrides[get_analyzer] = _async_analyzer_override(analyzer)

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
    client.app.dependency_overrides[get_analyzer] = _async_analyzer_override(analyzer)

    start = time.perf_counter()
    response = client.post(
        "/analyze/",
        json={"scenario": "Two players can cooperate or defect. If both cooperate they get 3 each; if one defects he gets 5 and the other 0; if both defect they get 1 each."},
    )
    elapsed = time.perf_counter() - start

    assert response.status_code == 200
    assert elapsed < 5.0, f"Analysis took {elapsed:.2f}s, expected < 5s"


# All game-type categories (with mocked LLM) to verify pipeline + solver per type
_GAME_TYPE_CASES = [
    ("prisoners_dilemma", _prisoners_dilemma_context, "Two players cooperate or defect; both defect equilibrium."),
    ("nash_bargaining", _salary_negotiation_context, "Salary negotiation with outside options; Nash bargaining."),
    ("matching_pennies", _matching_pennies_context, "Heads or tails, match or mismatch, zero-sum."),
    ("stackelberg", _stackelberg_context, "Leader sets quantity first, follower observes. Stackelberg duopoly."),
    ("coalition_game", _coalition_context, "Three players, coalitions, characteristic function, Shapley."),
    ("first_price_auction", _first_price_auction_context, "Two bidders, first-price sealed-bid auction."),
]


@pytest.mark.parametrize("expected_classification,context_factory,scenario_text", _GAME_TYPE_CASES)
def test_all_game_type_categories(pipeline_client, expected_classification, context_factory, scenario_text):
    """Verify full pipeline (classify + solve) for each game-type category with mocked LLM."""
    client, store = pipeline_client
    mock_llm = _make_mock_llm(context_factory())
    analyzer = Analyzer(
        llm_service=mock_llm,
        solver_factory=SolverFactory(),
        verifier=EquilibriumVerifier(),
        session_store=store,
    )
    client.app.dependency_overrides[get_analyzer] = _async_analyzer_override(analyzer)

    response = client.post("/analyze/", json={"scenario": scenario_text})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["classification"]["primary_classification"] == expected_classification, (
        f"Expected {expected_classification}, got {data['classification']['primary_classification']}"
    )
    assert "solution" in data
    assert data["solution"] is not None
    # Solver should have produced a result (equilibrium or bargaining_solution or similar)
    sol = data["solution"]
    assert sol.get("equilibrium") is not None or sol.get("recommended_strategy"), (
        "Solution should contain equilibrium or recommended_strategy"
    )
    # Visualization: API must return at least one valid viz for each game type
    valid_viz_types = frozenset({
        "matrix", "bar", "game_tree", "pareto_frontier", "timeline",
        "strategy_simplex", "shapley_breakdown", "none",
    })
    assert "visualization" in data
    viz_list = data["visualization"]
    assert isinstance(viz_list, list), "visualization must be a list"
    assert len(viz_list) >= 1, f"Expected at least one visualization for {expected_classification}"
    for v in viz_list:
        assert v.get("type") in valid_viz_types, f"Unknown visualization type: {v.get('type')}"
        assert "data" in v
    non_none = [v for v in viz_list if v.get("type") != "none"]
    assert len(non_none) >= 1, (
        f"Expected at least one non-none visualization for {expected_classification}, got {viz_list}"
    )
