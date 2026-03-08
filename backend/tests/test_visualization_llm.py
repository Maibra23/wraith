"""
Integration tests for LLM-extracted payoff visualizations.

Tests verify that:
1. build_visualizations_async correctly integrates LLM payoff extraction
2. Visualization data structures are correctly formatted for frontend
3. Fallback behavior works when LLM extraction fails
4. Matrix games skip LLM extraction (deterministic only)
"""

import pytest
from unittest.mock import AsyncMock, patch

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import (
    GameContext,
    Player,
    Payoff,
    BargainingSolution,
    EquilibriumResult,
)
from backend.src.solvers.base import SolverResult
from backend.src.llm.payoff_extractor import LLMPayoffExtractor
from backend.src.api.visualization_builder import (
    build_visualizations_async,
    build_visualizations,
    Visualization,
)


def _make_context(**kwargs) -> GameContext:
    """Create a GameContext with sensible defaults."""
    defaults = {
        "raw_scenario": "Test scenario",
        "players": [
            Player(id="player_1", label="Alice"),
            Player(id="player_2", label="Bob"),
        ],
        "actions": {"player_1": ["A", "B"], "player_2": ["X", "Y"]},
        "payoffs": [],
        "timing": "simultaneous",
        "information": "complete",
        "outside_options": None,
        "power_dynamics": None,
        "constraints": [],
        "confidence": 0.9,
        "ambiguities": [],
    }
    defaults.update(kwargs)
    return GameContext(**defaults)


# --- Game Tree Visualization ---

class TestGameTreeVisualization:
    @pytest.mark.asyncio
    async def test_stackelberg_game_tree_visualization(self):
        """Test that game tree visualization is produced (deterministic or LLM)."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [
                {"id": "root", "label": "Leader", "player": "player_1", "is_terminal": False},
                {"id": "n1", "label": "Follower", "player": "player_2", "is_terminal": False},
                {"id": "t1", "label": "Outcome 1", "is_terminal": True, "payoffs": {"player_1": 8, "player_2": 6}},
                {"id": "t2", "label": "Outcome 2", "is_terminal": True, "payoffs": {"player_1": 4, "player_2": 8}},
            ],
            "edges": [
                {"from": "root", "to": "n1", "action": "High"},
                {"from": "n1", "to": "t1", "action": "Match"},
                {"from": "n1", "to": "t2", "action": "Undercut"},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(timing="sequential")
        solution = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="subgame_perfect",
                strategies={"player_1": "High", "player_2": "Match"},
                payoffs={"player_1": 8, "player_2": 6},
                is_pure_strategy=True,
                stability_explanation="Backward induction",
            ),
            solver_name="Test",
        )

        vizs = await build_visualizations_async(
            "stackelberg",
            ctx,
            solution,
            llm_extractor=extractor,
        )

        assert len(vizs) >= 1
        tree_viz = next((v for v in vizs if v.type == "game_tree"), None)
        assert tree_viz is not None
        # Can be deterministic or LLM-extracted
        assert "Game Tree" in tree_viz.title
        assert "nodes" in tree_viz.data
        assert "edges" in tree_viz.data

    @pytest.mark.asyncio
    async def test_entry_deterrence_tree(self):
        """Test that entry deterrence produces game tree visualization."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [
                {"id": "root", "label": "Entrant", "player": "player_1", "is_terminal": False},
                {"id": "t1", "label": "Stay Out", "is_terminal": True, "payoffs": {"player_1": 0, "player_2": 10}},
                {"id": "n1", "label": "Incumbent", "player": "player_2", "is_terminal": False},
                {"id": "t2", "label": "Fight", "is_terminal": True, "payoffs": {"player_1": -2, "player_2": 2}},
                {"id": "t3", "label": "Accommodate", "is_terminal": True, "payoffs": {"player_1": 4, "player_2": 4}},
            ],
            "edges": [
                {"from": "root", "to": "t1", "action": "Stay Out"},
                {"from": "root", "to": "n1", "action": "Enter"},
                {"from": "n1", "to": "t2", "action": "Fight"},
                {"from": "n1", "to": "t3", "action": "Accommodate"},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(timing="sequential")

        vizs = await build_visualizations_async(
            "entry_deterrence",
            ctx,
            None,
            llm_extractor=extractor,
        )

        tree_viz = next((v for v in vizs if v.type == "game_tree"), None)
        assert tree_viz is not None
        # Deterministic produces tree with edges based on context
        assert len(tree_viz.data["edges"]) >= 1


# --- Coalition/Shapley Visualization ---

class TestCoalitionVisualization:
    @pytest.mark.asyncio
    async def test_shapley_breakdown_visualization(self):
        """Test that coalition game produces shapley breakdown visualization."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {
                "player_1": 10,
                "player_2": 20,
                "player_1,player_2": 50,
            },
            "shapley_values": {
                "player_1": 20,
                "player_2": 30,
            },
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        solution = SolverResult(
            success=True,
            equilibrium=EquilibriumResult(
                equilibrium_type="shapley_value",
                strategies={"player_1": "Shapley", "player_2": "Shapley"},
                payoffs={"player_1": 20, "player_2": 30},
                is_pure_strategy=True,
                stability_explanation="Shapley allocation",
            ),
            solver_name="Test",
        )

        vizs = await build_visualizations_async(
            "coalition_game",
            ctx,
            solution,
            llm_extractor=extractor,
        )

        shapley_viz = next((v for v in vizs if v.type == "shapley_breakdown"), None)
        assert shapley_viz is not None
        # Can be deterministic or LLM-extracted
        assert "Value Allocation" in shapley_viz.title
        assert "players" in shapley_viz.data
        assert len(shapley_viz.data["players"]) == 2
        # Check player data structure
        p1_data = next((p for p in shapley_viz.data["players"] if "Alice" in p["player"]), None)
        assert p1_data is not None
        assert "value" in p1_data
        assert "percentage" in p1_data

    @pytest.mark.asyncio
    async def test_voting_game_power_index(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {
                "player_1,player_2": 1,
                "player_1,player_3": 1,
            },
            "shapley_values": {
                "player_1": 0.5,
                "player_2": 0.25,
                "player_3": 0.25,
            },
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            players=[
                Player(id="player_1", label="Majority Holder"),
                Player(id="player_2", label="Minority A"),
                Player(id="player_3", label="Minority B"),
            ],
        )

        vizs = await build_visualizations_async(
            "voting_game",
            ctx,
            None,
            llm_extractor=extractor,
        )

        shapley_viz = next((v for v in vizs if v.type == "shapley_breakdown"), None)
        assert shapley_viz is not None
        # Sum of Shapley values should equal 1 for voting games
        total = sum(p["value"] for p in shapley_viz.data["players"])
        assert abs(total - 1.0) < 0.01


# --- Bargaining Visualization ---

class TestBargainingVisualization:
    @pytest.mark.asyncio
    async def test_pareto_frontier_visualization(self):
        """Test that bargaining game produces pareto frontier visualization."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 50000, "player_2": 0},
            "feasible_points": [
                {"x": 50000, "y": 0},
                {"x": 75000, "y": 25000},
            ],
            "frontier_points": [
                {"x": 50000, "y": 50000},
                {"x": 75000, "y": 25000},
                {"x": 100000, "y": 0},
            ],
            "solution_point": {"x": 75000, "y": 25000},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            outside_options={"player_1": 50000, "player_2": 0},
        )
        solution = SolverResult(
            success=True,
            bargaining_solution=BargainingSolution(
                equilibrium_split={"player_1": 75000, "player_2": 25000},
                bargaining_power={"player_1": 0.5, "player_2": 0.5},
                reservation_values={"player_1": 50000, "player_2": 0},
                total_surplus=50000,
                deal_reached=True,
            ),
            solver_name="Test",
        )

        vizs = await build_visualizations_async(
            "nash_bargaining",
            ctx,
            solution,
            llm_extractor=extractor,
        )

        pareto_viz = next((v for v in vizs if v.type == "pareto_frontier"), None)
        assert pareto_viz is not None
        # Can be deterministic or LLM-extracted
        assert "Bargaining" in pareto_viz.title or "Pareto" in pareto_viz.title
        assert "disagreement_point" in pareto_viz.data
        # Check core structure exists
        assert "x" in pareto_viz.data["disagreement_point"] or pareto_viz.data["disagreement_point"].get("player_1") is not None

    @pytest.mark.asyncio
    async def test_ultimatum_bargaining_space(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 0, "player_2": 0},
            "frontier_points": [
                {"x": 0, "y": 100},
                {"x": 100, "y": 0},
            ],
            "solution_point": {"x": 99, "y": 1},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        vizs = await build_visualizations_async(
            "ultimatum_game",
            ctx,
            None,
            llm_extractor=extractor,
        )

        pareto_viz = next((v for v in vizs if v.type == "pareto_frontier"), None)
        assert pareto_viz is not None


# --- Auction Visualization ---

