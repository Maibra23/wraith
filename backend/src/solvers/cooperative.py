"""
Cooperative game solver (Shapley value and core).

Provides CharacteristicFunction, shapley_value, is_in_core, and CooperativeSolver
for coalition games.
"""

from __future__ import annotations

import itertools
import math
import time
from typing import Dict, List

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult


class CharacteristicFunction:
    """
    Characteristic function v(S) for cooperative games.

    values: coalition (frozenset of player ids) -> value (float).
    """

    def __init__(self, values: Dict[frozenset, float] | None = None) -> None:
        self.values: Dict[frozenset, float] = dict(values or {})
        self.values.setdefault(frozenset(), 0.0)

    def __getitem__(self, coalition: frozenset) -> float:
        return self.values.get(coalition, 0.0)

    @classmethod
    def from_context(cls, context: GameContext) -> "CharacteristicFunction":
        """
        Build characteristic function from context payoffs.

        Expects context.payoffs with outcome describing coalition:
        - outcome "player_1" or "player_1,player_2" (comma-separated player ids).
        - outcome may also use player labels (e.g., "Maya", "Maya,James").
        Value is the coalition value v(S). Multiple payoffs for same coalition
        (e.g. one per player) are collapsed to one value (first seen).
        """
        player_ids = [p.id for p in context.players]
        values: Dict[frozenset, float] = {frozenset(): 0.0}
        valid_ids = set(player_ids)

        # Build label-to-id mapping for flexible matching
        label_to_id: Dict[str, str] = {}
        for p in context.players:
            label_to_id[p.id.lower()] = p.id
            if p.label:
                label_to_id[p.label.lower()] = p.id

        for pay in context.payoffs:
            outcome = (pay.outcome or "").strip()
            if not outcome:
                continue

            # Parse coalition members from outcome string
            # Support formats: "Maya,James", "Maya+James", "Maya and James", "v(Maya,James)"
            # Remove v() wrapper if present
            if outcome.lower().startswith("v(") and ")" in outcome:
                outcome = outcome[2:outcome.rindex(")")]

            # Split by various separators
            parts = []
            for sep in [",", "+", " and ", "&"]:
                if sep in outcome:
                    parts = [s.strip() for s in outcome.split(sep) if s.strip()]
                    break
            if not parts:
                parts = [outcome.strip()]

            # Map parts to player IDs
            coalition_ids = set()
            for part in parts:
                part_lower = part.lower()
                if part_lower in label_to_id:
                    coalition_ids.add(label_to_id[part_lower])
                elif part in valid_ids:
                    coalition_ids.add(part)

            coalition = frozenset(coalition_ids)
            if coalition and coalition not in values:
                values[coalition] = pay.value

        return cls(values=values)


def shapley_value(
    char_func: CharacteristicFunction,
    players: List[str],
) -> Dict[str, float]:
    """
    Compute Shapley value for each player.

    φᵢ(v) = Σ_{S⊆N\\{i}} [|S|!(n-|S|-1)!/n!] × [v(S∪{i}) - v(S)]

    Uses itertools.combinations for subsets of N\\{i}.
    """
    n = len(players)
    if n == 0:
        return {}
    shapley: Dict[str, float] = {p: 0.0 for p in players}
    for player in players:
        others = [p for p in players if p != player]
        for size in range(n):
            for subset in itertools.combinations(others, size):
                S = frozenset(subset)
                S_with_i = S | {player}
                v_with = char_func[S_with_i]
                v_without = char_func[S]
                marginal = v_with - v_without
                weight = (
                    math.factorial(size)
                    * math.factorial(n - size - 1)
                    / math.factorial(n)
                )
                shapley[player] += weight * marginal
    return shapley


def is_in_core(
    allocation: Dict[str, float],
    char_func: CharacteristicFunction,
    players: List[str],
    tolerance: float = 1e-10,
) -> bool:
    """
    Check if allocation is in the core.

    Allocation is in the core iff no blocking coalition exists:
    for all S, sum_{i in S} x_i >= v(S).
    """
    for size in range(1, len(players) + 1):
        for subset in itertools.combinations(players, size):
            S = frozenset(subset)
            coalition_value = char_func[S]
            allocation_sum = sum(allocation.get(p, 0.0) for p in subset)
            if allocation_sum < coalition_value - tolerance:
                return False
    return True


class CooperativeSolver(SolverBase):
    """
    Solver for coalition games using Shapley value.
    """

    _SUPPORTED = [
        GameType.COALITION_GAME,
        GameType.COST_SHARING_GAME,
        GameType.VOTING_GAME,
    ]

    @property
    def name(self) -> str:
        return "Cooperative Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.SHAPLEY_VALUE

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) < 2:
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
                error_message="Game type not supported or too few players.",
            )
        try:
            char_func = CharacteristicFunction.from_context(context)
        except Exception as e:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=f"Failed to build characteristic function: {e}",
            )
        if len(char_func.values) <= 1:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=(
                    "Coalition values not extracted. For cooperative / cost-sharing / voting games, "
                    "provide payoffs with outcome as coalition identifier (e.g. 'player_1', 'player_1,player_2') "
                    "and value as the coalition value v(S)."
                ),
            )
        players = [p.id for p in context.players]
        allocation = shapley_value(char_func, players)
        if not allocation:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="Shapley value produced empty allocation.",
            )
        grand = frozenset(players)
        total_v = char_func[grand]
        warnings: List[str] = []
        if total_v == 0 and len(char_func.values) <= 1:
            warnings.append(
                "No coalition values were found in the scenario. "
                "For cost sharing / coalition games, add payoffs with outcomes like "
                "'player_1,player_2' or 'Maya,James' and the coalition value."
            )
        strategies = {p: "Shapley allocation" for p in players}
        equilibrium = EquilibriumResult(
            equilibrium_type="shapley_value",
            strategies=strategies,
            payoffs=allocation,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation="Shapley value: fair allocation by marginal contributions.",
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if abs(sum(allocation.values()) - total_v) > 1e-9:
            warnings.append(
                f"Shapley sum {sum(allocation.values()):.4f} != v(N) {total_v:.4f}"
            )
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )
