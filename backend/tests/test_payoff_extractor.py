"""
Integration tests for LLMPayoffExtractor.

Tests cover:
1. Game tree extraction for sequential games
2. Coalition value extraction for cooperative games
3. Bargaining frontier extraction
4. Auction bid curve extraction
5. Error handling and edge cases
"""

import pytest
from unittest.mock import AsyncMock

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import (
    GameContext,
    Player,
    Payoff,
)
from backend.src.solvers.base import SolverResult
from backend.src.models.game import BargainingSolution, EquilibriumResult
from backend.src.llm.payoff_extractor import (
    LLMPayoffExtractor,
    _get_category,
    _GAME_TREE_TYPES,
    _COALITION_TYPES,
    _BARGAINING_TYPES,
    _AUCTION_TYPES,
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


# --- Category Detection ---

class TestCategoryDetection:
    def test_game_tree_types(self):
        for gt in _GAME_TREE_TYPES:
            assert _get_category(gt) == "GAME_TREE"

    def test_coalition_types(self):
        for gt in _COALITION_TYPES:
            assert _get_category(gt) == "COALITION"

    def test_bargaining_types(self):
        for gt in _BARGAINING_TYPES:
            assert _get_category(gt) == "BARGAINING"

    def test_auction_types(self):
        for gt in _AUCTION_TYPES:
            assert _get_category(gt) == "AUCTION"

    def test_unknown_type(self):
        assert _get_category(GameType.PRISONERS_DILEMMA) == "UNKNOWN"
        assert _get_category(GameType.CHICKEN) == "UNKNOWN"


# --- Game Tree Extraction ---

class TestGameTreeExtraction:
    @pytest.mark.asyncio
    async def test_extract_game_tree_stackelberg(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [
                {"id": "root", "label": "Leader", "player": "player_1", "is_terminal": False},
                {"id": "n1", "label": "Follower after High", "player": "player_2", "is_terminal": False},
                {"id": "n2", "label": "Follower after Low", "player": "player_2", "is_terminal": False},
                {"id": "t1", "label": "High-Match", "is_terminal": True, "payoffs": {"player_1": 8, "player_2": 6}},
                {"id": "t2", "label": "High-Undercut", "is_terminal": True, "payoffs": {"player_1": 4, "player_2": 8}},
                {"id": "t3", "label": "Low-Match", "is_terminal": True, "payoffs": {"player_1": 5, "player_2": 5}},
                {"id": "t4", "label": "Low-Undercut", "is_terminal": True, "payoffs": {"player_1": 3, "player_2": 4}},
            ],
            "edges": [
                {"from": "root", "to": "n1", "action": "High"},
                {"from": "root", "to": "n2", "action": "Low"},
                {"from": "n1", "to": "t1", "action": "Match"},
                {"from": "n1", "to": "t2", "action": "Undercut"},
                {"from": "n2", "to": "t3", "action": "Match"},
                {"from": "n2", "to": "t4", "action": "Undercut"},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            raw_scenario="Leader sets price, follower responds",
            timing="sequential",
        )
        result = await extractor.extract_payoffs(ctx, GameType.STACKELBERG)

        assert result is not None
        assert result["format"] == "GAME_TREE"
        assert "data" in result
        assert len(result["data"]["nodes"]) == 7
        assert len(result["data"]["edges"]) == 6
        mock_provider.complete_json.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_game_tree_entry_deterrence(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [
                {"id": "root", "label": "Entrant", "player": "player_1", "is_terminal": False},
                {"id": "n1", "label": "Incumbent", "player": "player_2", "is_terminal": False},
                {"id": "t1", "label": "Stay Out", "is_terminal": True, "payoffs": {"player_1": 0, "player_2": 10}},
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
        result = await extractor.extract_payoffs(ctx, GameType.ENTRY_DETERRENCE)

        assert result is not None
        assert result["format"] == "GAME_TREE"
        assert len(result["data"]["nodes"]) == 5


# --- Coalition Extraction ---

class TestCoalitionExtraction:
    @pytest.mark.asyncio
    async def test_extract_coalition_values(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {
                "player_1": 10,
                "player_2": 20,
                "player_3": 15,
                "player_1,player_2": 40,
                "player_1,player_3": 35,
                "player_2,player_3": 45,
                "player_1,player_2,player_3": 100,
            },
            "shapley_values": {
                "player_1": 25,
                "player_2": 40,
                "player_3": 35,
            },
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            players=[
                Player(id="player_1", label="Town A"),
                Player(id="player_2", label="Town B"),
                Player(id="player_3", label="Town C"),
            ],
        )
        result = await extractor.extract_payoffs(ctx, GameType.COALITION_GAME)

        assert result is not None
        assert result["format"] == "COALITION"
        assert result["data"]["coalition_values"]["player_1,player_2,player_3"] == 100
        assert result["data"]["shapley_values"]["player_1"] == 25

    @pytest.mark.asyncio
    async def test_extract_cost_sharing_game(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {
                "player_1": 50,
                "player_2": 80,
                "player_1,player_2": 100,
            },
            "shapley_values": {
                "player_1": 35,
                "player_2": 65,
            },
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        result = await extractor.extract_payoffs(ctx, GameType.COST_SHARING_GAME)

        assert result is not None
        assert result["format"] == "COALITION"

    @pytest.mark.asyncio
    async def test_extract_voting_game(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "coalition_values": {
                "player_1": 0,
                "player_2": 0,
                "player_3": 0,
                "player_1,player_2": 1,
                "player_1,player_3": 1,
                "player_2,player_3": 0,
                "player_1,player_2,player_3": 1,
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
                Player(id="player_1", label="Large Shareholder"),
                Player(id="player_2", label="Medium Shareholder"),
                Player(id="player_3", label="Small Shareholder"),
            ],
        )
        result = await extractor.extract_payoffs(ctx, GameType.VOTING_GAME)

        assert result is not None
        assert result["format"] == "COALITION"
        # Voting game: winning coalition = 1, losing = 0
        assert result["data"]["coalition_values"]["player_1,player_2"] == 1


# --- Bargaining Extraction ---

class TestBargainingExtraction:
    @pytest.mark.asyncio
    async def test_extract_bargaining_frontier(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 50000, "player_2": 0},
            "feasible_points": [
                {"x": 50000, "y": 0},
                {"x": 60000, "y": 20000},
                {"x": 70000, "y": 30000},
                {"x": 80000, "y": 20000},
            ],
            "frontier_points": [
                {"x": 50000, "y": 50000},
                {"x": 60000, "y": 40000},
                {"x": 70000, "y": 30000},
                {"x": 80000, "y": 20000},
                {"x": 100000, "y": 0},
            ],
            "solution_point": {"x": 75000, "y": 25000},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            raw_scenario="Employee negotiating salary with employer",
            outside_options={"player_1": 50000, "player_2": 0},
        )
        result = await extractor.extract_payoffs(ctx, GameType.NASH_BARGAINING)

        assert result is not None
        assert result["format"] == "BARGAINING"
        assert result["data"]["disagreement_point"]["player_1"] == 50000
        assert len(result["data"]["frontier_points"]) == 5
        assert result["data"]["solution_point"]["x"] == 75000

    @pytest.mark.asyncio
    async def test_extract_ultimatum_game(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 0, "player_2": 0},
            "feasible_points": [
                {"x": 0, "y": 100},
                {"x": 50, "y": 50},
                {"x": 100, "y": 0},
            ],
            "frontier_points": [
                {"x": 0, "y": 100},
                {"x": 100, "y": 0},
            ],
            "solution_point": {"x": 99, "y": 1},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        result = await extractor.extract_payoffs(ctx, GameType.ULTIMATUM_GAME)

        assert result is not None
        assert result["format"] == "BARGAINING"

    @pytest.mark.asyncio
    async def test_extract_with_solution_context(self):
        """Verify extractor uses solution data when available."""
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "disagreement_point": {"player_1": 50000, "player_2": 0},
            "frontier_points": [{"x": 75000, "y": 25000}],
            "solution_point": {"x": 75000, "y": 25000},
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(outside_options={"player_1": 50000, "player_2": 0})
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
        result = await extractor.extract_payoffs(ctx, GameType.NASH_BARGAINING, solution)

        assert result is not None
        # Verify prompt included solution context
        call_args = mock_provider.complete_json.call_args
        prompt = call_args.kwargs.get("prompt") or call_args.args[0]
        assert "75000" in prompt or "Bargaining split" in prompt


# --- Auction Extraction ---

class TestAuctionExtraction:
    @pytest.mark.asyncio
    async def test_extract_first_price_auction(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "bid_curve_points": [
                {"value": 0, "bid": 0},
                {"value": 20, "bid": 10},
                {"value": 40, "bid": 20},
                {"value": 60, "bid": 30},
                {"value": 80, "bid": 40},
                {"value": 100, "bid": 50},
            ],
            "bidder_points": [
                {"label": "Alice", "value": 100, "bid": 50},
                {"label": "Bob", "value": 80, "bid": 40},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            raw_scenario="Two bidders in a first-price sealed-bid auction",
        )
        result = await extractor.extract_payoffs(ctx, GameType.FIRST_PRICE_AUCTION)

        assert result is not None
        assert result["format"] == "AUCTION"
        assert len(result["data"]["bid_curve_points"]) == 6
        assert len(result["data"]["bidder_points"]) == 2
        assert result["data"]["bidder_points"][0]["label"] == "Alice"

    @pytest.mark.asyncio
    async def test_extract_second_price_auction(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "bid_curve_points": [
                {"value": 0, "bid": 0},
                {"value": 50, "bid": 50},
                {"value": 100, "bid": 100},
            ],
            "bidder_points": [
                {"label": "Bidder 1", "value": 100, "bid": 100},
                {"label": "Bidder 2", "value": 80, "bid": 80},
            ],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        result = await extractor.extract_payoffs(ctx, GameType.SECOND_PRICE_AUCTION)

        assert result is not None
        assert result["format"] == "AUCTION"
        # Vickrey auction: bid = value (truthful bidding)
        assert result["data"]["bid_curve_points"][2]["bid"] == 100


# --- Error Handling ---

class TestErrorHandling:
    @pytest.mark.asyncio
    async def test_unsupported_game_type_returns_none(self):
        mock_provider = AsyncMock()
        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()

        result = await extractor.extract_payoffs(ctx, GameType.PRISONERS_DILEMMA)

        assert result is None
        mock_provider.complete_json.assert_not_called()

    @pytest.mark.asyncio
    async def test_provider_error_returns_none(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.side_effect = RuntimeError("LLM timeout")

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        result = await extractor.extract_payoffs(ctx, GameType.STACKELBERG)

        assert result is None

    @pytest.mark.asyncio
    async def test_invalid_json_returns_none(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.side_effect = ValueError("Invalid JSON")

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context()
        result = await extractor.extract_payoffs(ctx, GameType.COALITION_GAME)

        assert result is None

    @pytest.mark.asyncio
    async def test_empty_context_handled(self):
        mock_provider = AsyncMock()
        mock_provider.complete_json.return_value = {
            "nodes": [],
            "edges": [],
        }

        extractor = LLMPayoffExtractor(mock_provider)
        ctx = _make_context(
            raw_scenario="",  # Empty string instead of None
            payoffs=[],
            actions={},
        )
        result = await extractor.extract_payoffs(ctx, GameType.STACKELBERG)

        assert result is not None
        assert result["format"] == "GAME_TREE"
