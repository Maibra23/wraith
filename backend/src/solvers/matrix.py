"""
Matrix game solver for simultaneous 2-player games.

Finds pure Nash equilibria, mixed Nash (2x2), and builds EquilibriumResult
from PayoffMatrix. Used for Prisoner's Dilemma, Coordination, Chicken, etc.
"""

import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.payoff_matrix import (
    PayoffMatrix,
    build_canonical_matrix,
    find_dominant_strategy,
    is_pareto_optimal,
)


def find_pure_nash_equilibria(matrix: PayoffMatrix) -> List[Tuple[int, int]]:
    """
    Find all pure strategy Nash equilibria.

    For each (i, j): i is best response to j for P1 (row) and j is best
    response to i for P2 (column).

    Args:
        matrix: Two-player PayoffMatrix.

    Returns:
        List of (row_idx, col_idx) that are pure Nash equilibria.
    """
    n0, n1 = matrix.shape
    equilibria: List[Tuple[int, int]] = []
    for i in range(n0):
        for j in range(n1):
            p1_best = matrix.payoffs[0][i, j] >= np.max(matrix.payoffs[0][:, j])
            p2_best = matrix.payoffs[1][i, j] >= np.max(matrix.payoffs[1][i, :])
            if p1_best and p2_best:
                equilibria.append((i, j))
    return equilibria


def find_mixed_equilibrium_2x2(matrix: PayoffMatrix) -> Optional[Dict]:
    """
    Find mixed strategy Nash equilibrium for 2x2 games (indifference principle).

    P2's mix (col 0 prob) from P1's payoffs: p = (d-b)/(a-b-c+d).
    P1's mix (row 0 prob) from P2's payoffs: q = (D-C)/(A-B-C+D).
    Notation: P1 payoffs a=[0,0], b=[0,1], c=[1,0], d=[1,1]; P2 payoffs A,B,C,D same.

    Returns:
        {"p1_mix": [q, 1-q], "p2_mix": [p, 1-p], "payoffs": {player_id: expected_payoff}}
        or None if denominators zero or probabilities outside [0,1].
    """
    if matrix.shape != (2, 2):
        return None
    a = float(matrix.payoffs[0][0, 0])
    b = float(matrix.payoffs[0][0, 1])
    c = float(matrix.payoffs[0][1, 0])
    d = float(matrix.payoffs[0][1, 1])
    denom_p = a - b - c + d
    if abs(denom_p) < 1e-12:
        return None
    p = (d - b) / denom_p  # P2 plays col 0 with prob p

    A = float(matrix.payoffs[1][0, 0])
    B = float(matrix.payoffs[1][0, 1])
    C = float(matrix.payoffs[1][1, 0])
    D = float(matrix.payoffs[1][1, 1])
    denom_q = A - B - C + D
    if abs(denom_q) < 1e-12:
        return None
    q = (D - C) / denom_q  # P1 plays row 0 with prob q

    if not (0 <= p <= 1 and 0 <= q <= 1):
        return None

    exp1 = q * (p * a + (1 - p) * b) + (1 - q) * (p * c + (1 - p) * d)
    exp2 = q * (p * A + (1 - p) * B) + (1 - q) * (p * C + (1 - p) * D)
    pid0, pid1 = matrix.player_ids[0], matrix.player_ids[1]
    return {
        "p1_mix": [q, 1 - q],
        "p2_mix": [p, 1 - p],
        "payoffs": {pid0: exp1, pid1: exp2},
    }


