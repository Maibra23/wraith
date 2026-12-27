"""
Matrix game solver for simultaneous 2-player games.

Finds pure Nash equilibria, mixed Nash (2x2), and builds EquilibriumResult
from PayoffMatrix. Used for Prisoner's Dilemma, Coordination, Chicken, etc.
"""

import itertools
import re
import time
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.payoff_matrix import (
    PayoffMatrix,
    find_dominant_strategy,
    is_indifferent,
    is_pareto_optimal,
    is_strictly_dominant,
)
from backend.src.utils.formatting import format_share
from backend.src.utils.player_names import subject, verb_for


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


def _indifference_mix(M: np.ndarray) -> Optional[Tuple[np.ndarray, float]]:
    """
    Opponent mix y (summing to 1) that makes every row of the square block M pay the same
    value v: solves M y = v and sum(y) = 1. None if the system is singular.
    """
    k = M.shape[0]
    lhs = np.zeros((k + 1, k + 1))
    lhs[:k, :k] = M
    lhs[:k, k] = -1.0
    lhs[k, :k] = 1.0
    rhs = np.zeros(k + 1)
    rhs[k] = 1.0
    try:
        sol = np.linalg.solve(lhs, rhs)
    except np.linalg.LinAlgError:
        return None
    return sol[:k], float(sol[k])


def find_mixed_equilibrium_support_enum(
    matrix: PayoffMatrix, max_actions: int = 6, tol: float = 1e-9
) -> Optional[Dict]:
    """
    Mixed Nash equilibrium of an m x n game by support enumeration (equal-size supports,
    which covers every nondegenerate game). For each pair of supports, each player's mix
    must make the other indifferent across their support, be non-negative, and leave no
    action outside the support paying more.

    Returns the same shape as find_mixed_equilibrium_2x2, or None.
    """
    A, B = matrix.payoffs
    m, n = A.shape
    if m > max_actions or n > max_actions:
        return None
    for k in range(2, min(m, n) + 1):
        for rows in itertools.combinations(range(m), k):
            for cols in itertools.combinations(range(n), k):
                q = _indifference_mix(A[np.ix_(rows, cols)])
                p = _indifference_mix(B[np.ix_(rows, cols)].T)
                if q is None or p is None:
                    continue
                (q_sub, v), (p_sub, w) = q, p
                if (q_sub < -tol).any() or (p_sub < -tol).any():
                    continue
                q_full = np.zeros(n)
                q_full[list(cols)] = np.clip(q_sub, 0.0, None)
                p_full = np.zeros(m)
                p_full[list(rows)] = np.clip(p_sub, 0.0, None)
                if (A @ q_full > v + 1e-7).any() or (p_full @ B > w + 1e-7).any():
                    continue
                pid0, pid1 = matrix.player_ids
                return {
                    "p1_mix": list(p_full),
                    "p2_mix": list(q_full),
                    "payoffs": {pid0: float(p_full @ A @ q_full), pid1: float(p_full @ B @ q_full)},
                }
    return None


_REPEATED_TYPES = {
    GameType.REPEATED_PRISONERS_DILEMMA,
    GameType.GRIM_TRIGGER,
    GameType.TIT_FOR_TAT,
    GameType.FORGIVING_TIT_FOR_TAT,
}


def _pd_roles(matrix: PayoffMatrix) -> Optional[Tuple[int, int, float, float, float, float]]:
    """
    For a symmetric 2x2 Prisoner's Dilemma return (cooperate idx, defect idx, T, R, P, S),
    else None. "Cooperate" is the action whose mutual outcome pays more.
    """
    if matrix.shape != (2, 2):
        return None
    u1, u2 = matrix.payoffs
    if not all(abs(u1[i, j] - u2[j, i]) < 1e-9 for i in range(2) for j in range(2)):
        return None
    if abs(u1[0, 0] - u1[1, 1]) < 1e-12:
        return None
    c = 0 if u1[0, 0] > u1[1, 1] else 1
    d = 1 - c
    R, P, T, S = float(u1[c, c]), float(u1[d, d]), float(u1[d, c]), float(u1[c, d])
    if not (T > R > P > S):
        return None
    return c, d, T, R, P, S


def _discount_text(x: float) -> str:
    """A discount factor below 1 is never rounded up to 1."""
    return f"{x:.2f}" if x < 0.995 else f"{x:.4f}" if x < 0.99995 else "just under 1"


def repeated_cooperation_equilibrium(
    matrix: PayoffMatrix, game_type: GameType
) -> Optional[EquilibriumResult]:
    """
    Folk-theorem equilibrium for an indefinitely repeated Prisoner's Dilemma.

    Grim trigger sustains mutual cooperation when the discount factor (how much a player
    values the next round relative to this one) is at least (T-R)/(T-P). Tit-for-tat needs
    Axelrod's condition delta >= max((T-R)/(T-P), (T-R)/(R-S)). A discount factor is below 1,
    so tit-for-tat sustains nothing when that comes to 1 or more, and the result is None.
    """
    roles = _pd_roles(matrix)
    if roles is None:
        return None
    c, d, T, R, P, S = roles
    grim = (T - R) / (T - P)
    if game_type in (GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT):
        threshold = max(grim, (T - R) / (R - S))
        rule = "tit-for-tat (start cooperating, then copy the other player's last move)"
    else:
        threshold = grim
        rule = "grim trigger (cooperate until the other side defects, then stop for good)"
    if threshold >= 1 - 1e-9:
        return None
    pid0, pid1 = matrix.player_ids
    coop = {pid0: matrix.get_action_name(pid0, c), pid1: matrix.get_action_name(pid1, c)}
    defect_name = matrix.get_action_name(pid0, d)
    return EquilibriumResult(
        equilibrium_type="repeated_game",
        strategies=coop,
        payoffs=matrix.get_payoff({pid0: c, pid1: c}),
        is_pure_strategy=True,
        is_pareto_optimal=True,
        stability_explanation=(
            f"In a single round '{defect_name}' dominates, but the game repeats. Under {rule}, "
            f"mutual '{coop[pid0]}' (each gets {R:g} per round instead of {P:g}) is an "
            f"equilibrium whenever each player values the next round at least "
            f"{format_share(threshold)} as much as the current one (discount factor >= "
            f"{_discount_text(threshold)}): "
            f"the one-time gain from defecting ({T:g} - {R:g}) is smaller than the future "
            f"rounds of {R:g} it would cost. Below that threshold only the one-round outcome "
            f"('{defect_name}' by both) is stable."
        ),
    )


_COUNT = (
    r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|fifty"
    r"|(?:a|one)\s+hundred)"
)
_ROUNDS = r"(?:rounds|periods|repetitions|iterations)"
# "exactly 5 rounds", "a 10-round game", "repeated 8 times", "for the next 3 years"
_FIXED_LENGTH = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"(?<!at least )(?<!more than )(?<!last )(?<!past )(?<!previous )(?<!first )(?<!every )(?<!after )"
        rf"\b{_COUNT}\s+(?:more\s+|identical\s+|consecutive\s+)?{_ROUNDS}\b(?!\s+(?:ago|already|so\s+far|earlier))",
        rf"\bends?\s+after\s+{_COUNT}\s+{_ROUNDS}\b",
        rf"\b{_COUNT}-(?:round|period|stage)\b",
        rf"\b(?:exactly|only|play|played|repeat|repeated|meet)\s+(?:(?:it|this|the\s+game)\s+)?{_COUNT}\s+times\b"
        r"(?!\s+(?:a|an|per|each|every|already|so\s+far|before)\b)",
        rf"\b(?:exactly|(?:for|over|in)\s+the\s+next)\s+{_COUNT}\s+(?:days|weeks|months|quarters|seasons|years)\b",
        r"\b(?:known|fixed|agreed)\s+(?:number\s+of\s+rounds|last\s+round|final\s+round)\b",
    )
]
_OPEN_END = re.compile(
    r"\bindefinite(?:ly)?\b|\binfinite(?:ly)?\b|\bforever\b|\bopen[- ]ended\b"
    r"|\b(?:no|without\s+an?|unknown|uncertain)\s+(?:fixed\s+|known\s+|set\s+|clear\s+)?(?:end|last\s+round|number)\b"
    r"|\b(?:no\s+one|nobody|neither(?:\s+\w+){0,3})\s+knows\s+(?:when|how|which)\b"
    r"|\b(?:not|never|don't|doesn't)\s+know(?:n|ing)?\s+(?:when|how|which)\b",
    re.IGNORECASE,
)


def stated_game_length(text: str) -> Optional[str]:
    """The words that fix how long a repeated game lasts ("exactly 5 rounds"), or None."""
    if _OPEN_END.search(text):
        return None
    for pattern in _FIXED_LENGTH:
        match = pattern.search(text)
        if match:
            return " ".join(match.group(0).split())
    return None


def repeated_play(
    matrix: PayoffMatrix, game_type: GameType, scenario: str
) -> Tuple[Optional[EquilibriumResult], str]:
    """
    The cooperative equilibrium that repetition adds (None when nothing sustains it), and a note
    that tells the user how the repetition was treated.
    """
    roles = _pd_roles(matrix)
    if roles is None:
        return None, (
            "These payoffs do not form a symmetric prisoner's dilemma, so no condition for lasting "
            "cooperation was calculated. The result is the one for a single round."
        )
    c, d, T, R, P, S = roles
    cooperate, defect = (matrix.get_action_name(matrix.player_ids[0], x) for x in (c, d))
    length = stated_game_length(scenario)
    if length:
        return None, (
            f"The text fixes how long the game lasts ('{length}'). Nobody has a reason to choose "
            f"'{cooperate}' in a known last round, and the same then holds for every round before it, "
            "so the result for a single round is the stable one in every round."
        )
    repeated = repeated_cooperation_equilibrium(matrix, game_type)
    if repeated is None:
        return None, (
            f"With these numbers tit-for-tat cannot keep '{cooperate}' stable, however much the future "
            f"counts: a one-time '{defect}' gains {T - R:g} and the answer to it costs only {R - S:g}. "
            f"Refusing '{cooperate}' for good after one '{defect}' can keep it stable when each player "
            f"values the next round at least {format_share((T - R) / (T - P))} as much as the current one."
        )
    note = "Cooperation can last only when the game has no known last round."
    if game_type == GameType.FORGIVING_TIT_FOR_TAT:
        note += " Forgiving tit-for-tat is approximated by the condition for plain tit-for-tat."
    return repeated, note


def _dominance_note(matrix: PayoffMatrix, actions: Tuple[int, int], names: List[str]) -> str:
    """
    Why the pair of dominant choices is stable. A choice that is never worse but sometimes only
    equal is weakly dominant, and a player whose choice changes nothing has no dominant strategy.
    """
    if all(is_strictly_dominant(matrix, k, a) for k, a in enumerate(actions)):
        return "Both players play a dominant strategy."
    parts = []
    for k, name in enumerate(names):
        if is_indifferent(matrix, k):
            what = f"{verb_for(name, 'gets')} the same payoff from every choice"
        elif is_strictly_dominant(matrix, k, actions[k]):
            what = f"{verb_for(name, 'has')} a dominant strategy"
        else:
            what = f"{verb_for(name, 'has')} a weakly dominant strategy (never worse, sometimes only equal)"
        parts.append(f"{subject(name)} {what}")
    text = ", and ".join(parts)
    return f"{text[0].upper()}{text[1:]}. No player can improve by unilateral deviation."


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
        warnings: List[str] = []
        try:
            matrix = PayoffMatrix.from_game_context(context)
        except ValueError as e:
            # Never substitute textbook payoffs: an answer built on numbers the user didn't give
            # would be marked exact and verified. The AI fallback (labelled as an estimate) answers.
            return SolverResult(success=False, solver_name=self.name, error_message=str(e))
        names = [p.label or p.id for p in context.players]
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
                stability_explanation=_dominance_note(matrix, (d1, d2), names),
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

        # 3) Mixed (2x2): the only equilibrium when there is no pure one; with two pure
        # equilibria (coordination, chicken, stag hunt) the third, mixed one is listed after them
        if matrix.shape == (2, 2) and len(equilibria) != 1:
            mixed = find_mixed_equilibrium_2x2(matrix)
            if mixed is not None and all(0 < x < 1 for x in mixed["p1_mix"] + mixed["p2_mix"]):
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
                    mixed_strategy={
                        pid: dict(zip(matrix.action_names[pid], mixed[key]))
                        for pid, key in zip(matrix.player_ids, ("p1_mix", "p2_mix"))
                    },
                )
                equilibria.append(eq)

        # 4) Larger games with no pure equilibrium: every finite game has a mixed one
        if not equilibria and matrix.shape != (2, 2):
            mixed = find_mixed_equilibrium_support_enum(matrix)
            if mixed is not None:
                equilibria.append(EquilibriumResult(
                    equilibrium_type="nash",
                    strategies={
                        pid: "mix(" + ", ".join(f"{x:.2f}" for x in mixed[key]) + ")"
                        for pid, key in zip(matrix.player_ids, ("p1_mix", "p2_mix"))
                    },
                    payoffs=mixed["payoffs"],
                    is_pure_strategy=False,
                    is_pareto_optimal=None,
                    stability_explanation=(
                        "Mixed strategy Nash equilibrium (no pure-strategy equilibrium exists): "
                        "each player's mix leaves the other indifferent among the actions they use."
                    ),
                    mixed_strategy={
                        pid: dict(zip(matrix.action_names[pid], mixed[key]))
                        for pid, key in zip(matrix.player_ids, ("p1_mix", "p2_mix"))
                    },
                ))

        if game_type in _REPEATED_TYPES:
            repeated, note = repeated_play(matrix, game_type, context.raw_scenario or "")
            warnings.append(note)
            if repeated is not None:
                equilibria.insert(0, repeated)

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
