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
from backend.src.solvers.payoff_matrix import PayoffMatrix
from backend.src.utils.player_names import possessive, subject, verb_for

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
    Build the same PayoffMatrix the solver uses, from the parsed payoffs only. Textbook
    payoffs are never drawn: a chart must show the user's numbers or nothing.
    """
    if len(context.players) != 2:
        return None
    try:
        return PayoffMatrix.from_game_context(context)
    except ValueError:
        return None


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

def _fmt_num(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 1e-9 else f"{x:,.2f}"


def _matrix_equilibrium_marks(
    matrix: PayoffMatrix,
    solution: Optional[SolverResult],
    game_type: Optional[GameType],
) -> List[Dict[str, Any]]:
    """
    Cells to mark on the matrix, each with a label: every pure equilibrium the solver found
    (not only the first), and for repeated games the cooperative cell that repetition sustains.
    Labels say what the cell IS (an equilibrium), never that it is the "best" outcome.
    """
    if not solution:
        return []
    p0, p1 = matrix.player_ids
    rows, cols = matrix.action_names[p0], matrix.action_names[p1]
    eqs = list(solution.all_equilibria or ([solution.equilibrium] if solution.equilibrium else []))
    pure = [e for e in eqs if e.is_pure_strategy and e.strategies.get(p0) in rows and e.strategies.get(p1) in cols]
    marks: List[Dict[str, Any]] = []
    sequential = game_type in _SEQUENTIAL
    repeated = any(e.equilibrium_type == "repeated_game" for e in pure)
    stage_label = "One-round equilibrium" if repeated else ("Backward-induction outcome" if sequential else "Equilibrium")
    for e in pure:
        cell = {"row": rows.index(e.strategies[p0]), "col": cols.index(e.strategies[p1])}
        if any(m["row"] == cell["row"] and m["col"] == cell["col"] for m in marks):
            continue
        label = "Sustained by repetition" if e.equilibrium_type == "repeated_game" else stage_label
        marks.append({**cell, "label": label})
    return marks


def _build_matrix_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    classification_name: str = "",
    title: str = "Payoff Matrix",
) -> Visualization:
    """
    Payoff matrix for 2-player games, built from the same PayoffMatrix the solver used.
    Marks every equilibrium cell with what it is. 3+ player games use _build_group_viz.
    """
    if len(context.players) != 2:
        return Visualization(type="none", data={})
    payoff_matrix = _get_payoff_matrix_for_viz(classification_name, context)
    if payoff_matrix is None:
        return Visualization(type="none", data={})
    matrix_data = _build_matrix_cells_from_payoff_matrix(payoff_matrix, context)
    gt = _game_type_from_str(classification_name)
    marks = _matrix_equilibrium_marks(payoff_matrix, solution, gt)
    matrix_data["equilibria"] = marks
    matrix_data["mark_label"] = marks[0]["label"] if marks else None
    n_eq = sum(1 for m in marks if m["label"] != "Sustained by repetition")
    if gt in _SEQUENTIAL:
        description = "Every combination of moves and its payoffs; the marked cell is what backward induction predicts."
    elif any(m["label"] == "Sustained by repetition" for m in marks):
        description = (
            "One round's payoffs. In a single round the marked one-round equilibrium is stable; "
            "with repeated play, the cooperative cell can be sustained."
        )
    elif n_eq == 0:
        description = "No cell is stable: whatever both pick, someone gains by switching, so players randomize (see the mixed strategy)."
    elif n_eq == 1:
        description = "Payoffs for each combination of choices (row player first). The marked cell is the equilibrium: neither player gains by switching alone."
    else:
        description = f"Payoffs for each combination of choices (row player first). {n_eq} cells are equilibria: each is stable once both expect it."
    return Visualization(
        type="matrix",
        title=title,
        description=description,
        data=matrix_data,
    )


def _build_group_viz(
    context: GameContext,
    solution: Optional[SolverResult],
) -> Visualization:
    """
    3+ player games with two shared actions: the incentive chart. For each number of other
    players choosing action A, compare a player's payoff from choosing A versus B. Where the
    bars cross is what drives the equilibrium (free riding, volunteering, crowding out).
    """
    from backend.src.solvers.nplayer import build_payoff_table, population_game

    try:
        population = population_game(context)
    except ValueError:
        return Visualization(type="none", data={})
    if population is not None:
        return _build_population_viz(population, solution)
    try:
        pids, actions, table, _ = build_payoff_table(context)
    except ValueError:
        return Visualization(type="none", data={})
    n = len(pids)
    acts = actions[0]
    if len(acts) != 2 or any([a.lower() for a in a_list] != [b.lower() for b in acts] for a_list in actions):
        return Visualization(type="none", data={})
    a, b = acts
    labels, with_a, with_b = [], [], []
    for k in range(n):  # k OTHER players choose a
        others = (0,) * k + (1,) * (n - 1 - k)
        labels.append(f"{k} of {n - 1} others: {a}")
        with_a.append(table[(0,) + others][0])
        with_b.append(table[(1,) + others][0])
    return Visualization(
        type="bar",
        title="Your payoff by what the others do",
        description=(
            f"For each number of other players choosing '{a}', the two bars compare your payoff from "
            f"choosing '{a}' versus '{b}'. Wherever one bar is taller, that choice pays more in that situation."
        ),
        data={
            "labels": labels,
            "series": [
                {"name": f"You choose '{a}'", "values": with_a},
                {"name": f"You choose '{b}'", "values": with_b},
            ],
            "value_label": "Payoff",
        },
    )


MAX_GROUP_CHART_BARS = 21


def _build_population_viz(g: Any, solution: Optional[SolverResult]) -> Visualization:
    """
    The incentive chart for a large group, by head-count. A group of 100 would need 100 bar
    pairs, so at most 21 evenly spaced head-counts are shown, always including the ones in
    the answer (where the bars cross).
    """
    n, a, b = g.size, g.counted, g.other
    others = set(round(i * (n - 1) / (MAX_GROUP_CHART_BARS - 1)) for i in range(MAX_GROUP_CHART_BARS))
    others = {j for j in others if 0 <= j <= n - 1}
    eq = solution.equilibrium if solution else None
    k = (getattr(eq, "group_counts", None) or {}).get(a)
    if k is not None:  # both sides of the answer's head-count: what a switcher would face
        others |= {j for j in (k - 1, k) if 0 <= j <= n - 1}
    ks = sorted(others)
    return Visualization(
        type="bar",
        title="Your payoff by what the others do",
        description=(
            f"For a number of the other {n - 1} people choosing '{a}', the two bars compare your payoff "
            f"from choosing '{a}' versus '{b}'"
            + (" (a sample of head-counts; the group is too large to show each one)" if len(ks) < n else "")
            + ". Wherever one bar is taller, that choice pays more in that situation."
        ),
        data={
            "labels": [f"{j} of {n - 1} others: {a}" for j in ks],
            "series": [
                {"name": f"You choose '{a}'", "values": [g.with_counted[j] for j in ks]},
                {"name": f"You choose '{b}'", "values": [g.without[j] for j in ks]},
            ],
            "value_label": "Payoff",
        },
    )


def _build_bar_viz(
    solution: Optional[SolverResult],
    context: Optional[GameContext] = None,
    title: str = "Equilibrium Payoffs",
    value_label: str = "Payoff",
    description: str = "Each player's payoff in the equilibrium",
) -> Visualization:
    """Bar chart of equilibrium payoffs (or bids / shares), labelled by player name."""
    labels: List[str] = []
    values: List[float] = []
    if solution and solution.equilibrium:
        items = list(solution.equilibrium.payoffs.items())
    elif solution and solution.bargaining_solution:
        items = list(solution.bargaining_solution.equilibrium_split.items())
    else:
        items = []
    for pid, v in items:
        labels.append(_player_label(context.players, pid) if context else pid)
        values.append(float(v))
    if not labels or all(abs(v) < 1e-12 for v in values):
        return Visualization(type="none", data={})  # all-zero bars show nothing
    return Visualization(
        type="bar",
        title=title,
        description=description,
        data={"labels": labels, "values": values, "value_label": value_label},
    )


def _build_simplex_viz(
    solution: Optional[SolverResult],
    context: Optional[GameContext] = None,
) -> Optional[Visualization]:
    """Mixed-strategy probabilities, from the solver's exact mix (or the 'mix(...)' strings)."""
    if not solution or not solution.equilibrium or not context:
        return None
    eq = solution.equilibrium
    if eq.is_pure_strategy:
        return None
    exact = getattr(eq, "mixed_strategy", None) or {}
    mixes = []
    for player in context.players:
        actions = context.actions.get(player.id, [])
        probs: Optional[List[float]] = None
        if player.id in exact:
            probs = [float(exact[player.id].get(a, 0.0)) for a in actions]
        else:
            m = re.match(r"mix\(([\d.,\s]+)\)", eq.strategies.get(player.id, "") or "")
            if m:
                try:
                    parsed = [float(x) for x in m.group(1).split(",")]
                    probs = parsed if len(parsed) == len(actions) else None
                except ValueError:
                    probs = None
        if probs is None or not actions:
            continue
        mixes.append({"player": player.label or player.id, "actions": actions, "probabilities": probs})
    if not mixes:
        return None
    data: Dict[str, Any] = {"mixes": mixes}
    if eq.payoffs:
        data["expected_payoffs"] = {_player_label(context.players, pid): v for pid, v in eq.payoffs.items()}
    return Visualization(
        type="strategy_simplex",
        title="Mixed Strategy Profile",
        description="How often each player should pick each action so the other cannot exploit them",
        data=data,
    )


# ---- game trees ---------------------------------------------------------------

_MAX_TREE_ROWS = 6


def _rows_to_show(n_rows: int, eq_row: int) -> List[int]:
    """All leader moves when few; otherwise the equilibrium move plus an even spread."""
    if n_rows <= _MAX_TREE_ROWS:
        return list(range(n_rows))
    step = (n_rows - 1) / (_MAX_TREE_ROWS - 2)
    spread = {round(k * step) for k in range(_MAX_TREE_ROWS - 1)}
    return sorted(spread | {eq_row})[:_MAX_TREE_ROWS]


def _sequential_tree(context: GameContext, gt: Optional[GameType]) -> Optional[Visualization]:
    """
    Leader-follower tree from the solver's own payoff grid: every leaf shows the payoffs the
    solver used, the equilibrium path is the highlighted path, and the follower's best reply after every
    other first move is marked too (that is what makes the first mover's choice rational).
    A first move after which the follower's reply changes nothing is drawn as a leaf.
    """
    from backend.src.solvers.extensive import ExtensiveFormSolver, solve_leader_follower

    try:
        grid = ExtensiveFormSolver()._build_payoff_grid(context, gt or GameType.STACKELBERG)
    except (ValueError, IndexError):
        return None
    labels = {p.id: (p.label or p.id) for p in context.players}
    strategies, _, _, _, plan = solve_leader_follower(grid, labels)
    L, F = grid.leader_id, grid.follower_id
    ln, fn = labels[L], labels[F]
    i_star = grid.leader_actions.index(strategies[L])
    n0, n1 = len(grid.leader_actions), len(grid.follower_actions)
    shown = _rows_to_show(n0, i_star)

    def pay(i: int, j: int) -> Dict[str, float]:
        cell = grid.cells[(i, j)]
        return {ln: cell[L], fn: cell[F]}

    nodes: List[Dict[str, Any]] = [{
        "id": "root", "label": "moves first", "player": ln,
        "is_terminal": False, "is_equilibrium_path": True,
    }]
    edges: List[Dict[str, Any]] = []
    counter = 0
    for i in shown:
        a0 = grid.leader_actions[i]
        on_path = i == i_star
        row_cells = [grid.cells[(i, j)] for j in range(n1)]
        trivial = i in grid.collapsed or all(c == row_cells[0] for c in row_cells)
        node_id = f"n{counter}"
        counter += 1
        edges.append({"from": "root", "to": node_id, "action": a0, "is_equilibrium_path": on_path})
        if trivial:
            nodes.append({
                "id": node_id, "label": a0, "is_terminal": True,
                "is_equilibrium_path": on_path, "payoffs": pay(i, 0),
            })
            continue
        nodes.append({
            "id": node_id, "label": f"after {_short(a0, 14)}", "player": fn,
            "is_terminal": False, "is_equilibrium_path": on_path,
        })
        best_j = grid.follower_actions.index(plan[a0])
        for j in range(n1):
            leaf = f"n{counter}"
            counter += 1
            chosen = j == best_j
            nodes.append({
                "id": leaf, "label": f"{a0} / {grid.follower_actions[j]}", "is_terminal": True,
                "is_equilibrium_path": on_path and chosen, "payoffs": pay(i, j),
            })
            edges.append({
                "from": node_id, "to": leaf, "action": grid.follower_actions[j],
                "is_equilibrium_path": on_path and chosen, "is_best_response": chosen,
            })
    note = None
    if len(shown) < n0:
        note = f"Showing {len(shown)} of {n0} possible first moves, including the equilibrium one."
    return Visualization(
        type="game_tree",
        title="Game Tree",
        description=(
            f"{ln} {verb_for(ln, 'moves')} first, then {subject(fn)} {verb_for(fn, 'responds')}. "
            f"Solid lines mark {possessive(fn)} best reply to each move; "
            f"the highlighted path is what happens in equilibrium."
        ),
        data={"nodes": nodes, "edges": edges, "payoff_order": [ln, fn], "note": note},
    )


def _signaling_tree(context: GameContext, solution: Optional[SolverResult]) -> Optional[Visualization]:
    """
    Signaling game with sender types: chance picks the type (with its probability), the
    sender sends a message, the receiver (seeing only the message) responds. Message edges
    carry the receiver's belief after that message; the equilibrium play of each type is highlighted.
    """
    sig = context.signaling
    eq = solution.equilibrium if solution else None
    if sig is None or eq is None or not getattr(eq, "sender_strategy_by_type", None):
        return None
    from backend.src.solvers.signaling import build_game

    try:
        g = build_game(sig, context)
    except ValueError:
        return None
    labels = {p.id: (p.label or p.id) for p in context.players}
    sn, rn = labels.get(sig.sender, "Sender"), labels.get(sig.receiver, "Receiver")
    sender_plan = eq.sender_strategy_by_type or {}
    receiver_plan = eq.receiver_strategy_by_signal or {}
    beliefs = eq.beliefs_by_signal or {}
    nodes: List[Dict[str, Any]] = [{
        "id": "root", "label": "draws the type", "player": "Chance",
        "is_terminal": False, "is_equilibrium_path": True,
    }]
    edges: List[Dict[str, Any]] = []
    counter = 0
    for t in g.types:
        t_id = f"n{counter}"
        counter += 1
        nodes.append({"id": t_id, "label": t, "player": sn, "is_terminal": False, "is_equilibrium_path": True})
        edges.append({"from": "root", "to": t_id, "action": t, "probability": g.prior[t], "is_equilibrium_path": True})
        for m in g.messages:
            r_id = f"n{counter}"
            counter += 1
            sent = sender_plan.get(t) == m
            nodes.append({
                "id": r_id, "label": f"sees {_short(m, 12)}", "player": rn,
                "is_terminal": False, "is_equilibrium_path": sent,
            })
            belief = beliefs.get(m, {})
            # With two types one probability says it all; otherwise list each type
            shown_types = list(belief.items())[:1] if len(belief) == 2 else list(belief.items())
            belief_text = ", ".join(f"{_short(k, 14)} {v:.0%}" for k, v in shown_types)
            edges.append({
                "from": t_id, "to": r_id, "action": m, "is_equilibrium_path": sent,
                "belief_label": f"{rn} then believes: {belief_text}" if belief_text else None,
                "belief_probability": belief.get(t) if belief else None,
            })
            for r in g.responses:
                leaf = f"n{counter}"
                counter += 1
                reply = receiver_plan.get(m) == r
                nodes.append({
                    "id": leaf, "label": f"{t} / {m} / {r}", "is_terminal": True,
                    "is_equilibrium_path": sent and reply,
                    "payoffs": {sn: g.sender_u[(t, m, r)], rn: g.receiver_u[(t, m, r)]},
                })
                edges.append({
                    "from": r_id, "to": leaf, "action": r,
                    "is_equilibrium_path": sent and reply, "is_best_response": reply,
                })
    return Visualization(
        type="game_tree",
        title="Signaling Tree",
        description=(
            f"Chance decides {possessive(sn)} type; {subject(sn)} {verb_for(sn, 'picks')} a message; "
            f"{subject(rn)} {verb_for(rn, 'sees')} only the message. Highlighted paths are each type's "
            f"equilibrium play; message labels show {possessive(rn)} belief."
        ),
        data={"nodes": nodes, "edges": edges, "payoff_order": [sn, rn], "note": None},
    )


def _build_game_tree_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    classification_name: str = "",
) -> Visualization:
    """Game tree for sequential and signaling games, drawn from the solver's own model."""
    if len(context.players) < 2:
        return Visualization(type="none", data={})
    gt = _game_type_from_str(classification_name)
    if gt in _SIGNALING and context.signaling is not None:
        viz = _signaling_tree(context, solution)
        if viz is not None:
            return viz
    viz = _sequential_tree(context, gt)
    if viz is not None:
        if gt in _SIGNALING:
            viz = viz.model_copy(update={"title": "Signaling Tree"})
            _add_signaling_beliefs(viz, solution)
        return viz
    return Visualization(type="none", data={})


def _add_signaling_beliefs(viz: Visualization, solution: Optional[SolverResult]) -> None:
    """Message/response trees for signaling games without types: per-signal replies as best responses."""
    eq = solution.equilibrium if solution else None
    plan = (eq.receiver_strategy_by_signal if eq else None) or {}
    if not plan:
        return
    for e in viz.data.get("edges", []):
        if e.get("from") != "root":
            parent_action = next(
                (x["action"] for x in viz.data["edges"] if x["to"] == e["from"]), None
            )
            e["is_best_response"] = plan.get(parent_action) == e["action"]


# ---- bargaining ----------------------------------------------------------------

def _build_pareto_viz(
    context: GameContext,
    solution: Optional[SolverResult],
) -> Visualization:
    """
    Bargaining space with transferable value: every split of the total lies on the line
    u1 + u2 = total between the two walk-away points; the agreement is on that line. Listed
    outcomes from the scenario are shown as points, the fallback (disagreement) as a diamond.
    """
    bs = solution.bargaining_solution if solution else None
    players = context.players
    if not bs or len(players) < 2:
        return Visualization(type="none", data={})
    p1_id, p2_id = players[0].id, players[1].id
    p1_label, p2_label = players[0].label or p1_id, players[1].label or p2_id
    d1 = bs.reservation_values.get(p1_id, 0.0)
    d2 = bs.reservation_values.get(p2_id, 0.0)
    s1 = bs.equilibrium_split.get(p1_id, 0.0)
    s2 = bs.equilibrium_split.get(p2_id, 0.0)
    total = d1 + d2 + bs.total_surplus
    gains = context.price_negotiation is not None and bs.terms and "gap" in (bs.terms or "")
    frontier = (
        [{"x": round(d1, 2), "y": round(total - d1, 2)}, {"x": round(total - d2, 2), "y": round(d2, 2)}]
        if bs.deal_reached else []
    )
    feasible: List[Dict[str, Any]] = []
    if not gains:
        by_outcome: Dict[str, Dict[str, float]] = {}
        for pf in context.payoffs:
            if pf.player in (p1_id, p2_id):
                by_outcome.setdefault(pf.outcome, {})[pf.player] = pf.value
        feasible = [
            {"x": round(v[p1_id], 2), "y": round(v[p2_id], 2), "label": o}
            for o, v in by_outcome.items() if p1_id in v and p2_id in v
        ]
    suffix = "gain" if gains else "payoff"
    return Visualization(
        type="pareto_frontier",
        title="Bargaining Space",
        description=(
            f"The solid line is every way to split the {_fmt_num(total)} at stake without leaving value "
            f"unused; the star is the agreed split and the diamond is where each side ends up with no deal."
            if bs.deal_reached else
            "No split leaves both sides better off than walking away, so no deal is expected."
        ),
        data={
            "feasible_points": feasible,
            "frontier_points": frontier,
            "disagreement_point": {"x": d1, "y": d2, "label": "No deal"},
            "solution_point": {"x": s1, "y": s2, "label": "Agreement"},
            "x_label": f"{p1_label} {suffix}",
            "y_label": f"{p2_label} {suffix}",
        },
    )


# ---- repeated games --------------------------------------------------------------

def _build_timeline_viz(
    context: GameContext,
    solution: Optional[SolverResult],
    num_rounds: Optional[int] = None,
) -> Visualization:
    """
    Why cooperation can last in a repeated Prisoner's Dilemma: one player's running total
    under three paths: both keep cooperating (R every round), cheat once and then face
    mutual defection (T, then P every round), and both always defect (P every round).
    Undiscounted, cooperation overtakes the cheater after (T - P) / (R - P) rounds.
    """
    from backend.src.solvers.matrix import _pd_roles

    if len(context.players) != 2:
        return Visualization(type="none", data={})
    try:
        matrix = PayoffMatrix.from_game_context(context)
    except ValueError:
        return Visualization(type="none", data={})
    roles = _pd_roles(matrix)
    if roles is None:
        return Visualization(type="none", data={})
    _, _, T, R, P, _ = roles
    if num_rounds is None:
        num_rounds = _infer_timeline_rounds(context)
    num_rounds = max(3, min(MAX_TIMELINE_ROUNDS, num_rounds))
    names = ["Both keep cooperating", "Cheat once, then both defect", "Both always defect"]
    rounds_data: List[Dict[str, Any]] = []
    for r in range(1, num_rounds + 1):
        rounds_data.append({
            "round": r,
            names[0]: round(R * r, 2),
            names[1]: round(T + P * (r - 1), 2),
            names[2]: round(P * r, 2),
        })
    crossover = (T - P) / (R - P) if R > P else None
    whose = possessive(context.players[0].label or context.players[0].id, start=True)
    return Visualization(
        type="timeline",
        title="Why cooperation can last",
        description=(
            f"{whose} running total under three paths. Cheating wins the first round, but steady "
            f"cooperation pulls ahead after about {crossover:.1f} rounds (before discounting)."
            if crossover else f"{whose} running total under three paths."
        ),
        data={"rounds": rounds_data, "players": names, "metric": "Running total"},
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
            # 4 decimals for small totals (voting power sums to 1), so shares still add up
            "value": round(val, 4 if abs(total) < 100 else 2),
            "percentage": round(pct, 1),
        })

    from backend.src.solvers.cooperative import COST_SHARE_STRATEGY

    is_cost_split = bool(eq.strategies) and all(
        s == COST_SHARE_STRATEGY for s in eq.strategies.values()
    )
    return Visualization(
        type="shapley_breakdown",
        title="Fair Cost Split" if is_cost_split else "Value Allocation",
        description=(
            "Shapley-based payment each player makes toward the shared cost"
            if is_cost_split
            else "Shapley value allocation showing each player's fair share"
        ),
        data={
            "players": player_data,
            "grand_coalition_value": round(total, 2),
            "total_label": "Total cost" if is_cost_split else "Total value of the full group",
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
    from backend.src.solvers.auction import (
        common_value_bid_factor,
        extract_valuations,
        uses_complete_information,
    )

    # Valuations: the auction solver's own extraction, so chart and result agree
    valuations = extract_valuations(context)
    if not valuations:
        return None
    n = max(1, len(players))
    eq = solution.equilibrium
    bids = eq.payoffs  # auction solver stores optimal bid per bidder here
    is_second_price = gt == GameType.SECOND_PRICE_AUCTION
    is_all_pay = gt == GameType.ALL_PAY_AUCTION
    is_common_value = gt == GameType.COMMON_VALUE_AUCTION
    max_val = max(valuations.values()) if valuations else 10.0
    max_val = max(max_val, 1.0)
    # Curve: sample 20 points from 0 to max_val. With commonly known values (except in a
    # second-price or common-value auction) the equilibrium is not a bid function of value,
    # so no curve.
    curve_points: List[Dict[str, Any]] = []
    steps = 20
    if is_second_price or is_common_value or not uses_complete_information(context, valuations):
        for i in range(steps + 1):
            v = (i / steps) * max_val
            if is_second_price:
                b = v
            elif is_all_pay:
                b = (n - 1) / n * v ** n / max_val ** (n - 1)
            elif is_common_value:
                b = v * common_value_bid_factor(n)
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
    if is_second_price:
        description = "Optimal bid as a function of value: bid your value (second-price)"
    elif not curve_points:
        description = "Equilibrium bids when every bidder's value is known (expected bids for randomizing bidders)"
    elif is_all_pay:
        description = f"Optimal bid as a function of value: (n-1)/n × v^n / v_max^(n-1) (n={n})"
    elif is_common_value:
        description = f"Optimal bid as a function of your estimate: estimate × (n-1)(n+2)/(2n²) (n={n})"
    else:
        description = f"Optimal bid as a function of value: shade to (n-1)/n × value (n={n})"
    return Visualization(
        type="bid_strategy",
        title="Equilibrium Bidding Strategy",
        description=description,
        data={
            "curve_points": curve_points,
            "bidder_points": bidder_points,
            "x_label": "Estimate" if is_common_value else "Value",
            "y_label": "Expected bid" if not curve_points and not is_second_price else "Optimal bid",
            "curve_type": (
                "second_price" if is_second_price
                else "all_pay" if is_all_pay
                else "common_value" if is_common_value
                else "first_price"
            ),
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

    eq = solution.equilibrium if solution else None
    voting = gt == GameType.VOTING_GAME

    # --- Classic 2x2: matrix (every equilibrium marked), mixed strategy, payoffs ---
    if gt in _CLASSIC_2X2:
        matrix = _build_matrix_viz(context, solution, classification_name)
        vizs.append(_with_priority(matrix, "primary"))
        simplex = _build_simplex_viz(solution, context)
        if simplex:
            vizs.append(_with_priority(simplex, "secondary"))
        n_pure = sum(1 for e in (solution.all_equilibria if solution else []) if e.is_pure_strategy)
        if n_pure <= 1:  # with several equilibria one bar chart would single out an arbitrary one
            bar = _build_bar_viz(
                solution, context,
                "Expected payoffs" if eq is not None and not eq.is_pure_strategy else "Equilibrium payoffs",
                description="Each player's payoff in the marked equilibrium",
            )
            if bar.type != "none":
                vizs.append(_with_priority(bar, "secondary"))

    # --- Bargaining: bargaining space, then the split ---
    elif gt in _BARGAINING:
        vizs.append(_with_priority(_build_pareto_viz(context, solution), "primary"))
        price = bool(solution and solution.bargaining_solution and context.price_negotiation is not None)
        bar = _build_bar_viz(
            solution, context,
            "Each side's gain over its price limit" if price else "Agreed split",
            value_label="Gain" if price else "Payoff",
            description="How the value at stake is divided",
        )
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))

    # --- Sequential: game tree (from the solver's model), then all move combinations ---
    elif gt in _SEQUENTIAL:
        vizs.append(_with_priority(_build_game_tree_viz(context, solution, classification_name), "primary"))
        vizs.append(_with_priority(
            _build_matrix_viz(context, solution, classification_name, "All move combinations"), "advanced"
        ))

    # --- Repeated: why cooperation can last, then the one-round payoffs ---
    elif gt in _REPEATED:
        timeline = _build_timeline_viz(context, solution, timeline_rounds)
        matrix = _build_matrix_viz(context, solution, classification_name, "One-round payoffs")
        if timeline.type != "none":
            vizs.append(_with_priority(timeline, "primary"))
            vizs.append(_with_priority(matrix, "secondary"))
        else:
            vizs.append(_with_priority(matrix, "primary"))

    # --- Group games: incentives by what the others do, equilibrium payoffs ---
    elif gt in _MULTI_PLAYER:
        large_group = bool(context.group_payoff_rule and context.group_payoff_rule.group_size)
        if len(context.players) == 2 and not large_group:
            vizs.append(_with_priority(_build_matrix_viz(context, solution, classification_name), "primary"))
        else:
            vizs.append(_with_priority(_build_group_viz(context, solution), "primary"))
        simplex = _build_simplex_viz(solution, context)
        if simplex:  # already lists each player's expected payoff
            vizs.append(_with_priority(simplex, "secondary"))
        else:
            bar = _build_bar_viz(
                solution, context, "Equilibrium payoffs",
                description="Each player's payoff in the equilibrium",
            )
            if bar.type != "none":
                vizs.append(_with_priority(bar, "secondary"))

    # --- Signaling: tree with types, beliefs and each type's play ---
    elif gt in _SIGNALING:
        vizs.append(_with_priority(_build_game_tree_viz(context, solution, classification_name), "primary"))
        bar = _build_bar_viz(
            solution, context, "Expected payoffs",
            description="Each side's payoff averaged over the sender's possible types",
        )
        if bar.type != "none":
            vizs.append(_with_priority(bar, "secondary"))

    # --- Auctions: bids (the solver's payoffs field holds bids), bid curve ---
    elif gt in _AUCTION:
        expected = eq is not None and not eq.is_pure_strategy
        bar = _build_bar_viz(
            solution, context,
            "Expected bids" if expected else "Equilibrium bids",
            value_label="Expected bid" if expected else "Bid",
            description=(
                "Average bid of each bidder in the equilibrium (bidders who randomize)"
                if expected else "What each bidder should bid"
            ),
        )
        if bar.type != "none":
            vizs.append(_with_priority(bar, "primary"))
        bid_strategy_viz = _build_bid_strategy_viz(context, solution, classification_name)
        if bid_strategy_viz:
            vizs.append(_with_priority(bid_strategy_viz, "secondary"))

    # --- Cooperative: Shapley breakdown (cost split / value / voting power) ---
    elif gt in _COOPERATIVE:
        shapley = _build_shapley_viz(context, solution)
        if voting:
            shapley = shapley.model_copy(update={
                "title": "Voting power (Shapley-Shubik)",
                "description": "Share of all orderings in which each voter turns a losing group into a winning one",
                "data": {**shapley.data, "total_label": "Total voting power"},
            })
        vizs.append(_with_priority(shapley, "primary"))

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