class MatrixGameSolver(SolverBase):
    """
    Solver for 2-player simultaneous matrix games.

    Tries dominant strategies, then pure Nash equilibria, then mixed (2x2).
    """

    _SUPPORTED = [
        GameType.PRISONERS_DILEMMA,
        GameType.COORDINATION,
        GameType.BATTLE_OF_SEXES,
        GameType.CHICKEN,
        GameType.STAG_HUNT,
        GameType.MATCHING_PENNIES,
        GameType.DEADLOCK,
        GameType.HARMONY,
    ]

    @property
    def name(self) -> str:
        return "Matrix Game Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.NASH_EQUILIBRIUM

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) != 2:
            return False
        timing = (context.timing or "").lower()
        if timing != "simultaneous":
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
        matrix: Optional[PayoffMatrix] = None
        warnings: List[str] = []
        try:
            matrix = PayoffMatrix.from_game_context(context)
        except ValueError:
            # Fallback: use canonical payoffs for known game types
            matrix = build_canonical_matrix(game_type.value, context)
            if matrix is not None:
                warnings.append(
                    "Payoffs were not fully specified in the scenario. "
                    "Using standard textbook payoffs for this game type."
                )
        if matrix is None:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=(
                    "Could not build payoff matrix from scenario and no canonical "
                    "fallback is available for this game type. Try specifying numeric "
                    "payoffs explicitly."
                ),
            )
        equilibria: List[EquilibriumResult] = []

        # 1) Dominant strategies: if both have one, (d1, d2) is equilibrium
        d1 = find_dominant_strategy(matrix, 0)
        d2 = find_dominant_strategy(matrix, 1)
        if d1 is not None and d2 is not None:
            profile = {matrix.player_ids[0]: d1, matrix.player_ids[1]: d2}
            payoffs = matrix.get_payoff(profile)
            strategies = {
                matrix.player_ids[0]: matrix.get_action_name(matrix.player_ids[0], d1),
                matrix.player_ids[1]: matrix.get_action_name(matrix.player_ids[1], d2),
            }
            pareto = is_pareto_optimal(matrix, profile)
            eq = EquilibriumResult(
                equilibrium_type="nash",
                strategies=strategies,
                payoffs=payoffs,
                is_pure_strategy=True,
                is_pareto_optimal=pareto,
                stability_explanation="Both players play dominant strategy.",
            )
            equilibria.append(eq)

        # 2) Pure Nash (if not already found via dominant)
        pure_list = find_pure_nash_equilibria(matrix)
        for (i, j) in pure_list:
            if d1 is not None and d2 is not None and i == d1 and j == d2:
                continue
            profile = {matrix.player_ids[0]: i, matrix.player_ids[1]: j}
            payoffs = matrix.get_payoff(profile)
            strategies = {
                matrix.player_ids[0]: matrix.get_action_name(matrix.player_ids[0], i),
                matrix.player_ids[1]: matrix.get_action_name(matrix.player_ids[1], j),
            }
            pareto = is_pareto_optimal(matrix, profile)
            eq = EquilibriumResult(
                equilibrium_type="nash",
                strategies=strategies,
                payoffs=payoffs,
                is_pure_strategy=True,
                is_pareto_optimal=pareto,
                stability_explanation="No player can improve by unilateral deviation.",
            )
            equilibria.append(eq)

        # 3) Mixed (2x2) if no pure found
        if not equilibria and matrix.shape == (2, 2):
            mixed = find_mixed_equilibrium_2x2(matrix)
            if mixed is not None:
                strategies = {
                    matrix.player_ids[0]: f"mix({mixed['p1_mix'][0]:.2f}, {mixed['p1_mix'][1]:.2f})",
                    matrix.player_ids[1]: f"mix({mixed['p2_mix'][0]:.2f}, {mixed['p2_mix'][1]:.2f})",
                }
                eq = EquilibriumResult(
                    equilibrium_type="nash",
                    strategies=strategies,
                    payoffs=mixed["payoffs"],
                    is_pure_strategy=False,
                    is_pareto_optimal=None,
                    stability_explanation="Mixed strategy Nash equilibrium (indifference).",
                )
                equilibria.append(eq)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if not equilibria:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=elapsed_ms,
                error_message="No equilibrium found.",
            )
        primary = equilibria[0]
        return SolverResult(
            success=True,
            equilibrium=primary,
            all_equilibria=equilibria,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )
