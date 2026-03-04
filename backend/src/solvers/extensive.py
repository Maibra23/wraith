"""
Extensive form solver for sequential games.

Provides GameNode, GameTree, backward induction, and ExtensiveFormSolver
for subgame perfect equilibrium in sequential games.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext, Payoff
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.beliefs import compute_bayesian_beliefs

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
        tree: Optional[GameTree] = None
        if game_type == GameType.ULTIMATUM_GAME:
            tree = self._build_ultimatum_tree(context)
        else:
            tree = self._build_tree_from_context(context)
        if tree is None:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message="Could not build game tree from context.",
            )
        strategies, payoffs = backward_induction(tree)
        if not strategies:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="Backward induction produced no strategies.",
            )
        edge_beliefs: Optional[Dict[str, float]] = None
        receiver_strategy_by_signal: Optional[Dict[str, str]] = None
        if game_type in _SIGNALING_TYPES and context.players:
            p1_id = context.players[0].id
            p2_id = context.players[1].id
            p1_actions = context.actions.get(p1_id, [])
            eq_sender_action = strategies.get(p1_id)
            if p1_actions and eq_sender_action is not None:
                edge_beliefs = compute_bayesian_beliefs(
                    actions=p1_actions,
                    eq_action=eq_sender_action,
                )
            receiver_strategy_by_signal = receiver_strategy_by_signal_from_tree(
                tree, p2_id
            )
        equilibrium = EquilibriumResult(
            equilibrium_type="subgame_perfect",
            strategies=strategies,
            payoffs=payoffs,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation="Subgame perfect equilibrium via backward induction.",
            edge_beliefs=edge_beliefs,
            receiver_strategy_by_signal=receiver_strategy_by_signal,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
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

    def _build_tree_from_context(self, context: GameContext) -> Optional[GameTree]:
        """
        Build a 2-player sequential tree from context: first player moves first,
        second moves second. Uses PayoffMatrix._outcome_to_indices for robust
        outcome parsing. Infers actions from payoffs when context.actions is empty.
        """
        from backend.src.solvers.payoff_matrix import PayoffMatrix

        players = context.players
        if len(players) < 2:
            return None
        p0_id = players[0].id
        p1_id = players[1].id
        actions0 = list(context.actions.get(p0_id, []))
        actions1 = list(context.actions.get(p1_id, []))
        if not actions0 or not actions1:
            inferred0, inferred1 = self._infer_actions_from_payoffs(context, p0_id, p1_id)
            if inferred0 and inferred1:
                actions0, actions1 = inferred0, inferred1
            else:
                return None
        n0, n1 = len(actions0), len(actions1)
        # Build payoff matrix from context.payoffs using robust parsing
        payoff_map: Dict[Tuple[int, int], Dict[str, float]] = {}
        for pay in context.payoffs:
            result = PayoffMatrix._outcome_to_indices(
                pay.outcome, actions0, actions1, n0, n1
            )
            if result is not None:
                i, j = result
                if (i, j) not in payoff_map:
                    payoff_map[(i, j)] = {p0_id: 0.0, p1_id: 0.0}
                payoff_map[(i, j)][pay.player] = pay.value
        # Fill missing cells with zeros
        for i in range(n0):
            for j in range(n1):
                if (i, j) not in payoff_map:
                    payoff_map[(i, j)] = {p0_id: 0.0, p1_id: 0.0}
        def payoff_func(a0: str, a1: str) -> Dict[str, float]:
            try:
                i = actions0.index(a0)
                j = actions1.index(a1)
            except ValueError:
                return {p0_id: 0.0, p1_id: 0.0}
            return payoff_map.get((i, j), {p0_id: 0.0, p1_id: 0.0})
        return GameTree.from_stackelberg(
            p0_id, p1_id, actions0, actions1, payoff_func
        )
