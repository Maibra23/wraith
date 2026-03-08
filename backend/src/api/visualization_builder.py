"""
Visualization builder for analysis results.

Constructs appropriate visualization payloads based on game type,
game context, and solver results so every game type has meaningful visuals.

Supports optional LLM-based payoff extraction for non-matrix game types
via ``build_visualizations_async``.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Optional, Tuple, TYPE_CHECKING

from backend.src.game_theory.definitions import (
    GAME_CHARACTERISTICS,
    GameType,
    Timing,
    Cooperation,
)
from backend.src.models.game import (
    BargainingSolution,
    EquilibriumResult,
    GameContext,
    Payoff,
    Player,
)
from backend.src.models.responses import Visualization
from backend.src.models.responses import VisualizationPriority
from backend.src.solvers.base import SolverResult
from backend.src.solvers.payoff_matrix import PayoffMatrix, build_canonical_matrix

if TYPE_CHECKING:
    from backend.src.llm.payoff_extractor import LLMPayoffExtractor

logger = logging.getLogger(__name__)

# Max chars for action labels used inside game tree nodes / edges.
# Keeps SVG text from overflowing compact shapes.
_TREE_LABEL_MAX = 12


def _short(action: str, max_len: int = _TREE_LABEL_MAX) -> str:
    """Shorten an action string for compact tree display."""
    if len(action) <= max_len:
        return action
    return action[: max_len - 1] + "\u2026"  # …


# ---- helpers ----------------------------------------------------------------

def _action_in_outcome(action: str, outcome: str) -> bool:
    """Check if *action* appears in *outcome* as a whole-word boundary.

    Prevents "Bid" from matching inside "Bid High".  Uses a simple regex
    word-boundary check so that punctuation around the action still matches
    (e.g. "(Cooperate, Defect)" correctly finds "Cooperate").
    """
    return bool(re.search(r"(?<![A-Za-z0-9_])" + re.escape(action) + r"(?![A-Za-z0-9_])", outcome))


def _get_payoff_matrix_for_viz(
    classification_name: str,
    context: GameContext,
) -> Optional[PayoffMatrix]:
    """
    Build the same PayoffMatrix the solver uses: from_game_context first,
    then canonical fallback. Use this to populate matrix visualization cells
    so they match the solver and work when context.payoffs is empty or descriptive.
    """
    if len(context.players) != 2:
        return None
    try:
        return PayoffMatrix.from_game_context(context)
    except ValueError:
        return build_canonical_matrix(classification_name, context)


def _game_type_from_str(name: str) -> Optional[GameType]:
    """Resolve a classification string to a GameType enum, or None."""
    for gt in GameType:
        if gt.value == name:
            return gt
    return None


def _player_label(players: List[Player], pid: str) -> str:
    for p in players:
        if p.id == pid:
            return p.label or pid
    return pid


DEFAULT_TIMELINE_ROUNDS = 10
MIN_TIMELINE_ROUNDS = 1
MAX_TIMELINE_ROUNDS = 100


def _infer_timeline_rounds(context: GameContext) -> int:
    """Infer number of rounds for repeated-game timeline from context if possible."""
    text = " ".join(context.constraints) if context.constraints else ""
    if not text and context.raw_scenario:
        text = context.raw_scenario
    if not text:
        return DEFAULT_TIMELINE_ROUNDS
    text = text.lower()
    # Look for patterns like "10 rounds", "20 rounds", "repeated 5 times", "play 12 times"
    for pattern in [
        r"(\d+)\s*rounds?",
        r"repeated\s+(\d+)\s*times?",
        r"play(?:ed)?\s+(\d+)\s*times?",
        r"(\d+)\s*times?(\s+repeated)?",
        r"over\s+(\d+)\s*rounds?",
    ]:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            n = int(match.group(1))
            return max(MIN_TIMELINE_ROUNDS, min(MAX_TIMELINE_ROUNDS, n))
    return DEFAULT_TIMELINE_ROUNDS


def _build_matrix_cells_from_payoff_matrix(
    matrix: PayoffMatrix,
    context: Optional[GameContext] = None,
) -> Dict[str, Any]:
    """Build matrix viz data from the actual PayoffMatrix (same one the solver used)."""
    p1_id, p2_id = matrix.player_ids[0], matrix.player_ids[1]
    rows = list(matrix.action_names.get(p1_id, []))
    cols = list(matrix.action_names.get(p2_id, []))
    n0, n1 = matrix.shape
    cells: List[List[Dict[str, Any]]] = []
    for i in range(n0):
        row: List[Dict[str, Any]] = []
        for j in range(n1):
            row.append({
                "p1": float(matrix.payoffs[0][i, j]),
                "p2": float(matrix.payoffs[1][i, j]),
            })
        cells.append(row)
    player1_label = _player_label(context.players, p1_id) if context else p1_id
    player2_label = _player_label(context.players, p2_id) if context else p2_id
    return {
        "rows": rows,
        "cols": cols,
        "cells": cells,
        "player1_id": p1_id,
        "player2_id": p2_id,
        "player1_label": player1_label,
        "player2_label": player2_label,
    }


def _build_matrix_cells(
    context: GameContext,
    p1_id: str,
    p2_id: str,
) -> Dict[str, Any]:
    """Build a payoff matrix from context payoffs (fallback when no PayoffMatrix available)."""
    p1_actions = context.actions.get(p1_id, [])
    p2_actions = context.actions.get(p2_id, [])

    # Index payoffs by outcome description for lookup
    payoff_index: Dict[str, Dict[str, float]] = {}
    for pf in context.payoffs:
        if pf.outcome not in payoff_index:
            payoff_index[pf.outcome] = {}
        payoff_index[pf.outcome][pf.player] = pf.value

    cells: List[List[Dict[str, Any]]] = []
    for a1 in p1_actions:
        row: List[Dict[str, Any]] = []
        for a2 in p2_actions:
            cell: Dict[str, Any] = {}
            # Try common outcome key patterns (exact match first)
            for key_pattern in [
                f"{a1},{a2}",
                f"{a1}, {a2}",
                f"{a1} vs {a2}",
                f"({a1}, {a2})",
            ]:
                if key_pattern in payoff_index:
                    vals = payoff_index[key_pattern]
                    cell["p1"] = vals.get(p1_id, 0)
                    cell["p2"] = vals.get(p2_id, 0)
                    break
            if not cell:
                # Fallback: require both actions as whole-word boundaries
                # to prevent "Bid" matching "Bid High"
                for outcome, vals in payoff_index.items():
                    if _action_in_outcome(a1, outcome) and _action_in_outcome(a2, outcome):
                        cell["p1"] = vals.get(p1_id, 0)
                        cell["p2"] = vals.get(p2_id, 0)
                        break
            row.append(cell)
        cells.append(row)

    return {
        "rows": p1_actions,
        "cols": p2_actions,
        "cells": cells,
        "player1_id": p1_id,
        "player2_id": p2_id,
        "player1_label": _player_label(context.players, p1_id),
        "player2_label": _player_label(context.players, p2_id),
    }


# ---- per-category builders --------------------------------------------------

def _build_matrix_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    classification_name: str = "",
    title: str = "Payoff Matrix",
) -> Visualization:
    """Standard NxM payoff matrix for 2-player simultaneous games.
    Uses the same PayoffMatrix the solver used when available (fixes empty/descriptive payoffs).
    """
    if len(context.players) < 2:
        return Visualization(type="none", data={})

    p1 = context.players[0].id
    p2 = context.players[1].id
    payoff_matrix = _get_payoff_matrix_for_viz(classification_name, context)
    if payoff_matrix is not None:
        matrix_data = _build_matrix_cells_from_payoff_matrix(payoff_matrix, context)
    else:
        matrix_data = _build_matrix_cells(context, p1, p2)

    # Validate: if most cells are empty (no p1/p2 keys), the matrix isn't useful
    cells = matrix_data.get("cells", [])
    total_cells = sum(len(row) for row in cells)
    filled_cells = sum(1 for row in cells for c in row if c.get("p1") is not None or c.get("p2") is not None)
    if total_cells > 0 and filled_cells / total_cells < 0.5:
        return Visualization(type="none", data={})

    # Extra players for slicing (3+ player games)
    if len(context.players) > 2:
        extra = []
        for ep in context.players[2:]:
            actions = context.actions.get(ep.id, [])
            extra.append({
                "id": ep.id,
                "name": ep.label or ep.id,
                "actions": actions,
                "fixed_action": actions[0] if actions else "",
            })
        matrix_data["extra_players"] = extra

    return Visualization(
        type="matrix",
        title=title,
        description="Payoff outcomes for each combination of player strategies",
        data=matrix_data,
    )


def _build_bar_viz(
    solution: Optional[SolverResult],
    context: Optional[GameContext] = None,
    title: str = "Equilibrium Payoffs",
) -> Visualization:
    """Bar chart of equilibrium payoffs."""
    labels: List[str] = []
    values: List[float] = []

    if solution and solution.equilibrium:
        for pid, payoff in solution.equilibrium.payoffs.items():
            label = _player_label(context.players, pid) if context else pid
            labels.append(label)
            values.append(payoff)
    elif solution and solution.bargaining_solution:
        for pid, share in solution.bargaining_solution.equilibrium_split.items():
            label = _player_label(context.players, pid) if context else pid
            labels.append(label)
            values.append(share)

    if not labels:
        return Visualization(type="none", data={})

    return Visualization(
        type="bar",
        title=title,
        description="Payoff comparison across players at equilibrium",
        data={"labels": labels, "values": values},
    )


def _build_simplex_viz(
    solution: Optional[SolverResult],
    context: Optional[GameContext] = None,
) -> Optional[Visualization]:
    """Mixed-strategy probability display if equilibrium is mixed."""
    if not solution or not solution.equilibrium:
        return None
    eq = solution.equilibrium
    if eq.is_pure_strategy:
        return None

    # Standard format from solvers: "mix(0.60, 0.40)" or "mixed:0.6,0.4". Parse to probabilities.
    def _parse_mixed_strategy(s: str, num_actions: int) -> Optional[List[float]]:
        if not s:
            return None
        s = s.strip()
        if s.startswith("mixed:"):
            parts = s.split(":")[1].split(",")
        elif s.startswith("mix(") and ")" in s:
            inner = s[4 : s.rindex(")")].strip()
            parts = [p.strip() for p in inner.split(",")]
        else:
            return None
        try:
            probs = [float(x) for x in parts]
        except ValueError:
            return None
        if len(probs) != num_actions or not all(0 <= p <= 1 for p in probs):
            return None
        return probs[:num_actions]

    mixes = []
    if context:
        for player in context.players:
            pid = player.id
            actions = context.actions.get(pid, [])
            strategy = eq.strategies.get(pid, "")
            if not actions:
                continue
            probs = _parse_mixed_strategy(strategy, len(actions))
            if probs is None:
                # Cannot parse probabilities — skip this player rather than
                # fabricating a distribution that could be misleading.
                continue
            mixes.append({
                "player": player.label or pid,
                "actions": actions,
                "probabilities": probs[:len(actions)],
            })

    if not mixes:
        return None

    data: Dict[str, Any] = {"mixes": mixes}
    if eq.payoffs:
        data["expected_payoffs"] = {
            (_player_label(context.players, pid) if context else pid): v
            for pid, v in eq.payoffs.items()
        }

    return Visualization(
        type="strategy_simplex",
        title="Mixed Strategy Profile",
        description="Probability distribution over actions for each player",
        data=data,
    )


def _build_game_tree_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    classification_name: str = "",
) -> Visualization:
    """Build a game tree for sequential / signaling games."""
    players = context.players
    if len(players) < 2:
        return Visualization(type="none", data={})

    p1 = players[0]
    p2 = players[1]
    p1_actions = context.actions.get(p1.id, [])
    p2_actions = context.actions.get(p2.id, [])

    eq_strat = {}
    receiver_by_signal: Optional[Dict[str, str]] = None
    if solution and solution.equilibrium:
        eq_strat = solution.equilibrium.strategies
        receiver_by_signal = getattr(
            solution.equilibrium, "receiver_strategy_by_signal", None
        )

    gt = _game_type_from_str(classification_name)
    is_signaling = gt in _SIGNALING if gt else False

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    # Root node: Player 1 decides (in signaling, P1 sends signal)
    root_id = "root"
    nodes.append({
        "id": root_id,
        "label": p1.label or p1.id,
        "player": p1.label or p1.id,
        "is_terminal": False,
        "is_equilibrium_path": True,
    })

    node_counter = 0
    for a1 in p1_actions:
        is_eq_a1 = eq_strat.get(p1.id) == a1

        # Decision node for Player 2 after a1 (in signaling, P2 observes signal)
        mid_id = f"n{node_counter}"
        node_counter += 1
        nodes.append({
            "id": mid_id,
            "label": p2.label or p2.id,
            "player": p2.label or p2.id,
            "is_terminal": False,
            "is_equilibrium_path": is_eq_a1,
        })
        edge_data: Dict[str, Any] = {
            "from": root_id,
            "to": mid_id,
            "action": a1,
            "is_equilibrium_path": is_eq_a1,
        }
        if is_signaling:
            edge_data["belief_label"] = f"P(\u00b7|{_short(a1, 8)})"
            belief = 0.5
            if solution and solution.equilibrium and solution.equilibrium.edge_beliefs is not None:
                belief = solution.equilibrium.edge_beliefs.get(a1, 0.5)
            edge_data["belief_probability"] = belief
        edges.append(edge_data)

        for a2 in p2_actions:
            # Receiver equilibrium: per-signal when available (signaling), else global
            if receiver_by_signal is not None:
                is_eq_a2 = receiver_by_signal.get(a1) == a2
            else:
                is_eq_a2 = eq_strat.get(p2.id) == a2
            is_eq_path = is_eq_a1 and is_eq_a2

            # Terminal node
            terminal_id = f"n{node_counter}"
            node_counter += 1
            payoffs = _lookup_payoffs(context, p1.id, a1, p2.id, a2)
            nodes.append({
                "id": terminal_id,
                "label": f"({_short(a1)},{_short(a2)})",
                "is_terminal": True,
                "is_equilibrium_path": is_eq_path,
                "payoffs": payoffs,
            })
            
            # Receiver edge: highlight when BOTH sender took equilibrium action AND
            # this is the equilibrium response for this signal. This ensures we only
            # highlight the true equilibrium path, not off-equilibrium best responses.
            # When no per-signal data available, use the full path check.
            if receiver_by_signal is not None:
                # For signaling games: only highlight receiver edge if sender's action
                # was the equilibrium action AND receiver's response matches equilibrium
                receiver_edge_eq = is_eq_a1 and is_eq_a2
            else:
                # For non-signaling sequential games: use full path logic
                receiver_edge_eq = is_eq_path and is_eq_a1
            edges.append({
                "from": mid_id,
                "to": terminal_id,
                "action": a2,
                "is_equilibrium_path": receiver_edge_eq,
            })

    return Visualization(
        type="game_tree",
        title="Game Tree",
        description="Sequential decision tree with equilibrium path highlighted",
        data={"nodes": nodes, "edges": edges},
    )


def _lookup_payoffs(
    context: GameContext,
    p1_id: str, a1: str,
    p2_id: str, a2: str,
) -> Dict[str, float]:
    """Find payoffs for a (a1, a2) outcome from context."""
    result: Dict[str, float] = {}
    for pf in context.payoffs:
        matched = False
        # Exact pattern matches first
        for pattern in [
            f"{a1},{a2}", f"{a1}, {a2}", f"{a1} vs {a2}", f"({a1}, {a2})",
        ]:
            if pattern in pf.outcome:
                matched = True
                break
        # Whole-word boundary fallback
        if not matched and _action_in_outcome(a1, pf.outcome) and _action_in_outcome(a2, pf.outcome):
            matched = True
        if matched:
            label = _player_label(context.players, pf.player)
            result[label] = pf.value
    return result


def _feasible_and_frontier_from_payoffs(
    context: GameContext,
    p1_id: str,
    p2_id: str,
    d1: float,
    d2: float,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Build feasible points and Pareto frontier from context.payoffs when available.
    Returns (feasible_pts, frontier_pts). If no usable payoffs, returns ([], []).
    """
    if not context.payoffs or len(context.players) < 2:
        return [], []
    by_outcome: Dict[str, Dict[str, float]] = {}
    for pf in context.payoffs:
        if pf.player not in (p1_id, p2_id):
            continue
        if pf.outcome not in by_outcome:
            by_outcome[pf.outcome] = {p1_id: 0.0, p2_id: 0.0}
        by_outcome[pf.outcome][pf.player] = pf.value
    feasible_pts: List[Dict[str, Any]] = []
    for vals in by_outcome.values():
        u1 = vals.get(p1_id, 0.0)
        u2 = vals.get(p2_id, 0.0)
        if u1 >= d1 and u2 >= d2:
            feasible_pts.append({"x": round(u1, 2), "y": round(u2, 2)})
    if len(feasible_pts) < 2:
        return feasible_pts, []
    # Pareto frontier: points not dominated by any other (no point has both >= and one >)
    frontier_pts: List[Dict[str, Any]] = []
    for p in feasible_pts:
        dominated = False
        for q in feasible_pts:
            if q is p:
                continue
            if q["x"] >= p["x"] and q["y"] >= p["y"] and (q["x"] > p["x"] or q["y"] > p["y"]):
                dominated = True
                break
        if not dominated:
            frontier_pts.append(p)
    frontier_pts.sort(key=lambda pt: pt["x"])
    return feasible_pts, frontier_pts


def _build_pareto_viz(
    context: GameContext,
    solution: Optional[SolverResult],
) -> Visualization:
    """Build Pareto frontier for bargaining games."""
    bs = solution.bargaining_solution if solution else None
    players = context.players
    if len(players) < 2:
        return Visualization(type="none", data={})

    p1_label = players[0].label or players[0].id
    p2_label = players[1].label or players[1].id
    p1_id = players[0].id
    p2_id = players[1].id

    disagreement = {"x": 0.0, "y": 0.0, "label": "Disagreement"}
    solution_pt = {"x": 0.0, "y": 0.0, "label": "Solution"}
    frontier_pts: List[Dict[str, Any]] = []
    feasible_pts: List[Dict[str, Any]] = []

    if bs:
        d1 = bs.reservation_values.get(p1_id, 0.0)
        d2 = bs.reservation_values.get(p2_id, 0.0)
        disagreement = {"x": d1, "y": d2, "label": "Disagreement"}

        s1 = bs.equilibrium_split.get(p1_id, 0.0)
        s2 = bs.equilibrium_split.get(p2_id, 0.0)
        solution_pt = {"x": s1, "y": s2, "label": "Nash Bargaining Solution"}

        total = bs.total_surplus
        # Use actual feasible set from context payoffs when available
        feasible_from_ctx, frontier_from_ctx = _feasible_and_frontier_from_payoffs(
            context, p1_id, p2_id, d1, d2
        )
        if feasible_from_ctx and frontier_from_ctx:
            feasible_pts = feasible_from_ctx
            frontier_pts = frontier_from_ctx
        else:
            # Fallback: linear trade-off on the surplus
            steps = 10
            for i in range(steps + 1):
                frac = i / steps
                x = d1 + frac * (total - d1 - d2)
                y = d2 + (1 - frac) * (total - d1 - d2)
                frontier_pts.append({"x": round(x, 2), "y": round(y, 2)})
            for frac1 in [0.2, 0.4, 0.5, 0.6, 0.8]:
                for frac2 in [0.2, 0.4, 0.5, 0.6, 0.8]:
                    fx = d1 + frac1 * (total - d1 - d2) * 0.8
                    fy = d2 + frac2 * (total - d1 - d2) * 0.8
                    if fx + fy <= total:
                        feasible_pts.append({"x": round(fx, 2), "y": round(fy, 2)})

    return Visualization(
        type="pareto_frontier",
        title="Bargaining Space",
        description="Feasible outcomes with Pareto frontier and Nash bargaining solution",
        data={
            "feasible_points": feasible_pts,
            "frontier_points": frontier_pts,
            "disagreement_point": disagreement,
            "solution_point": solution_pt,
            "x_label": f"{p1_label} Payoff",
            "y_label": f"{p2_label} Payoff",
        },
    )


def _extract_stage_game_payoffs(
    context: GameContext,
    equilibrium_strategies: Optional[Dict[str, str]] = None,
) -> Dict[str, float]:
    """
    Extract per-round payoffs from the stage game for repeated games.

    Looks for payoffs matching the equilibrium strategies in context.payoffs.
    Falls back to average payoffs if no equilibrium match found.
    """
    if not context.payoffs or len(context.players) < 2:
        return {}

    per_round: Dict[str, float] = {}
    p1_id = context.players[0].id
    p2_id = context.players[1].id

    # If we have equilibrium strategies, find the matching outcome
    if equilibrium_strategies:
        s1 = equilibrium_strategies.get(p1_id, "")
        s2 = equilibrium_strategies.get(p2_id, "")
        if s1 and s2:
            for pf in context.payoffs:
                outcome = pf.outcome.lower()
                # Check if this outcome matches the equilibrium strategies
                if (s1.lower() in outcome and s2.lower() in outcome) or \
                   (_action_in_outcome(s1, pf.outcome) and _action_in_outcome(s2, pf.outcome)):
                    per_round[pf.player] = pf.value

    # Fallback: use payoffs from mutual cooperation or first matching outcome
    if not per_round:
        coop_patterns = ["both cooperate", "both high", "mutual", "together"]
        for pf in context.payoffs:
            outcome = pf.outcome.lower()
            if any(p in outcome for p in coop_patterns):
                per_round[pf.player] = pf.value

    return per_round


def _build_timeline_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    num_rounds: Optional[int] = None,
) -> Visualization:
    """Build round-by-round timeline for repeated games. num_rounds: use this many rounds; if None, infer from context or use default."""
    players = context.players
    if not players:
        return Visualization(type="none", data={})

    if num_rounds is None:
        num_rounds = _infer_timeline_rounds(context)
    num_rounds = max(MIN_TIMELINE_ROUNDS, min(MAX_TIMELINE_ROUNDS, num_rounds))

    player_names = [p.label or p.id for p in players]
    eq = solution.equilibrium if solution else None

    # Try to get per-round payoffs from multiple sources
    per_round_payoffs: Dict[str, float] = {}

    # First priority: equilibrium payoffs from solver (if they represent per-round)
    if eq and eq.payoffs:
        for p in players:
            val = eq.payoffs.get(p.id, 0.0)
            if val != 0.0:
                per_round_payoffs[p.id] = val

    # Second priority: extract from stage game based on equilibrium strategies
    if not per_round_payoffs or all(v == 0 for v in per_round_payoffs.values()):
        stage_payoffs = _extract_stage_game_payoffs(
            context,
            eq.strategies if eq else None
        )
        if stage_payoffs:
            per_round_payoffs = stage_payoffs

    # Check whether any player has a non-zero per-round payoff.
    # If all are zero the timeline would be flat lines — not useful.
    has_nonzero = any(v != 0.0 for v in per_round_payoffs.values())
    if not has_nonzero:
        return Visualization(type="none", data={})

    rounds_data: List[Dict[str, Any]] = []
    cumulative = {name: 0.0 for name in player_names}

    for r in range(1, num_rounds + 1):
        entry: Dict[str, Any] = {"round": r}
        for i, p in enumerate(players):
            per_round = per_round_payoffs.get(p.id, 0.0)
            cumulative[player_names[i]] += per_round
            entry[player_names[i]] = round(cumulative[player_names[i]], 2)
        rounds_data.append(entry)

    return Visualization(
        type="timeline",
        title="Payoff Over Rounds",
        description="Cumulative payoff accumulation across rounds of repeated play",
        data={
            "rounds": rounds_data,
            "players": player_names,
            "metric": "Cumulative Payoff",
        },
    )


def _build_shapley_viz(
    context: GameContext,
    solution: Optional[SolverResult],
) -> Visualization:
    """Build Shapley value breakdown for cooperative / coalition games."""
    eq = solution.equilibrium if solution else None
    players = context.players

    if not eq or not eq.payoffs:
        return Visualization(type="none", data={})

    total = sum(eq.payoffs.values())
    player_data = []
    for p in players:
        val = eq.payoffs.get(p.id, 0.0)
        pct = (val / total * 100) if total else 0.0
        player_data.append({
            "player": p.label or p.id,
            "value": round(val, 2),
            "percentage": round(pct, 1),
        })

    return Visualization(
        type="shapley_breakdown",
        title="Value Allocation",
        description="Shapley value allocation showing each player's fair share",
        data={
            "players": player_data,
            "grand_coalition_value": round(total, 2),
        },
    )


def _build_bid_strategy_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    classification_name: str = "",
) -> Optional[Visualization]:
    """Build bid strategy curve visualization for auction games (value vs optimal bid)."""
    gt = _game_type_from_str(classification_name)
    if gt not in _AUCTION or not solution or not solution.equilibrium:
        return None
    players = context.players
    if not players:
        return None
    # Valuations: same logic as auction solver (payoffs / outside_options)
    valuations: Dict[str, float] = {}
    for pay in context.payoffs or []:
        valuations[pay.player] = pay.value
    for p in players:
        if p.id not in valuations and context.outside_options and p.id in context.outside_options:
            valuations[p.id] = context.outside_options[p.id]
    if not valuations:
        return None
    n = max(1, len(players))
    eq = solution.equilibrium
    bids = eq.payoffs  # auction solver stores optimal bid per bidder here
    is_second_price = gt == GameType.SECOND_PRICE_AUCTION
    max_val = max(valuations.values()) if valuations else 10.0
    max_val = max(max_val, 1.0)
    # Curve: sample 20 points from 0 to max_val
    curve_points: List[Dict[str, Any]] = []
    steps = 20
    for i in range(steps + 1):
        v = (i / steps) * max_val
        if is_second_price:
            b = v
        else:
            b = v * (n - 1) / n
        curve_points.append({"value": round(v, 2), "bid": round(b, 2)})
    bidder_points: List[Dict[str, Any]] = []
    for p in players:
        val = valuations.get(p.id)
        bid = bids.get(p.id) if bids else None
        if val is not None and bid is not None:
            bidder_points.append({
                "label": p.label or p.id,
                "value": round(val, 2),
                "bid": round(bid, 2),
            })
    if not bidder_points:
        return None
    return Visualization(
        type="bid_strategy",
        title="Equilibrium Bidding Strategy",
        description="Optimal bid as a function of value: "
        + ("bid your value (second-price)" if is_second_price else f"shade to (n-1)/n × value (n={n})"),
        data={
            "curve_points": curve_points,
            "bidder_points": bidder_points,
            "x_label": "Value",
            "y_label": "Optimal bid",
            "curve_type": "second_price" if is_second_price else "first_price",
        },
    )


# ---- main entry point -------------------------------------------------------

# Game type categories
_CLASSIC_2X2 = {
    GameType.PRISONERS_DILEMMA, GameType.CHICKEN, GameType.STAG_HUNT,
    GameType.BATTLE_OF_SEXES, GameType.MATCHING_PENNIES, GameType.DEADLOCK,
    GameType.HARMONY, GameType.COORDINATION,
}

_BARGAINING = {
    GameType.NASH_BARGAINING, GameType.ULTIMATUM_GAME,
    GameType.ALTERNATING_OFFERS, GameType.DIVIDE_DOLLAR,
    GameType.KALAI_SMORODINSKY,
}

_SEQUENTIAL = {
    GameType.STACKELBERG, GameType.CENTIPEDE, GameType.TRUST_GAME,
    GameType.ENTRY_DETERRENCE,
}

_REPEATED = {
    GameType.REPEATED_PRISONERS_DILEMMA, GameType.GRIM_TRIGGER,
    GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT,
}

_MULTI_PLAYER = {
    GameType.PUBLIC_GOODS, GameType.TRAGEDY_OF_COMMONS,
    GameType.VOLUNTEER_DILEMMA, GameType.MINORITY_GAME,
}

_SIGNALING = {
    GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING,
    GameType.CHEAP_TALK,
}

_AUCTION = {
    GameType.FIRST_PRICE_AUCTION, GameType.SECOND_PRICE_AUCTION,
    GameType.ALL_PAY_AUCTION, GameType.COMMON_VALUE_AUCTION,
}

_COOPERATIVE = {
    GameType.COALITION_GAME, GameType.COST_SHARING_GAME,
    GameType.VOTING_GAME,
}


# Game-type-specific descriptions for more informative visualization titles.
_GAME_VIZ_CONTEXT: Dict[GameType, Dict[str, str]] = {
    # Classic 2x2
    GameType.PRISONERS_DILEMMA: {
        "matrix_desc": "Temptation to defect vs mutual cooperation. Highlighted cell is the Nash equilibrium (mutual defection).",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.CHICKEN: {
        "matrix_desc": "Two asymmetric equilibria exist — each player prefers the other to swerve. Highlighted cell shows one Nash equilibrium.",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.STAG_HUNT: {
        "matrix_desc": "Coordination game: mutual stag-hunting pays best but requires trust. Two equilibria — risky vs safe.",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.BATTLE_OF_SEXES: {
        "matrix_desc": "Both prefer coordinating, but disagree on which outcome. Multiple equilibria with different payoff distributions.",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.MATCHING_PENNIES: {
        "matrix_desc": "Zero-sum game with no pure-strategy equilibrium. Each player tries to outguess the other.",
        "bar_title": "Expected Payoffs",
    },
    GameType.DEADLOCK: {
        "matrix_desc": "Both players have a dominant strategy. Unlike Prisoner's Dilemma, the equilibrium is also Pareto optimal.",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.HARMONY: {
        "matrix_desc": "Cooperation is dominant for both players — the best outcome for each is also the best collectively.",
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.COORDINATION: {
        "matrix_desc": "Players benefit from choosing the same action. Multiple equilibria on the diagonal.",
        "bar_title": "Equilibrium Payoffs",
    },
    # Bargaining
    GameType.NASH_BARGAINING: {
        "bar_title": "Nash Bargaining Split",
    },
    GameType.ULTIMATUM_GAME: {
        "bar_title": "Proposer/Responder Split",
    },
    GameType.ALTERNATING_OFFERS: {
        "bar_title": "Rubinstein Split",
    },
    GameType.DIVIDE_DOLLAR: {
        "bar_title": "Equilibrium Demands",
    },
    GameType.KALAI_SMORODINSKY: {
        "bar_title": "Proportional Split",
    },
    # Sequential
    GameType.STACKELBERG: {
        "bar_title": "Leader/Follower Payoffs",
    },
    GameType.CENTIPEDE: {
        "bar_title": "Equilibrium Payoffs",
    },
    GameType.TRUST_GAME: {
        "bar_title": "Trustor/Trustee Payoffs",
    },
    GameType.ENTRY_DETERRENCE: {
        "bar_title": "Incumbent/Entrant Payoffs",
    },
    # Auction
    GameType.FIRST_PRICE_AUCTION: {
        "bar_title": "Bidder Surplus",
    },
    GameType.SECOND_PRICE_AUCTION: {
        "bar_title": "Bidder Surplus",
    },
    GameType.ALL_PAY_AUCTION: {
        "bar_title": "Expected Bidder Payoffs",
    },
    GameType.COMMON_VALUE_AUCTION: {
        "bar_title": "Expected Bidder Payoffs",
    },
    # Cooperative
    GameType.VOTING_GAME: {
        "shapley_title": "Power Index (Shapley-Shubik)",
        "shapley_desc": "Each player's voting power based on their ability to swing outcomes.",
    },
    GameType.COST_SHARING_GAME: {
        "shapley_title": "Fair Cost Allocation",
        "shapley_desc": "Shapley-based cost shares reflecting each player's marginal contribution.",
    },
}


def _with_priority(viz: Visualization, priority: VisualizationPriority) -> Visualization:
    """Return a copy of the visualization with the given priority."""
    return viz.model_copy(update={"priority": priority})


def build_visualizations(
    classification_name: str,
    context: Optional[GameContext],
    solution: Optional[SolverResult],
    timeline_rounds: Optional[int] = None,
) -> List[Visualization]:
    """
    Build a list of visualizations appropriate for the classified game type.

    Always returns at least one visualization (a bar chart of payoffs as fallback).
    Each visualization has a priority: primary (always visible), secondary (collapsible),
    or advanced (hidden by default, for teaching/deep-dive).

    timeline_rounds: For repeated games, number of rounds to show in the timeline.
                     If None, inferred from context (e.g. "10 rounds") or default 10.
    """
    gt = _game_type_from_str(classification_name)
    vizs: List[Visualization] = []
    ctx = _GAME_VIZ_CONTEXT.get(gt, {}) if gt else {}

    if context is None:
        bar = _build_bar_viz(solution, context, "Payoffs")
        if bar.type != "none":
            vizs.append(_with_priority(bar, "primary"))
        return vizs or [Visualization(type="none", data={})]

    # --- Classic 2×2: Matrix primary, Bar secondary, Simplex advanced ---
    if gt in _CLASSIC_2X2:
        matrix = _build_matrix_viz(context, solution, classification_name)
        if "matrix_desc" in ctx:
            matrix = matrix.model_copy(update={"description": ctx["matrix_desc"]})
        vizs.append(_with_priority(matrix, "primary"))
        bar = _build_bar_viz(solution, context, ctx.get("bar_title", "Equilibrium Payoffs"))
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))
        simplex = _build_simplex_viz(solution, context)
        if simplex:
            vizs.append(_with_priority(simplex, "advanced"))

    # --- Bargaining: Pareto primary, Bar secondary, Tree advanced (sequential only) ---
    elif gt in _BARGAINING:
        vizs.append(_with_priority(_build_pareto_viz(context, solution), "primary"))
        bar = _build_bar_viz(solution, context, ctx.get("bar_title", "Equilibrium Split"))
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))
        if gt in {GameType.ULTIMATUM_GAME, GameType.ALTERNATING_OFFERS}:
            vizs.append(_with_priority(_build_game_tree_viz(context, solution, classification_name), "advanced"))

    # --- Sequential: Tree primary, Bar secondary, Normal-form Matrix advanced ---
    elif gt in _SEQUENTIAL:
        vizs.append(_with_priority(_build_game_tree_viz(context, solution, classification_name), "primary"))
        bar = _build_bar_viz(solution, context, ctx.get("bar_title", "Equilibrium Payoffs"))
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))
        vizs.append(_with_priority(_build_matrix_viz(context, solution, classification_name, "Normal Form"), "advanced"))

    # --- Repeated: Timeline primary, Stage Matrix secondary; Bar removed (redundant) ---
    elif gt in _REPEATED:
        vizs.append(_with_priority(_build_timeline_viz(context, solution, timeline_rounds), "primary"))
        vizs.append(_with_priority(_build_matrix_viz(context, solution, classification_name, "Stage Game Matrix"), "secondary"))

    # --- Multi-player: Matrix primary, Bar secondary, Simplex advanced ---
    elif gt in _MULTI_PLAYER:
        vizs.append(_with_priority(_build_matrix_viz(context, solution, classification_name), "primary"))
        bar = _build_bar_viz(solution, context)
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))
        simplex = _build_simplex_viz(solution, context)
        if simplex:
            vizs.append(_with_priority(simplex, "advanced"))

    # --- Signaling: Tree primary, Bar secondary ---
    elif gt in _SIGNALING:
        tree = _build_game_tree_viz(context, solution, classification_name)
        tree = tree.model_copy(update={
            "title": "Signaling Tree",
            "description": "Signal → response sequence with posterior beliefs shown on edges",
        })
        vizs.append(_with_priority(tree, "primary"))
        bar = _build_bar_viz(solution, context, "Equilibrium Payoffs")
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))

    # --- Auction: Bar primary, Bid strategy curve secondary, Simplex advanced ---
    elif gt in _AUCTION:
        bar = _build_bar_viz(solution, context, ctx.get("bar_title", "Bidder Payoffs"))
        if bar.type != "none":
            vizs.append(_with_priority(bar, "primary"))
        bid_strategy_viz = _build_bid_strategy_viz(context, solution, classification_name)
        if bid_strategy_viz:
            vizs.append(_with_priority(bid_strategy_viz, "secondary"))
        simplex = _build_simplex_viz(solution, context)
        if simplex:
            vizs.append(_with_priority(simplex, "advanced"))

    # --- Cooperative: Shapley primary, Bar advanced only (redundant as secondary) ---
    elif gt in _COOPERATIVE:
        shapley = _build_shapley_viz(context, solution)
        if "shapley_title" in ctx:
            shapley = shapley.model_copy(update={
                "title": ctx["shapley_title"],
                "description": ctx.get("shapley_desc", shapley.description),
            })
        vizs.append(_with_priority(shapley, "primary"))
        bar = _build_bar_viz(solution, context, "Player Values")
        if bar.type != "none":
            vizs.append(_with_priority(bar, "advanced"))

    # --- Fallback ---
    else:
        bar = _build_bar_viz(solution, context, "Payoffs")
        if bar.type != "none":
            vizs.append(_with_priority(bar, "primary"))

    if not vizs:
        vizs.append(Visualization(type="none", data={}))
    vizs = [v for v in vizs if v.type != "none"] or [Visualization(type="none", data={})]
    return vizs


def _is_matrix_game(game_type: Optional[GameType]) -> bool:
    """True for game types whose payoffs fit in a standard NxM matrix."""
    return game_type in _CLASSIC_2X2 or game_type in _MULTI_PLAYER


async def build_visualizations_async(
    classification_name: str,
    context: Optional[GameContext],
    solution: Optional[SolverResult],
    llm_extractor: Optional["LLMPayoffExtractor"] = None,
    timeline_rounds: Optional[int] = None,
) -> List[Visualization]:
    """
    Async wrapper that first tries deterministic visualization, then
    supplements with LLM-extracted payoff structures for non-matrix games.

    Falls back to ``build_visualizations`` when no LLM extractor is provided
    or when the game type is a standard matrix game.
    """
    vizs = build_visualizations(
        classification_name, context, solution, timeline_rounds
    )

    gt = _game_type_from_str(classification_name)
    if (
        llm_extractor is None
        or context is None
        or gt is None
        or _is_matrix_game(gt)
    ):
        return vizs

    has_useful = any(v.type != "none" for v in vizs)
    if has_useful:
        return vizs

    try:
        payoff_data = await llm_extractor.extract_payoffs(context, gt, solution)
        if payoff_data is None:
            return vizs

        fmt = payoff_data.get("format")
        data = payoff_data.get("data", {})

        if fmt == "GAME_TREE" and data.get("nodes"):
            tree_viz = Visualization(
                type="game_tree",
                title="Game Tree (LLM-extracted)",
                description="Sequential decision tree with payoffs",
                data=data,
            )
            vizs = [_with_priority(tree_viz, "primary")]

        elif fmt == "COALITION" and data.get("coalition_values"):
            shapley_vals = data.get("shapley_values", {})
            if shapley_vals:
                player_data = []
                total = sum(float(v) for v in shapley_vals.values())
                for pid, val in shapley_vals.items():
                    fval = float(val)
                    pct = (fval / total * 100) if total else 0
                    label = pid
                    if context:
                        label = _player_label(context.players, pid)
                    player_data.append({
                        "player": label,
                        "value": round(fval, 2),
                        "percentage": round(pct, 1),
                    })
                shapley_viz = Visualization(
                    type="shapley_breakdown",
                    title="Value Allocation (LLM-extracted)",
                    description="Shapley value allocation",
                    data={
                        "players": player_data,
                        "grand_coalition_value": round(total, 2),
                    },
                )
                vizs = [_with_priority(shapley_viz, "primary")]

        elif fmt == "BARGAINING" and data.get("disagreement_point"):
            p1_id = context.players[0].id if context.players else "player_1"
            p2_id = context.players[1].id if len(context.players) > 1 else "player_2"
            d_point = data["disagreement_point"]
            pareto_viz = Visualization(
                type="pareto_frontier",
                title="Bargaining Space (LLM-extracted)",
                description="Feasible outcomes with Pareto frontier",
                data={
                    "feasible_points": data.get("feasible_points", []),
                    "frontier_points": data.get("frontier_points", []),
                    "disagreement_point": {
                        "x": d_point.get(p1_id, 0),
                        "y": d_point.get(p2_id, 0),
                        "label": "Disagreement",
                    },
                    "solution_point": data.get("solution_point", {"x": 0, "y": 0, "label": "Solution"}),
                    "x_label": f"{_player_label(context.players, p1_id)} Payoff",
                    "y_label": f"{_player_label(context.players, p2_id)} Payoff",
                },
            )
            vizs = [_with_priority(pareto_viz, "primary")]

        elif fmt == "AUCTION" and data.get("bid_curve_points"):
            bid_viz = Visualization(
                type="bid_strategy",
                title="Bidding Strategy (LLM-extracted)",
                description="Optimal bid as a function of value",
                data={
                    "curve_points": data["bid_curve_points"],
                    "bidder_points": data.get("bidder_points", []),
                    "x_label": "Value",
                    "y_label": "Optimal bid",
                },
            )
            vizs = [_with_priority(bid_viz, "primary")]

    except Exception as e:
        logger.warning("LLM payoff extraction for viz failed: %s", e)

    return vizs