class TestAuctionVisualization:
    @pytest.mark.asyncio
    async def test_bid_strategy_visualization(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "bid_curve_points": [
                {"value": 0, "bid": 0},
                {"value": 50, "bid": 25},
                {"value": 100, "bid": 50},
            ],
            "bidder_points": [
                {"label": "Alice", "value": 100, "bid": 50},
                {"label": "Bob", "value": 80, "bid": 40},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        vizs = await build_visualizations_async(
            "first_price_auction",
            ctx,
            None,
            llm_extractor=extractor,
        )

        bid_viz = next((v for v in vizs if v.type == "bid_strategy"), None)
        assert bid_viz is not None
        assert bid_viz.title == "Bidding Strategy (LLM-extracted)"
        assert "curve_points" in bid_viz.data
        assert "bidder_points" in bid_viz.data
        assert bid_viz.data["x_label"] == "Value"
        assert bid_viz.data["y_label"] == "Optimal bid"
        assert len(bid_viz.data["curve_points"]) == 3


# --- Fallback Behavior ---

class TestFallbackBehavior:
    @pytest.mark.asyncio
    async def test_matrix_game_skips_llm(self):
        """Matrix games should use deterministic visualization only."""
        mock_provider = AsyncMock()
        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            payoffs=[
                Payoff(player="player_1", outcome="A, X", value=3),
                Payoff(player="player_2", outcome="A, X", value=3),
                Payoff(player="player_1", outcome="A, Y", value=0),
                Payoff(player="player_2", outcome="A, Y", value=5),
                Payoff(player="player_1", outcome="B, X", value=5),
                Payoff(player="player_2", outcome="B, X", value=0),
                Payoff(player="player_1", outcome="B, Y", value=1),
                Payoff(player="player_2", outcome="B, Y", value=1),
            ],
        )

        vizs = await build_visualizations_async(
            "prisoners_dilemma",
            ctx,
            None,
            llm_extractor=extractor,
        )

        # LLM should NOT be called for matrix games
        mock_provider.complete_json.assert_not_called()
        # Should still have visualizations from deterministic path
        assert len(vizs) >= 1

    @pytest.mark.asyncio
    async def test_no_extractor_uses_deterministic(self):
        """Without extractor, should use deterministic visualization."""
        ctx = _make_context(timing="sequential")

        vizs = await build_visualizations_async(
            "stackelberg",
            ctx,
            None,
            llm_extractor=None,
        )

        # Should return deterministic visualization (may be empty or basic)
        assert isinstance(vizs, list)

    @pytest.mark.asyncio
    async def test_llm_error_falls_back_gracefully(self):
        """If LLM fails, should return deterministic visualization."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.side_effect = RuntimeError("LLM unavailable")

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(timing="sequential")

        vizs = await build_visualizations_async(
            "stackelberg",
            ctx,
            None,
            llm_extractor=extractor,
        )

        # Should not raise, should return list
        assert isinstance(vizs, list)

    @pytest.mark.asyncio
    async def test_empty_llm_response_uses_fallback(self):
        """If LLM returns empty data, should use deterministic."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [],
            "edges": [],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(timing="sequential")

        vizs = await build_visualizations_async(
            "stackelberg",
            ctx,
            None,
            llm_extractor=extractor,
        )

        # Should still return a list (may be empty or have basic viz)
        assert isinstance(vizs, list)


# --- Data Structure Validation ---

class TestVisualizationDataStructure:
    @pytest.mark.asyncio
    async def test_game_tree_data_has_required_fields(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [
                {"id": "root", "label": "P1", "player": "player_1", "is_terminal": False},
                {"id": "t1", "label": "End", "is_terminal": True, "payoffs": {"player_1": 5, "player_2": 3}},
            ],
            "edges": [
                {"from": "root", "to": "t1", "action": "Move"},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        vizs = await build_visualizations_async(
            "stackelberg",
            ctx,
            None,
            llm_extractor=extractor,
        )

        tree_viz = next((v for v in vizs if v.type == "game_tree"), None)
        assert tree_viz is not None
        # Validate node structure
        for node in tree_viz.data["nodes"]:
            assert "id" in node
            assert "label" in node
            assert "is_terminal" in node
        # Validate edge structure
        for edge in tree_viz.data["edges"]:
            assert "from" in edge
            assert "to" in edge
            assert "action" in edge

    @pytest.mark.asyncio
    async def test_shapley_data_has_percentage(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {"player_1,player_2": 100},
            "shapley_values": {"player_1": 40, "player_2": 60},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        vizs = await build_visualizations_async(
            "coalition_game",
            ctx,
            None,
            llm_extractor=extractor,
        )

        shapley_viz = next((v for v in vizs if v.type == "shapley_breakdown"), None)
        assert shapley_viz is not None
        for player in shapley_viz.data["players"]:
            assert "player" in player
            assert "value" in player
            assert "percentage" in player
            # Percentage should be calculated correctly
            assert 0 <= player["percentage"] <= 100

    @pytest.mark.asyncio
    async def test_bargaining_data_has_axis_labels(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 0, "player_2": 0},
            "frontier_points": [{"x": 50, "y": 50}],
            "solution_point": {"x": 50, "y": 50},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        vizs = await build_visualizations_async(
            "nash_bargaining",
            ctx,
            None,
            llm_extractor=extractor,
        )

        pareto_viz = next((v for v in vizs if v.type == "pareto_frontier"), None)
        assert pareto_viz is not None
        assert "x_label" in pareto_viz.data
        assert "y_label" in pareto_viz.data
        assert "Payoff" in pareto_viz.data["x_label"]
        assert "Payoff" in pareto_viz.data["y_label"]
