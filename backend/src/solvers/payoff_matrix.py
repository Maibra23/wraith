"""
Payoff matrix representation and utilities for 2-player matrix games.

Provides PayoffMatrix class, standard game matrices, and utility functions
for dominant strategy and Pareto optimality.
"""

from typing import Dict, List, Optional

import numpy as np

from backend.src.models.game import GameContext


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
        for po in context.payoffs:
            player_idx = 0 if po.player == pids[0] else 1 if po.player == pids[1] else None
            if player_idx is None:
                continue
            outcome = (po.outcome or "").strip()
            i, j = None, None

            # Method 1: Index format "i_j"
            if "_" in outcome:
                parts = outcome.split("_", 1)
                try:
                    i = int(parts[0].strip())
                    j = int(parts[1].strip())
                except ValueError:
                    pass

            # Method 2: Comma-separated "action_p1, action_p2" format
            if i is None or j is None:
                if "," in outcome:
                    parts = [p.strip().lower() for p in outcome.split(",", 1)]
                    if len(parts) == 2:
                        p1_part, p2_part = parts
                        for ii, a0 in enumerate(actions_0):
                            if a0.lower() == p1_part or a0.lower() in p1_part:
                                for jj, a1 in enumerate(actions_1):
                                    if a1.lower() == p2_part or a1.lower() in p2_part:
                                        i, j = ii, jj
                                        break
                                if i is not None:
                                    break

            # Method 3: Both action names present (case-insensitive, for non-ambiguous actions)
            if i is None or j is None:
                outcome_lower = outcome.lower()
                for ii, a0 in enumerate(actions_0):
                    for jj, a1 in enumerate(actions_1):
                        if a0.lower() in outcome_lower and a1.lower() in outcome_lower:
                            i, j = ii, jj
                            break
                    if i is not None:
                        break

            # Method 4: Fuzzy — match individual words from action names
            if i is None or j is None:
                outcome_lower = outcome.lower()
                best_i, best_j, best_score = None, None, 0
                for ii, a0 in enumerate(actions_0):
                    for jj, a1 in enumerate(actions_1):
                        score = 0
                        for word in a0.lower().split():
                            if len(word) > 2 and word in outcome_lower:
                                score += 1
                        for word in a1.lower().split():
                            if len(word) > 2 and word in outcome_lower:
                                score += 1
                        if score > best_score:
                            best_i, best_j, best_score = ii, jj, score
                if best_score >= 2:
                    i, j = best_i, best_j

            if i is not None and j is not None and 0 <= i < n0 and 0 <= j < n1:
                payoffs[player_idx][i, j] = po.value
        if np.any(np.isnan(payoffs[0])) or np.any(np.isnan(payoffs[1])):
            raise ValueError(
                "Cannot build PayoffMatrix: payoffs incomplete or outcome format not recognized. "
                "Use outcome 'i_j' for indices or include action names in outcome."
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
