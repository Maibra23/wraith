"""
Zero-sum game solver using minimax (saddle point or LP for mixed strategy).
"""

import time
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.optimize import linprog

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.payoff_matrix import PayoffMatrix, build_canonical_matrix


def find_saddle_point(p1_payoffs: np.ndarray) -> Optional[Tuple[int, int]]:
    """
    Find saddle point (pure strategy minimax) if it exists.

    row_mins = min of each row; col_maxs = max of each column.
    maximin = max(row_mins); minimax = min(col_maxs).
    If maximin == minimax, return (argmax row_mins, argmin col_maxs).

    Args:
        p1_payoffs: Row player payoff matrix (2D), shape (n_rows, n_cols).

    Returns:
        (row_idx, col_idx) of saddle point, or None.
    """
    p1_payoffs = np.asarray(p1_payoffs, dtype=float)
    row_mins = np.min(p1_payoffs, axis=1)
    col_maxs = np.max(p1_payoffs, axis=0)
    maximin = np.max(row_mins)
    minimax = np.min(col_maxs)
    if maximin != minimax:
        return None
    row_idx = int(np.argmax(row_mins))
    col_idx = int(np.argmin(col_maxs))
    return (row_idx, col_idx)


def solve_zero_sum_lp(p1_payoffs: np.ndarray) -> Dict:
    """
    Solve zero-sum game for mixed strategies via linear programming.

    Row player maximizes v s.t. sum_i p_i * A[i,j] >= v for all j, sum p_i = 1, p_i >= 0.
    linprog minimizes: use min -v so c = [0,...,0,-1] for x = [p_1,...,p_m, v].
    Constraints: v - sum_i p_i A[i,j] <= 0 for each j; sum p_i = 1.

    Args:
        p1_payoffs: Row player payoff matrix A, shape (m, n).

    Returns:
        {"p1_strategy": [prob per row], "p2_strategy": [prob per col], "game_value": v}
        P2 strategy is from dual / second LP (minimax for column player).
    """
    A = np.asarray(p1_payoffs, dtype=float)
    m, n = A.shape
    # Row player LP: max v s.t. A.T @ p >= v (for all j), sum p = 1, p >= 0.
    # x = [p_0,...,p_{m-1}, v]. min -v = max v. c = [0]*m + [-1]
    c = np.zeros(m + 1)
    c[-1] = -1.0
    # A_ub: for each j, sum_i p_i A[i,j] >= v  =>  v - sum_i p_i A[i,j] <= 0
    # Row j: [ -A[0,j], -A[1,j], ..., -A[m-1,j], 1 ] . x <= 0
    A_ub = np.column_stack([-A.T, np.ones(n)])  # (n, m+1)
    b_ub = np.zeros(n)
    A_eq = np.zeros((1, m + 1))
    A_eq[0, :m] = 1.0
    b_eq = np.array([1.0])
    bounds = [(0, None)] * m + [(None, None)]
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success:
        return {"p1_strategy": [], "p2_strategy": [], "game_value": np.nan}
    p1_strategy = list(res.x[:m])
    game_value = float(res.x[-1])

    # Column player LP: min w s.t. A @ q <= w (for all i), sum q = 1, q >= 0.
    # min w. y = [q_0,...,q_{n-1}, w]. c2 = [0]*n + [1]
    c2 = np.zeros(n + 1)
    c2[-1] = 1.0
    A_ub2 = np.column_stack([A, -np.ones(m)])  # (m, n+1): A@q - w <= 0
    b_ub2 = np.zeros(m)
    A_eq2 = np.zeros((1, n + 1))
    A_eq2[0, :n] = 1.0
    b_eq2 = np.array([1.0])
    bounds2 = [(0, None)] * n + [(None, None)]
    res2 = linprog(c2, A_ub=A_ub2, b_ub=b_ub2, A_eq=A_eq2, b_eq=b_eq2, bounds=bounds2, method="highs")
    if not res2.success:
        p2_strategy = [1.0 / n] * n  # fallback uniform
    else:
        p2_strategy = list(res2.x[:n])
    return {
        "p1_strategy": p1_strategy,
        "p2_strategy": p2_strategy,
        "game_value": game_value,
    }


class ZeroSumSolver(SolverBase):
    """
    Solver for 2-player zero-sum games (minimax).

    Tries saddle point first, then LP for mixed strategy.
    """

    _SUPPORTED = [GameType.MATCHING_PENNIES]

    @property
    def name(self) -> str:
        return "Zero-Sum Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.MINIMAX

    def _is_zero_sum(self, matrix: PayoffMatrix, tol: float = 1e-9) -> bool:
        """
        Check if payoffs sum to the same constant in every cell (constant-sum games are
        strategically identical to zero-sum ones: player 2 gets that constant minus player 1).
        """
        total = matrix.payoffs[0] + matrix.payoffs[1]
        return bool(np.all(np.abs(total - total.flat[0]) <= tol))

    def _build_matrix(self, context: GameContext, game_type: GameType) -> Optional[PayoffMatrix]:
        """Try from_game_context, fall back to canonical payoffs."""
        try:
            return PayoffMatrix.from_game_context(context)
        except (ValueError, KeyError):
            return build_canonical_matrix(game_type.value, context)

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) != 2:
            return False
        matrix = self._build_matrix(context, game_type)
        if matrix is None:
            return False
        if not self._is_zero_sum(matrix):
            return False
        return True

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(success=False, solver_name=self.name, error_message=err)
        matrix = self._build_matrix(context, game_type)
        if matrix is None:
            return SolverResult(
                success=False, solver_name=self.name,
                error_message="Could not build payoff matrix from scenario.",
            )
        if not self._is_zero_sum(matrix):
            # Labelled zero-sum from the wording, but the payoffs say otherwise: solve the
            # general game rather than fail (no LLM fallback exists for matrix games)
            from backend.src.solvers.matrix import MatrixGameSolver

            result = MatrixGameSolver().solve(context, game_type)
            result.warnings = list(result.warnings) + [
                "The payoffs are not zero-sum, so the general Nash equilibrium was computed."
            ]
            return result
        p1_payoffs = matrix.payoffs[0]
        pid0, pid1 = matrix.player_ids[0], matrix.player_ids[1]
        equilibria: List[EquilibriumResult] = []
        warnings: List[str] = []

        # 1) Saddle point (pure strategy)
        saddle = find_saddle_point(p1_payoffs)
        if saddle is not None:
            i, j = saddle
            profile = {pid0: i, pid1: j}
            payoffs = matrix.get_payoff(profile)
            strategies = {
                pid0: matrix.get_action_name(pid0, i),
                pid1: matrix.get_action_name(pid1, j),
            }
            eq = EquilibriumResult(
                equilibrium_type="minimax",
                strategies=strategies,
                payoffs=payoffs,
                is_pure_strategy=True,
                is_pareto_optimal=True,
                stability_explanation="Saddle point (maximin = minimax).",
            )
            equilibria.append(eq)

        # 2) Mixed strategy via LP if no saddle
        if not equilibria:
            lp_result = solve_zero_sum_lp(p1_payoffs)
            if lp_result["p1_strategy"] and not np.isnan(lp_result["game_value"]):
                v = lp_result["game_value"]
                p1_strat = lp_result["p1_strategy"]
                p2_strat = lp_result["p2_strategy"]
                strategies = {
                    pid0: f"mix({', '.join(f'{x:.2f}' for x in p1_strat)})",
                    pid1: f"mix({', '.join(f'{x:.2f}' for x in p2_strat)})",
                }
                constant = float((matrix.payoffs[0] + matrix.payoffs[1]).flat[0])
                payoffs = {pid0: v, pid1: constant - v}
                eq = EquilibriumResult(
                    equilibrium_type="minimax",
                    strategies=strategies,
                    payoffs=payoffs,
                    is_pure_strategy=False,
                    is_pareto_optimal=True,
                    stability_explanation="Mixed strategy minimax equilibrium (LP).",
                    mixed_strategy={
                        pid0: dict(zip(matrix.action_names[pid0], p1_strat)),
                        pid1: dict(zip(matrix.action_names[pid1], p2_strat)),
                    },
                )
                equilibria.append(eq)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        if not equilibria:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=elapsed_ms,
                error_message="No minimax solution found.",
            )
        return SolverResult(
            success=True,
            equilibrium=equilibria[0],
            all_equilibria=equilibria,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )
