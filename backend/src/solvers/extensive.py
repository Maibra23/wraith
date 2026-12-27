"""
Extensive form solver for sequential games.

Provides GameNode, GameTree, backward induction, and ExtensiveFormSolver
for subgame perfect equilibrium in sequential games.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext, Payoff
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.utils.player_names import is_you, possessive, subject, verb_for

_SIGNALING_TYPES = {
    GameType.BEER_QUICHE,
    GameType.JOB_MARKET_SIGNALING,
    GameType.CHEAP_TALK,
}


@dataclass
class GameNode:
    """
    Node in an extensive-form game tree.

    - player: ID of player to move, or "terminal" for terminal nodes.
    - children: action label -> child node (empty for terminal).
    - payoffs: player_id -> payoff (only for terminal nodes).
    """

    player: str
    children: Dict[str, "GameNode"] = field(default_factory=dict)
    payoffs: Optional[Dict[str, float]] = None

    @property
    def is_terminal(self) -> bool:
        return len(self.children) == 0


class GameTree:
    """Extensive-form game tree with root node."""

    def __init__(self, root: GameNode) -> None:
        self.root = root

    @classmethod
    def from_ultimatum(
        cls,
        total_amount: float,
        proposer_id: str,
        responder_id: str,
    ) -> "GameTree":
        """
        Build ultimatum game tree: proposer offers 0..total_amount (integer);
        responder Accept or Reject at each offer. Accept at x -> (total_amount-x, x);
        Reject -> (0, 0).
        """
        n = int(round(total_amount))
        if n < 0:
            n = 0
        # Root: proposer chooses offer in 0..n
        children: Dict[str, GameNode] = {}
        for x in range(n + 1):
            action = f"Offer {x}"
            # Responder node after this offer
            accept_payoffs = {proposer_id: float(n - x), responder_id: float(x)}
            reject_payoffs = {proposer_id: 0.0, responder_id: 0.0}
            accept_node = GameNode(player="terminal", payoffs=accept_payoffs)
            reject_node = GameNode(player="terminal", payoffs=reject_payoffs)
            responder_children = {"Accept": accept_node, "Reject": reject_node}
            responder_node = GameNode(
                player=responder_id,
                children=responder_children,
            )
            children[action] = responder_node
        root = GameNode(player=proposer_id, children=children)
        return cls(root=root)

    @classmethod
    def from_stackelberg(
        cls,
        leader_id: str,
        follower_id: str,
        leader_actions: List[str],
        follower_actions: List[str],
        payoff_func: Callable[[str, str], Dict[str, float]],
    ) -> "GameTree":
        """
        Build Stackelberg tree: leader moves first, follower observes and responds.
        payoff_func(leader_action, follower_action) -> {leader_id: float, follower_id: float}.
        """
        children: Dict[str, GameNode] = {}
        for la in leader_actions:
            follower_children: Dict[str, GameNode] = {}
            for fa in follower_actions:
                payoffs = payoff_func(la, fa)
                follower_children[fa] = GameNode(player="terminal", payoffs=payoffs)
            children[la] = GameNode(player=follower_id, children=follower_children)
        root = GameNode(player=leader_id, children=children)
        return cls(root=root)


def backward_induction(tree: GameTree) -> Tuple[Dict[str, str], Dict[str, float]]:
    """
    Solve sequential game by backward induction.

    Returns:
        (strategies, payoffs): equilibrium action per player and resulting payoff vector.
    """
    strategies: Dict[str, str] = {}
    payoff_out: Dict[str, float] = {}

    def solve_node(node: GameNode) -> Dict[str, float]:
        if node.is_terminal and node.payoffs is not None:
            return dict(node.payoffs)
        best_action: Optional[str] = None
        best_payoff = -float("inf")
        for action, child in node.children.items():
            child_payoffs = solve_node(child)
            player_payoff = child_payoffs.get(node.player, -float("inf"))
            if player_payoff > best_payoff:
                best_payoff = player_payoff
                best_action = action
        if best_action is not None:
            strategies[node.player] = best_action
            return solve_node(node.children[best_action])
        return {}

    payoff_out = solve_node(tree.root)
    return strategies, payoff_out


def receiver_strategy_by_signal_from_tree(
    tree: GameTree, receiver_id: str
) -> Dict[str, str]:
    """
    For signaling games: compute receiver's best response at each information set
    (one per sender action). Returns sender_action -> receiver_action.
    """
    out: Dict[str, str] = {}
    for sender_action, receiver_node in tree.root.children.items():
        if receiver_node.is_terminal or receiver_node.player != receiver_id:
            continue
        best_action: Optional[str] = None
        best_payoff = -float("inf")
        for rec_action, child in receiver_node.children.items():
            if child.is_terminal and child.payoffs is not None:
                p = child.payoffs.get(receiver_id, -float("inf"))
                if p > best_payoff:
                    best_payoff = p
                    best_action = rec_action
        if best_action is not None:
            out[sender_action] = best_action
    return out


@dataclass
class PayoffGrid:
    """Two-stage game: leader picks a row, follower observes it and picks a column."""

    leader_id: str
    follower_id: str
    leader_actions: List[str]
    follower_actions: List[str]
    cells: Dict[Tuple[int, int], Dict[str, float]]
    warnings: List[str] = field(default_factory=list)
    # Leader moves after which the follower's reply doesn't matter (one described outcome)
    collapsed: Set[int] = field(default_factory=set)

    def to_tree(self) -> GameTree:
        def payoff_func(a0: str, a1: str) -> Dict[str, float]:
            i = self.leader_actions.index(a0)
            j = self.follower_actions.index(a1)
            return dict(self.cells[(i, j)])

        return GameTree.from_stackelberg(
            self.leader_id, self.follower_id,
            self.leader_actions, self.follower_actions, payoff_func,
        )


def _player_labels(context: GameContext) -> Dict[str, str]:
    return {p.id: (p.label or p.id) for p in context.players}


def _fmt(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 1e-9 else f"{x:,.2f}"


def solve_leader_follower(
    grid: PayoffGrid, labels: Dict[str, str]
) -> Tuple[Dict[str, str], Dict[str, float], str, List[str], Dict[str, str]]:
    """
    Backward induction on a complete PayoffGrid.

    The follower best-responds to every leader move (ties broken in the leader's favor,
    the usual Stackelberg convention); the leader then picks the move whose induced
    outcome pays it most. Returns (strategies, payoffs, explanation, tie_warnings,
    follower_plan) where follower_plan maps each leader move to the follower's reply.
    """
    L, F = grid.leader_id, grid.follower_id
    ln, fn = labels.get(L, L), labels.get(F, F)
    n0, n1 = len(grid.leader_actions), len(grid.follower_actions)
    warnings: List[str] = []
    plan: Dict[int, int] = {}
    for i in range(n0):
        best_f = max(grid.cells[(i, j)][F] for j in range(n1))
        tied = [j for j in range(n1) if abs(grid.cells[(i, j)][F] - best_f) < 1e-9]
        plan[i] = max(tied, key=lambda j: grid.cells[(i, j)][L])
        if len({grid.cells[(i, j)][L] for j in tied}) > 1:
            warnings.append(
                f"{fn} {verb_for(fn, 'is')} indifferent after '{grid.leader_actions[i]}'; "
                f"assumed {'you' if is_you(fn) else 'they'} pick the reply better for {subject(ln)}."
            )
    values = [grid.cells[(i, plan[i])][L] for i in range(n0)]
    best_l = max(values)
    tied_rows = [i for i in range(n0) if abs(values[i] - best_l) < 1e-9]
    i_star = tied_rows[0]
    if len(tied_rows) > 1:
        warnings.append(
            f"{ln} {verb_for(ln, 'is')} indifferent between "
            + ", ".join(f"'{grid.leader_actions[i]}'" for i in tied_rows)
            + "; the first is reported."
        )
    j_star = plan[i_star]
    if len({tuple(sorted(grid.cells[(i_star, j)].items())) for j in range(n1)}) == 1 and n0 > 1:
        # The follower's reply changes nothing after this move (e.g. after "Do not invest"), so
        # any reply is "best"; report the one they make where it matters, so the result reads
        # "Do not invest / Keep all $3,000", not an arbitrary "Pay back"
        others = [plan[i] for i in range(n0) if i != i_star]
        j_star = max(set(others), key=others.count)
    strategies = {L: grid.leader_actions[i_star], F: grid.follower_actions[j_star]}
    payoffs = dict(grid.cells[(i_star, j_star)])

    replies = "; ".join(
        f"after '{grid.leader_actions[i]}' -> '{grid.follower_actions[plan[i]]}'"
        for i in range(n0)
    )
    induced = ", ".join(
        f"'{grid.leader_actions[i]}' gives {_fmt(values[i])}" for i in range(n0)
    )
    explanation = (
        f"Subgame perfect equilibrium via backward induction. "
        f"{possessive(fn, start=True)} best reply to each move: {replies}. "
        f"Anticipating these replies, {possessive(ln)} options pay: {induced}; "
        f"so {subject(ln)} {verb_for(ln, 'plays')} '{grid.leader_actions[i_star]}'."
    )
    follower_plan = {
        grid.leader_actions[i]: grid.follower_actions[plan[i]] for i in range(n0)
    }
    return strategies, payoffs, explanation, warnings, follower_plan


_MULTIPLIER_WORDS = {"doubled": 2.0, "tripled": 3.0, "quadrupled": 4.0, "quintupled": 5.0}
_FRACTION_WORDS = [
    (r"\b(nothing|none|zero|keep(s)? (it )?all|keep everything)\b", 0.0),
    (r"\btwo[- ]thirds\b", 2 / 3),
    (r"\b(a |one[- ])?third\b", 1 / 3),
    (r"\b(a |one[- ])?quarter\b", 0.25),
    (r"\bhalf\b", 0.5),
    (r"\b(all|everything|entire|full)\b", 1.0),
]


def _money(text: str) -> Optional[float]:
    m = re.search(r"\$?\s*(\d[\d,]*(?:\.\d+)?)", text)
    return float(m.group(1).replace(",", "")) if m else None


def _trust_game_grid(
    context: GameContext, p0_id: str, p1_id: str, actions0: List[str], actions1: List[str]
) -> Optional[PayoffGrid]:
    """
    Build trust-game payoffs from the scenario's rules when the parser gave none:
    the investor keeps E - x and the trustee receives m * x, then returns part of it.
    Needs the endowment E, the multiplier m, an amount in every send action and a
    share (or amount) in every return action; otherwise returns None.
    """
    text = (context.raw_scenario or "").lower()
    endow_m = re.search(
        r"(?:starts? (?:out )?with|has|is given|gets|endowment of|receives)\s+\$\s*(\d[\d,]*(?:\.\d+)?)", text
    )
    if not endow_m:
        return None
    endowment = float(endow_m.group(1).replace(",", ""))
    mult = next((v for w, v in _MULTIPLIER_WORDS.items() if w in text), None)
    if mult is None:
        mm = re.search(r"(?:multiplied by|times)\s+(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?)\s*x\b", text)
        if not mm:
            return None
        mult = float(mm.group(1) or mm.group(2))

    sends: List[float] = []
    for a in actions0:
        al = a.lower()
        amount = _money(al)
        if amount is None:
            if re.search(r"\b(nothing|none|zero)\b", al):
                amount = 0.0
            elif re.search(r"\b(all|everything|entire)\b", al):
                amount = endowment
            elif "half" in al:
                amount = endowment / 2
            else:
                return None
        if amount > endowment + 1e-9:
            return None
        sends.append(amount)

    returns: List[Tuple[str, float]] = []  # ("share", fraction) or ("amount", dollars)
    for a in actions1:
        al = a.lower()
        pct = re.search(r"(\d+(?:\.\d+)?)\s*%", al)
        if pct:
            returns.append(("share", float(pct.group(1)) / 100))
            continue
        frac = next((v for p, v in _FRACTION_WORDS if re.search(p, al)), None)
        if frac is not None:
            returns.append(("share", frac))
            continue
        amount = _money(al)
        if amount is None:
            return None
        returns.append(("amount", amount))

    cells: Dict[Tuple[int, int], Dict[str, float]] = {}
    for i, x in enumerate(sends):
        received = mult * x
        for j, (kind, v) in enumerate(returns):
            back = received * v if kind == "share" else min(v, received)
            cells[(i, j)] = {p0_id: endowment - x + back, p1_id: received - back}
    grid = PayoffGrid(p0_id, p1_id, actions0, actions1, cells)
    grid.warnings.append(
        f"Payoffs built from the scenario's rules: endowment {_fmt(endowment)}, "
        f"amount sent is multiplied by {_fmt(mult)}."
    )
    return grid


class ExtensiveFormSolver(SolverBase):
    """
    Solver for sequential games using backward induction (subgame perfect equilibrium).
    """

    _SUPPORTED = [
        GameType.ULTIMATUM_GAME,
        GameType.STACKELBERG,
        GameType.ENTRY_DETERRENCE,
        GameType.ALTERNATING_OFFERS,
        GameType.CENTIPEDE,
        GameType.TRUST_GAME,
        GameType.CHEAP_TALK,
        GameType.BEER_QUICHE,
        GameType.JOB_MARKET_SIGNALING,
    ]

    @property
    def name(self) -> str:
        return "Extensive Form Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.SUBGAME_PERFECT

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) != 2:
            return False
        # Signaling games are inherently sequential (sender → receiver)
        if game_type in _SIGNALING_TYPES:
            return True
        timing = (context.timing or "").lower()
        if timing != "sequential":
            return False
        return True

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=err,
            )
        if not self.can_solve(context, game_type):
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message="Context is not sequential or game type not supported.",
            )
        warnings: List[str] = []
        stability = "Subgame perfect equilibrium via backward induction."
        follower_plan: Optional[Dict[str, str]] = None
        tree: Optional[GameTree] = None
        if game_type == GameType.ULTIMATUM_GAME:
            tree = self._build_ultimatum_tree(context)
            if tree is None:
                return SolverResult(
                    success=False,
                    solver_name=self.name,
                    error_message="Could not build game tree from context.",
                )
            strategies, payoffs = backward_induction(tree)
        else:
            try:
                grid = self._build_payoff_grid(context, game_type)
            except ValueError as e:
                return SolverResult(
                    success=False,
                    solver_name=self.name,
                    computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                    error_message=str(e),
                )
            warnings.extend(grid.warnings)
            strategies, payoffs, stability, tie_warnings, follower_plan = solve_leader_follower(
                grid, _player_labels(context)
            )
            warnings.extend(tie_warnings)
            tree = grid.to_tree()
        if not strategies:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="Backward induction produced no strategies.",
            )
        # No sender types in this model, so there are no beliefs to report (the PBE solver
        # in signaling.py handles games whose parse describes types)
        receiver_strategy_by_signal: Optional[Dict[str, str]] = None
        if game_type in _SIGNALING_TYPES and context.players:
            p2_id = context.players[1].id
            receiver_strategy_by_signal = follower_plan or receiver_strategy_by_signal_from_tree(
                tree, p2_id
            )
        equilibrium = EquilibriumResult(
            equilibrium_type="subgame_perfect",
            strategies=strategies,
            payoffs=payoffs,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=stability,
            receiver_strategy_by_signal=receiver_strategy_by_signal,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )

    def _build_ultimatum_tree(self, context: GameContext) -> Optional[GameTree]:
        """Infer total amount and player roles from context and build ultimatum tree."""
        players = context.players
        if len(players) < 2:
            return None
        proposer_id = players[0].id
        responder_id = players[1].id
        total = 100.0
        for p in context.payoffs:
            if p.player == proposer_id or p.player == responder_id:
                total = max(total, abs(p.value) * 2)
        if context.outside_options:
            total = max(total, sum(context.outside_options.values()) * 2)
        return GameTree.from_ultimatum(total, proposer_id, responder_id)

    def _infer_actions_from_payoffs(
        self, context: GameContext, p0_id: str, p1_id: str
    ) -> Tuple[List[str], List[str]]:
        """
        Infer leader and follower action lists from payoff outcomes when context.actions is empty.
        Outcome format is "Action0, Action1" (comma-separated in player order).
        """
        order0: List[str] = []
        order1: List[str] = []
        seen0: set = set()
        seen1: set = set()
        for pay in context.payoffs or []:
            outcome = (pay.outcome or "").strip()
            if "," in outcome:
                parts = [s.strip() for s in outcome.split(",", 1)]
                if len(parts) >= 2:
                    if parts[0] not in seen0:
                        order0.append(parts[0])
                        seen0.add(parts[0])
                    if parts[1] not in seen1:
                        order1.append(parts[1])
                        seen1.add(parts[1])
        return order0, order1

    def _build_payoff_grid(self, context: GameContext, game_type: GameType) -> "PayoffGrid":
        """
        Build the (leader action, follower action) payoff grid: the first player moves
        first, the second observes and responds. Uses PayoffMatrix._outcome_to_indices
        for outcome parsing and infers actions from payoffs when context.actions is empty.

        Never invents payoffs. Raises ValueError (so the hybrid factory falls back) when
        a leader move has no described consequence, or when a signaling game is missing
        message/response pairs. The one gap that is filled: a leader move with a single
        described outcome (e.g. "Stay out") means the follower's reply there does not
        change payoffs, so that outcome applies to every reply.
        """
        from backend.src.solvers.payoff_matrix import PayoffMatrix

        players = context.players
        p0_id = players[0].id
        p1_id = players[1].id
        actions0 = list(context.actions.get(p0_id, []))
        actions1 = list(context.actions.get(p1_id, []))
        if not actions0 or not actions1:
            inferred0, inferred1 = self._infer_actions_from_payoffs(context, p0_id, p1_id)
            if not (inferred0 and inferred1):
                raise ValueError("Could not determine both players' moves for the game tree.")
            actions0, actions1 = inferred0, inferred1
        n0, n1 = len(actions0), len(actions1)

        partial: Dict[Tuple[int, int], Dict[str, float]] = {}
        for pay in context.payoffs:
            if pay.player not in (p0_id, p1_id):
                continue
            idx = PayoffMatrix._outcome_to_indices(pay.outcome, actions0, actions1, n0, n1)
            if idx is not None:
                partial.setdefault(idx, {})[pay.player] = float(pay.value)
        cells = {k: v for k, v in partial.items() if p0_id in v and p1_id in v}
        half = next((k for k in sorted(partial) if k not in cells), None)

        grid = PayoffGrid(p0_id, p1_id, actions0, actions1, cells)
        if len(cells) == n0 * n1:
            return grid
        if game_type == GameType.TRUST_GAME:
            trust = _trust_game_grid(context, p0_id, p1_id, actions0, actions1)
            if trust is not None:
                return trust
        if half is not None:
            gap = players[1] if p0_id in partial[half] else players[0]
            raise ValueError(
                f"The payoff for {subject(gap.label or gap.id)} is missing for the case '{actions0[half[0]]}' "
                f"followed by '{actions1[half[1]]}'. Add this number for an exact answer."
            )
        if not cells:
            raise ValueError(
                "No payoffs were found for the players' moves. Say what each outcome is worth to each side "
                "for an exact answer."
            )
        if game_type in _SIGNALING_TYPES:
            raise ValueError(
                f"Only {len(cells)} of the {n0 * n1} combinations of message and answer have payoffs. "
                "Add the missing numbers for an exact answer."
            )
        for i, a0 in enumerate(actions0):
            known = [j for j in range(n1) if (i, j) in cells]
            if len(known) == n1:
                continue
            if not known:
                raise ValueError(
                    f"No payoffs were given for what happens after '{a0}'. Add them for an exact answer."
                )
            if len(known) > 1:
                raise ValueError(
                    f"After '{a0}', only {len(known)} of the {n1} answers have payoffs. "
                    "Add the missing numbers for an exact answer."
                )
            only = cells[(i, known[0])]
            for j in range(n1):
                cells.setdefault((i, j), dict(only))
            grid.collapsed.add(i)
            grid.warnings.append(
                f"Only one outcome was described after '{a0}'; assumed the second "
                f"mover's response there does not change the payoffs."
            )
        return grid
