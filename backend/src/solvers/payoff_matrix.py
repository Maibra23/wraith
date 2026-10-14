"""
Payoff matrix representation and utilities for 2-player matrix games.

Provides PayoffMatrix class, standard game matrices, and utility functions
for dominant strategy and Pareto optimality.
"""

import logging
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.src.models.game import GameContext
from backend.src.utils.warning_collector import emit_warning

logger = logging.getLogger(__name__)


class PayoffMatrix:
    """
    Two-player payoff matrix.

    payoffs[0] is player_0's payoff matrix (shape n1 x n2).
    payoffs[1] is player_1's payoff matrix (shape n1 x n2).
    payoffs[k][i, j] = payoff to player k when player_0 plays i, player_1 plays j.
    """

    def __init__(
        self,
        player_ids: List[str],
        action_names: Dict[str, List[str]],
        payoffs: List[np.ndarray],
    ) -> None:
        if len(player_ids) != 2:
            raise ValueError("PayoffMatrix supports exactly 2 players")
        if len(payoffs) != 2:
            raise ValueError("payoffs must contain exactly 2 arrays")
        n0 = len(action_names.get(player_ids[0], []))
        n1 = len(action_names.get(player_ids[1], []))
        if n0 == 0 or n1 == 0:
            raise ValueError("Each player must have at least one action")
        if payoffs[0].shape != (n0, n1) or payoffs[1].shape != (n0, n1):
            raise ValueError(
                f"Payoff arrays must have shape ({n0}, {n1}), "
                f"got {payoffs[0].shape} and {payoffs[1].shape}"
            )
        self.player_ids = list(player_ids)
        self.action_names = dict(action_names)
        self.payoffs = [np.asarray(p, dtype=float) for p in payoffs]

    @property
    def shape(self) -> tuple:
        return self.payoffs[0].shape

    def get_payoff(self, action_profile: Dict[str, int]) -> Dict[str, float]:
        i = action_profile.get(self.player_ids[0])
        j = action_profile.get(self.player_ids[1])
        if i is None or j is None:
            raise KeyError(
                f"action_profile must contain indices for {self.player_ids[0]} and {self.player_ids[1]}"
            )
        n0, n1 = self.shape
        if not (0 <= i < n0 and 0 <= j < n1):
            raise IndexError(f"Action indices ({i}, {j}) out of range for shape {self.shape}")
        return {
            self.player_ids[0]: float(self.payoffs[0][i, j]),
            self.player_ids[1]: float(self.payoffs[1][i, j]),
        }

    def get_action_name(self, player_id: str, action_idx: int) -> str:
        names = self.action_names.get(player_id, [])
        if action_idx < 0 or action_idx >= len(names):
            raise IndexError(
                f"Action index {action_idx} out of range for player {player_id} (0..{len(names)-1})"
            )
        return names[action_idx]

    @classmethod
    def from_explicit(
        cls,
        p1_actions: List[str],
        p2_actions: List[str],
        p1_payoffs: List[List[float]],
        p2_payoffs: List[List[float]],
        player_1_id: str = "player_1",
        player_2_id: str = "player_2",
    ) -> "PayoffMatrix":
        a1 = np.asarray(p1_payoffs, dtype=float)
        a2 = np.asarray(p2_payoffs, dtype=float)
        if a1.shape != a2.shape:
            raise ValueError(f"Payoff shapes must match: {a1.shape} vs {a2.shape}")
        if len(p1_actions) != a1.shape[0] or len(p2_actions) != a1.shape[1]:
            raise ValueError(
                f"Action list lengths must match payoff dimensions: "
                f"p1_actions={len(p1_actions)}, p2_actions={len(p2_actions)}, shape={a1.shape}"
            )
        player_ids = [player_1_id, player_2_id]
        action_names = {player_1_id: list(p1_actions), player_2_id: list(p2_actions)}
        return cls(player_ids=player_ids, action_names=action_names, payoffs=[a1, a2])

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize text for comparison: lowercase, strip noise words, collapse whitespace."""
        text = text.lower().strip()
        # Remove common LLM noise words that don't affect action matching
        noise = [
            r"\bboth\b", r"\bchoose\b", r"\bplayer\s*\d*\b", r"\bplays?\b",
            r"\bselects?\b", r"\bpicks?\b", r"\bopt(?:s|ed)?\s+for\b",
            r"\bwhen\b", r"\bthey\b", r"\bthe\b", r"\ba\b", r"\ban\b",
            r"\bto\b", r"\bwith\b",
        ]
        for pattern in noise:
            text = re.sub(pattern, " ", text)
        return " ".join(text.split())

    @classmethod
    def _outcome_to_indices(
        cls,
        outcome: str,
        actions_0: List[str],
        actions_1: List[str],
        n0: int,
        n1: int,
    ) -> Optional[Tuple[int, int]]:
        """Parse outcome string to (i, j) indices. Returns None if unrecognized.

        Uses a cascade of increasingly flexible strategies:
        1. Numeric index format "i_j"
        2. Separator-based splitting with flexible action matching
        3. Substring matching (both action names present)
        4. Fuzzy word matching
        5. Sequence similarity (difflib) matching
        6. "Both X" pattern for symmetric actions
        """
        outcome = " ".join((outcome or "").strip().split())
        if not outcome:
            return None

        # --- Method 1: Index format "i_j" (e.g. "0_1", " 0 _ 1 ") ---
        idx_match = re.match(r"^\s*(\d+)\s*[_\-]\s*(\d+)\s*$", outcome)
        if idx_match:
            i, j = int(idx_match.group(1)), int(idx_match.group(2))
            if 0 <= i < n0 and 0 <= j < n1:
                return (i, j)

        # Precompute normalized action names for matching
        norm_actions_0 = [cls._normalize(a) for a in actions_0]
        norm_actions_1 = [cls._normalize(a) for a in actions_1]

        def match_action(part: str, actions_raw: List[str], actions_norm: List[str]) -> Optional[int]:
            """Match a text fragment to an action, using multiple strategies."""
            part_norm = cls._normalize(part)
            if not part_norm:
                return None
            # Exact normalized match
            for idx, an in enumerate(actions_norm):
                if an == part_norm:
                    return idx
            # Substring containment (either direction)
            for idx, an in enumerate(actions_norm):
                if an in part_norm or part_norm in an:
                    return idx
            # Sequence similarity
            best_idx, best_ratio = None, 0.0
            for idx, an in enumerate(actions_norm):
                ratio = SequenceMatcher(None, part_norm, an).ratio()
                if ratio > best_ratio:
                    best_idx, best_ratio = idx, ratio
            if best_ratio >= 0.6:
                return best_idx
            return None

        # --- Method 2: Separator-based splitting ---
        separators = [",", " and ", " / ", " | ", ";", " vs ", " vs. ", " - "]
        for sep in separators:
            if sep in outcome.lower():
                # Split on separator (case-insensitive for word separators)
                if len(sep.strip()) > 0 and sep.strip().isalpha():
                    idx = outcome.lower().find(sep.lower())
                    parts = [outcome[:idx], outcome[idx + len(sep):]]
                else:
                    parts = outcome.split(sep, 1)
                parts = [p.strip() for p in parts]
                if len(parts) == 2 and parts[0] and parts[1]:
                    # Try forward order: p0_action, p1_action
                    i0 = match_action(parts[0], actions_0, norm_actions_0)
                    j0 = match_action(parts[1], actions_1, norm_actions_1)
                    if i0 is not None and j0 is not None:
                        return (i0, j0)
                    # Try reversed order
                    i0 = match_action(parts[1], actions_0, norm_actions_0)
                    j0 = match_action(parts[0], actions_1, norm_actions_1)
                    if i0 is not None and j0 is not None:
                        return (i0, j0)

        # --- Method 3: Both action names present as substrings ---
        outcome_lower = outcome.lower()
        outcome_norm = cls._normalize(outcome)
        for ii, a0 in enumerate(actions_0):
            for jj, a1 in enumerate(actions_1):
                a0l = a0.lower()
                a1l = a1.lower()
                if a0l in outcome_lower and a1l in outcome_lower:
                    return (ii, jj)
                # Also try normalized
                if norm_actions_0[ii] in outcome_norm and norm_actions_1[jj] in outcome_norm:
                    return (ii, jj)

        # --- Method 4: "Both X" pattern (symmetric games) ---
        both_match = re.match(r"(?:both|mutual|each)\s+(.+)", outcome_lower)
        if both_match:
            action_text = both_match.group(1).strip()
            i0 = match_action(action_text, actions_0, norm_actions_0)
            j0 = match_action(action_text, actions_1, norm_actions_1)
            if i0 is not None and j0 is not None:
                return (i0, j0)

        # --- Method 5: Fuzzy word matching (word-boundary aware) ---
        best_i, best_j, best_score = None, None, 0
        for ii, a0 in enumerate(actions_0):
            for jj, a1 in enumerate(actions_1):
                score = 0
                for word in a0.lower().split():
                    if len(word) > 2 and re.search(r'\b' + re.escape(word) + r'\b', outcome_lower):
                        score += 1
                for word in a1.lower().split():
                    if len(word) > 2 and re.search(r'\b' + re.escape(word) + r'\b', outcome_lower):
                        score += 1
                if score > best_score:
                    best_i, best_j, best_score = ii, jj, score
        if best_score >= 2:
            return (best_i, best_j)

        # --- Method 6: Sequence similarity on full outcome ---
        best_i, best_j, best_ratio = None, None, 0.0
        for ii in range(n0):
            for jj in range(n1):
                # Build candidate strings in various formats
                candidates = [
                    f"{actions_0[ii]}, {actions_1[jj]}",
                    f"{actions_0[ii]} and {actions_1[jj]}",
                    f"{actions_1[jj]}, {actions_0[ii]}",
                ]
                for cand in candidates:
                    ratio = SequenceMatcher(None, outcome_lower, cand.lower()).ratio()
                    if ratio > best_ratio:
                        best_i, best_j, best_ratio = ii, jj, ratio
        if best_ratio >= 0.65:
            return (best_i, best_j)

        return None

    @classmethod
    def from_game_context(cls, context: GameContext) -> "PayoffMatrix":
        if len(context.players) != 2:
            raise ValueError("from_game_context requires exactly 2 players")
        pids = [context.players[0].id, context.players[1].id]
        actions_0 = context.actions.get(pids[0], [])
        actions_1 = context.actions.get(pids[1], [])
        if not actions_0 or not actions_1:
            raise ValueError("Both players must have at least one action")
        n0, n1 = len(actions_0), len(actions_1)
        action_names = {pids[0]: actions_0, pids[1]: actions_1}
        payoffs = [np.full((n0, n1), np.nan), np.full((n0, n1), np.nan)]
        unmatched_outcomes: List[str] = []

        for po in context.payoffs:
            player_idx = 0 if po.player == pids[0] else 1 if po.player == pids[1] else None
            if player_idx is None:
                msg = f"Payoff for unknown player '{po.player}' dropped (known: {pids})"
                logger.warning("PayoffMatrix: %s", msg)
                emit_warning(msg, stage="solving")
                continue
            result = cls._outcome_to_indices(
                po.outcome, actions_0, actions_1, n0, n1
            )
            if result is not None:
                i, j = result
                payoffs[player_idx][i, j] = po.value
            else:
                unmatched_outcomes.append(po.outcome)

        if unmatched_outcomes:
            msg = f"{len(unmatched_outcomes)} outcome(s) could not be matched to action indices: {unmatched_outcomes[:5]}"
            logger.warning("PayoffMatrix: %s", msg)
            emit_warning(msg, stage="solving")

        # --- Partial recovery: fill missing cells ---
        missing_0 = np.isnan(payoffs[0])
        missing_1 = np.isnan(payoffs[1])
        total_cells = n0 * n1
        filled_0 = total_cells - int(np.sum(missing_0))
        filled_1 = total_cells - int(np.sum(missing_1))

        if np.any(missing_0) or np.any(missing_1):
            # Strategy A: If we have one player's payoffs complete but other is missing,
            # and the game looks symmetric, mirror the payoffs.
            if filled_0 == total_cells and filled_1 == 0 and n0 == n1:
                payoffs[1] = payoffs[0].T
                logger.info("PayoffMatrix: mirrored player_0 payoffs to player_1 (symmetric assumption)")
            elif filled_1 == total_cells and filled_0 == 0 and n0 == n1:
                payoffs[0] = payoffs[1].T
                logger.info("PayoffMatrix: mirrored player_1 payoffs to player_0 (symmetric assumption)")

            # Strategy B: Fill remaining NaN cells with 0.0 if we have at least 50% coverage
            missing_0 = np.isnan(payoffs[0])
            missing_1 = np.isnan(payoffs[1])
            filled_0 = total_cells - int(np.sum(missing_0))
            filled_1 = total_cells - int(np.sum(missing_1))
            coverage = (filled_0 + filled_1) / (2 * total_cells) if total_cells > 0 else 0

            if coverage >= 0.75:
                if np.any(missing_0):
                    n_missing = int(np.sum(missing_0))
                    payoffs[0] = np.nan_to_num(payoffs[0], nan=0.0)
                    msg = f"Filled {n_missing} missing {pids[0]} payoff cells with 0.0"
                    logger.warning("PayoffMatrix: %s", msg)
                    emit_warning(msg, stage="solving")
                if np.any(missing_1):
                    n_missing = int(np.sum(missing_1))
                    payoffs[1] = np.nan_to_num(payoffs[1], nan=0.0)
                    msg = f"Filled {n_missing} missing {pids[1]} payoff cells with 0.0"
                    logger.warning("PayoffMatrix: %s", msg)
                    emit_warning(msg, stage="solving")
            else:
                # Build diagnostic message
                diag_parts = [
                    f"Matrix requires {total_cells} cells per player "
                    f"({n0} actions x {n1} actions) but only "
                    f"{filled_0}/{total_cells} filled for {pids[0]}, "
                    f"{filled_1}/{total_cells} for {pids[1]}."
                ]
                if unmatched_outcomes:
                    diag_parts.append(
                        f"Unmatched outcomes: {unmatched_outcomes[:3]}"
                    )
                diag_parts.append(
                    f"Actions: {pids[0]}={actions_0}, {pids[1]}={actions_1}. "
                    "Outcomes must reference action names (e.g. 'Action1, Action2') "
                    "or use index format 'i_j'."
                )
                raise ValueError(
                    "Cannot build PayoffMatrix: payoffs incomplete. " + " ".join(diag_parts)
                )

        return cls(player_ids=pids, action_names=action_names, payoffs=payoffs)


PD_MATRIX = PayoffMatrix.from_explicit(
    ["Cooperate", "Defect"],
    ["Cooperate", "Defect"],
    [[3, 0], [5, 1]],
    [[3, 5], [0, 1]],
)

COORDINATION_MATRIX = PayoffMatrix.from_explicit(
    ["A", "B"],
    ["A", "B"],
    [[2, 0], [0, 2]],
    [[2, 0], [0, 2]],
)

CHICKEN_MATRIX = PayoffMatrix.from_explicit(
    ["Swerve", "Stay"],
    ["Swerve", "Stay"],
    [[0, -1], [1, -10]],
    [[0, 1], [-1, -10]],
)

BOS_MATRIX = PayoffMatrix.from_explicit(
    ["Opera", "Football"],
    ["Opera", "Football"],
    [[2, 0], [0, 1]],
    [[1, 0], [0, 2]],
)

MATCHING_PENNIES_MATRIX = PayoffMatrix.from_explicit(
    ["Heads", "Tails"],
    ["Heads", "Tails"],
    [[1, -1], [-1, 1]],
    [[-1, 1], [1, -1]],
)

STAG_HUNT_MATRIX = PayoffMatrix.from_explicit(
    ["Stag", "Hare"],
    ["Stag", "Hare"],
    [[4, 0], [3, 3]],
    [[4, 3], [0, 3]],
)

DEADLOCK_MATRIX = PayoffMatrix.from_explicit(
    ["Cooperate", "Defect"],
    ["Cooperate", "Defect"],
    [[1, 0], [3, 2]],
    [[1, 3], [0, 2]],
)

HARMONY_MATRIX = PayoffMatrix.from_explicit(
    ["Cooperate", "Defect"],
    ["Cooperate", "Defect"],
    [[4, 3], [2, 1]],
    [[4, 2], [3, 1]],
)

# Map GameType values to canonical (payoff_p1, payoff_p2) arrays for fallback.
# Action names will be taken from the GameContext if available.
CANONICAL_PAYOFFS: Dict[str, Tuple[List[List[float]], List[List[float]]]] = {
    "prisoners_dilemma": ([[3, 0], [5, 1]], [[3, 5], [0, 1]]),
    "chicken": ([[0, -1], [1, -10]], [[0, 1], [-1, -10]]),
    "stag_hunt": ([[4, 0], [3, 3]], [[4, 3], [0, 3]]),
    "battle_of_sexes": ([[2, 0], [0, 1]], [[1, 0], [0, 2]]),
    "matching_pennies": ([[1, -1], [-1, 1]], [[-1, 1], [1, -1]]),
    "coordination": ([[2, 0], [0, 2]], [[2, 0], [0, 2]]),
    "deadlock": ([[1, 0], [3, 2]], [[1, 3], [0, 2]]),
    "harmony": ([[4, 3], [2, 1]], [[4, 2], [3, 1]]),
    # Fallback for repeated / multiplayer types (analyzed as stage game)
    "repeated_prisoners_dilemma": ([[3, 0], [5, 1]], [[3, 5], [0, 1]]),
    "grim_trigger": ([[3, 0], [5, 1]], [[3, 5], [0, 1]]),
    "tit_for_tat": ([[3, 0], [5, 1]], [[3, 5], [0, 1]]),
    "forgiving_tit_for_tat": ([[3, 0], [5, 1]], [[3, 5], [0, 1]]),
    "public_goods": ([[2, 0], [3, 1]], [[2, 3], [0, 1]]),  # Contribute / Free-ride
    "volunteer_dilemma": ([[0, 1], [1, 1]], [[0, 1], [1, 1]]),  # Volunteer / Wait
    "tragedy_of_commons": ([[2, 0], [3, 1]], [[2, 3], [0, 1]]),  # Restrain / Overuse
}


def build_canonical_matrix(
    game_type_value: str,
    context: "GameContext",
) -> Optional["PayoffMatrix"]:
    """Build a PayoffMatrix using canonical payoffs for a known game type.

    Uses the action names from *context* (so the equilibrium references the
    user's actual labels) but substitutes standard textbook payoffs.
    Returns None if the game type has no canonical payoffs or context has
    wrong player count / action count.
    """
    canonical = CANONICAL_PAYOFFS.get(game_type_value)
    if canonical is None:
        return None
    p1_payoffs, p2_payoffs = canonical
    n_rows = len(p1_payoffs)
    n_cols = len(p1_payoffs[0]) if p1_payoffs else 0
    if len(context.players) != 2:
        return None
    pid0 = context.players[0].id
    pid1 = context.players[1].id
    actions_0 = context.actions.get(pid0, [])
    actions_1 = context.actions.get(pid1, [])
    # If the context has exactly the right number of actions, use them.
    # Otherwise, generate default names.
    if len(actions_0) != n_rows:
        actions_0 = [f"Action {i+1}" for i in range(n_rows)]
    if len(actions_1) != n_cols:
        actions_1 = [f"Action {i+1}" for i in range(n_cols)]
    try:
        return PayoffMatrix.from_explicit(
            actions_0, actions_1, p1_payoffs, p2_payoffs,
            player_1_id=pid0, player_2_id=pid1,
        )
    except ValueError:
        return None


def find_dominant_strategy(matrix: PayoffMatrix, player_idx: int) -> Optional[int]:
    if player_idx not in (0, 1):
        raise ValueError("player_idx must be 0 or 1")
    n0, n1 = matrix.shape
    payoffs = matrix.payoffs[player_idx]
    num_actions = n0 if player_idx == 0 else n1
    for k in range(num_actions):
        dominant = True
        if player_idx == 0:
            for j in range(n1):
                if payoffs[k, j] < np.max(payoffs[:, j]):
                    dominant = False
                    break
        else:
            for i in range(n0):
                if payoffs[i, k] < np.max(payoffs[i, :]):
                    dominant = False
                    break
        if dominant:
            return k
    return None


def _action_profile_payoffs(matrix: PayoffMatrix, action_profile: Dict[str, int]) -> List[float]:
    p = matrix.get_payoff(action_profile)
    return [p[matrix.player_ids[0]], p[matrix.player_ids[1]]]


def is_pareto_optimal(matrix: PayoffMatrix, action_profile: Dict[str, int]) -> bool:
    u = _action_profile_payoffs(matrix, action_profile)
    n0, n1 = matrix.shape
    for i in range(n0):
        for j in range(n1):
            profile = {matrix.player_ids[0]: i, matrix.player_ids[1]: j}
            v = _action_profile_payoffs(matrix, profile)
            if v == u:
                continue
            if v[0] >= u[0] and v[1] >= u[1] and (v[0] > u[0] or v[1] > u[1]):
                return False
    return True
