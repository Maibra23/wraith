"""
LLM-based payoff extraction for non-matrix game visualizations.

When deterministic payoff extraction fails (e.g. game tree, coalition values,
bargaining frontier), uses the LLM to infer payoff structures from the game
context and solution.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional, Set

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext
from backend.src.solvers.base import SolverResult

logger = logging.getLogger(__name__)

_GAME_TREE_TYPES: Set[GameType] = {
    GameType.STACKELBERG,
    GameType.CENTIPEDE,
    GameType.TRUST_GAME,
    GameType.ENTRY_DETERRENCE,
    GameType.BEER_QUICHE,
    GameType.JOB_MARKET_SIGNALING,
    GameType.CHEAP_TALK,
}

_COALITION_TYPES: Set[GameType] = {
    GameType.COALITION_GAME,
    GameType.COST_SHARING_GAME,
    GameType.VOTING_GAME,
}

_BARGAINING_TYPES: Set[GameType] = {
    GameType.NASH_BARGAINING,
    GameType.ULTIMATUM_GAME,
    GameType.ALTERNATING_OFFERS,
    GameType.DIVIDE_DOLLAR,
    GameType.KALAI_SMORODINSKY,
}

_AUCTION_TYPES: Set[GameType] = {
    GameType.FIRST_PRICE_AUCTION,
    GameType.SECOND_PRICE_AUCTION,
    GameType.ALL_PAY_AUCTION,
    GameType.COMMON_VALUE_AUCTION,
}

_GAME_TREE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "nodes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "label": {"type": "string"},
                    "player": {"type": "string"},
                    "is_terminal": {"type": "boolean"},
                    "payoffs": {"type": "object"},
                },
            },
        },
        "edges": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "from": {"type": "string"},
                    "to": {"type": "string"},
                    "action": {"type": "string"},
                },
            },
        },
    },
    "required": ["nodes", "edges"],
}

_COALITION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "coalition_values": {
            "type": "object",
            "description": "Map of coalition identifier (comma-separated player ids) to value",
        },
        "shapley_values": {
            "type": "object",
            "description": "Map of player_id to Shapley value",
        },
    },
    "required": ["coalition_values"],
}

_BARGAINING_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "disagreement_point": {
            "type": "object",
            "description": "Map of player_id to BATNA value",
        },
        "feasible_points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
            },
        },
        "frontier_points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
            },
        },
        "solution_point": {
            "type": "object",
            "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
        },
    },
    "required": ["disagreement_point"],
}

_AUCTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "bid_curve_points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "number"},
                    "bid": {"type": "number"},
                },
            },
        },
        "bidder_points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "value": {"type": "number"},
                    "bid": {"type": "number"},
                },
            },
        },
    },
    "required": ["bid_curve_points"],
}


def _get_category(game_type: GameType) -> str:
    if game_type in _GAME_TREE_TYPES:
        return "GAME_TREE"
    if game_type in _COALITION_TYPES:
        return "COALITION"
    if game_type in _BARGAINING_TYPES:
        return "BARGAINING"
    if game_type in _AUCTION_TYPES:
        return "AUCTION"
    return "UNKNOWN"


def _format_context_for_extraction(
    context: GameContext,
    game_type: GameType,
    solution: Optional[SolverResult],
) -> str:
    lines = [f"Game type: {game_type.value}"]
    lines.append(f"Scenario: {context.raw_scenario or '(none)'}")
    lines.append(f"Players: {', '.join(p.label or p.id for p in context.players)}")
    if context.actions:
        lines.append(f"Actions: {json.dumps(context.actions)}")
    if context.payoffs:
        payoff_strs = [
            f"  {p.player}: outcome='{p.outcome}' value={p.value}"
            for p in context.payoffs
        ]
        lines.append("Payoffs:\n" + "\n".join(payoff_strs))
    if solution and solution.equilibrium:
        eq = solution.equilibrium
        lines.append(f"Equilibrium strategies: {json.dumps(eq.strategies)}")
        lines.append(f"Equilibrium payoffs: {json.dumps(eq.payoffs)}")
    if solution and solution.bargaining_solution:
        bs = solution.bargaining_solution
        lines.append(f"Bargaining split: {json.dumps(bs.equilibrium_split)}")
        lines.append(f"Reservation values: {json.dumps(bs.reservation_values)}")
        lines.append(f"Total surplus: {bs.total_surplus}")
    return "\n".join(lines)


class LLMPayoffExtractor:
    """Extracts structured payoff data from game context using LLM for visualization."""

    def __init__(self, provider: Any) -> None:
        self._provider = provider

    async def extract_payoffs(
        self,
        context: GameContext,
        game_type: GameType,
        solution: Optional[SolverResult] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Extract payoff structure for visualization.

        Returns a dict with format-specific data, or None if extraction fails.
        The 'format' key indicates the visualization category.
        """
        category = _get_category(game_type)
        if category == "UNKNOWN":
            return None

        try:
            ctx_text = _format_context_for_extraction(context, game_type, solution)

            if category == "GAME_TREE":
                return await self._extract_game_tree(ctx_text)
            elif category == "COALITION":
                return await self._extract_coalition(ctx_text)
            elif category == "BARGAINING":
                return await self._extract_bargaining(ctx_text)
            elif category == "AUCTION":
                return await self._extract_auction(ctx_text)
        except Exception as e:
            logger.warning("LLM payoff extraction failed for %s: %s", game_type.value, e)
            return None
        return None

    async def _extract_game_tree(self, ctx_text: str) -> Optional[Dict[str, Any]]:
        prompt = f"""Extract the game tree structure from this game:

{ctx_text}

Build a tree with decision nodes and terminal nodes.
- Decision nodes: id, label (player name), player, is_terminal=false
- Terminal nodes: id, label (outcome description), is_terminal=true, payoffs (map of player to value)
- Edges: from node id, to node id, action label

Return JSON with nodes and edges arrays."""

        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_GAME_TREE_SCHEMA,
            system_prompt="You are a game theory visualization assistant. Return only valid JSON.",
            temperature=0.2,
        )
        return {"format": "GAME_TREE", "data": raw}

    async def _extract_coalition(self, ctx_text: str) -> Optional[Dict[str, Any]]:
        prompt = f"""Extract coalition values from this cooperative game:

{ctx_text}

For each possible coalition (subset of players), determine its value v(S).
Use player IDs (player_1, player_2, etc.) as keys, comma-separated for coalitions.
Also compute Shapley values if possible.

Return JSON with coalition_values and optionally shapley_values."""

        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_COALITION_SCHEMA,
            system_prompt="You are a game theory visualization assistant. Return only valid JSON.",
            temperature=0.2,
        )
        return {"format": "COALITION", "data": raw}

    async def _extract_bargaining(self, ctx_text: str) -> Optional[Dict[str, Any]]:
        prompt = f"""Extract the bargaining space from this game:

{ctx_text}

Determine:
1. Disagreement point (BATNA for each player)
2. Feasible payoff pairs (x=player_1 payoff, y=player_2 payoff)
3. Pareto frontier points (efficient boundary)
4. Solution point (Nash bargaining or relevant solution)

Return JSON with disagreement_point, feasible_points, frontier_points, solution_point."""

        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_BARGAINING_SCHEMA,
            system_prompt="You are a game theory visualization assistant. Return only valid JSON.",
            temperature=0.2,
        )
        return {"format": "BARGAINING", "data": raw}

    async def _extract_auction(self, ctx_text: str) -> Optional[Dict[str, Any]]:
        prompt = f"""Extract bid strategy data from this auction:

{ctx_text}

Generate:
1. bid_curve_points: 15-20 points showing optimal bid as function of value
   (value from 0 to max valuation, bid = optimal bid at that value)
2. bidder_points: each bidder's actual valuation and optimal bid

Return JSON with bid_curve_points and bidder_points arrays."""

        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_AUCTION_SCHEMA,
            system_prompt="You are a game theory visualization assistant. Return only valid JSON.",
            temperature=0.2,
        )
        return {"format": "AUCTION", "data": raw}
