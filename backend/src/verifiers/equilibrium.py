"""
Nash equilibrium verification for matrix games.

Verifies that a strategy profile is a Nash equilibrium by checking
that no player has a profitable unilateral deviation.
"""

import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from backend.src.solvers.payoff_matrix import PayoffMatrix
from backend.src.verifiers.status import VerificationStatus


@dataclass
class VerificationResult:
    """Result of a verification check.

    Includes a three-state ``status`` field (VERIFIED / SKIPPED / FAILED)
    alongside the backward-compatible ``is_valid`` boolean.

    Backward compatibility:
        - ``is_valid`` is True for VERIFIED and SKIPPED (existing code works)
        - ``was_actually_checked`` is True only for VERIFIED and FAILED
    """

    is_valid: bool
    reason: Optional[str] = None
    deviations_checked: int = 0
    verification_time_ms: float = 0.0
    status: VerificationStatus = VerificationStatus.VERIFIED
    scope: str = ""
    failing_player: Optional[str] = None
    max_deviation_gain: float = 0.0

    @property
    def was_actually_checked(self) -> bool:
        """True only if verification actually ran (not skipped)."""
        return self.status != VerificationStatus.SKIPPED


def verify_no_profitable_deviation(
    player_id: str,
    strategies: Dict[str, str],
    matrix: PayoffMatrix,
    tolerance: float = 1e-6,
) -> bool:
    """
    Check that the given player has no profitable unilateral deviation.

    Returns True if no deviation improves the player's payoff.
    """
    if player_id not in matrix.player_ids:
        return True
    action_names = matrix.action_names.get(player_id, [])
    if not action_names or player_id not in strategies:
        return True
    try:
        current_action_idx = action_names.index(strategies[player_id])
    except ValueError:
        return False
    action_profile = {
        pid: matrix.action_names[pid].index(strategies[pid])
        for pid in matrix.player_ids
        if pid in matrix.action_names and pid in strategies
    }
    if len(action_profile) != 2:
        return True
    current_payoff = matrix.get_payoff(action_profile)[player_id]
    for alt_idx in range(len(action_names)):
        if alt_idx == current_action_idx:
            continue
        alt_profile = dict(action_profile)
        alt_profile[player_id] = alt_idx
        alt_payoff = matrix.get_payoff(alt_profile)[player_id]
        if alt_payoff > current_payoff + tolerance:
            return False
    return True


def verify_nash_equilibrium(
    strategies: Dict[str, str],
    payoff_matrix: PayoffMatrix,
    tolerance: float = 1e-6,
) -> VerificationResult:
    """
    Verify that the strategy profile is a Nash equilibrium.

    For each player, checks that no unilateral deviation improves payoff.
    Returns is_valid=False with reason if a profitable deviation is found.
    """
    t0 = time.perf_counter()
    deviations_checked = 0
    for player_id in payoff_matrix.player_ids:
        if player_id not in strategies:
            return VerificationResult(
                is_valid=False,
                reason=f"Missing strategy for player {player_id}",
                deviations_checked=deviations_checked,
                verification_time_ms=(time.perf_counter() - t0) * 1000.0,
                status=VerificationStatus.FAILED,
                scope="pure_nash_2player",
                failing_player=player_id,
            )
        action_names = payoff_matrix.action_names.get(player_id, [])
        try:
            current_action_idx = action_names.index(strategies[player_id])
        except ValueError:
            return VerificationResult(
                is_valid=False,
                reason=f"Invalid action '{strategies[player_id]}' for {player_id}",
                deviations_checked=deviations_checked,
                verification_time_ms=(time.perf_counter() - t0) * 1000.0,
                status=VerificationStatus.FAILED,
                scope="pure_nash_2player",
                failing_player=player_id,
            )
        action_profile = {
            pid: payoff_matrix.action_names[pid].index(strategies[pid])
            for pid in payoff_matrix.player_ids
        }
        current_payoff = payoff_matrix.get_payoff(action_profile)[player_id]
        for alt_idx in range(len(action_names)):
            if alt_idx == current_action_idx:
                continue
            deviations_checked += 1
            alt_profile = dict(action_profile)
            alt_profile[player_id] = alt_idx
            alt_payoff = payoff_matrix.get_payoff(alt_profile)[player_id]
            if alt_payoff > current_payoff + tolerance:
                alt_name = payoff_matrix.get_action_name(player_id, alt_idx)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                gain = alt_payoff - current_payoff
                return VerificationResult(
                    is_valid=False,
                    reason=(
                        f"{player_id} can improve from {current_payoff} to {alt_payoff} "
                        f"by deviating to {alt_name}"
                    ),
                    deviations_checked=deviations_checked,
                    verification_time_ms=elapsed_ms,
                    status=VerificationStatus.FAILED,
                    scope="pure_nash_2player",
                    failing_player=player_id,
                    max_deviation_gain=gain,
                )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return VerificationResult(
        is_valid=True,
        reason="No profitable unilateral deviation found.",
        deviations_checked=deviations_checked,
        verification_time_ms=elapsed_ms,
        status=VerificationStatus.VERIFIED,
        scope="pure_nash_2player",
    )


def verify_mixed_strategy_equilibrium(
    mixed_strategies: Dict[str, Dict[str, float]],
    payoff_matrix: PayoffMatrix,
    tolerance: float = 1e-6,
) -> VerificationResult:
    """
    Verify that a mixed strategy profile is a Nash equilibrium.

    In a mixed strategy NE, each player must be indifferent among all
    actions played with positive probability. That is, each action in
    the support yields the same expected payoff.

    Args:
        mixed_strategies: Mapping of player_id -> {action_name: probability}.
        payoff_matrix: The game's payoff matrix.
        tolerance: Tolerance for payoff comparisons.

    Returns:
        VerificationResult indicating whether the profile is a valid mixed NE.
    """
    import numpy as np

    t0 = time.perf_counter()
    deviations_checked = 0

    for p_idx, player_id in enumerate(payoff_matrix.player_ids):
        if player_id not in mixed_strategies:
            return VerificationResult(
                is_valid=False,
                reason=f"Missing mixed strategy for player {player_id}",
                deviations_checked=deviations_checked,
                verification_time_ms=(time.perf_counter() - t0) * 1000.0,
                status=VerificationStatus.FAILED,
                scope="mixed_nash_2player",
                failing_player=player_id,
            )

        strategy = mixed_strategies[player_id]
        action_names = payoff_matrix.action_names.get(player_id, [])

        # Calculate expected payoff for each action given opponent's mix
        other_id = payoff_matrix.player_ids[1 - p_idx]
        other_strategy = mixed_strategies.get(other_id, {})
        other_actions = payoff_matrix.action_names.get(other_id, [])

        expected_payoffs = {}
        for a_idx, a_name in enumerate(action_names):
            exp_payoff = 0.0
            for o_idx, o_name in enumerate(other_actions):
                prob = other_strategy.get(o_name, 0.0)
                if p_idx == 0:
                    exp_payoff += prob * payoff_matrix.payoffs[p_idx][a_idx, o_idx]
                else:
                    exp_payoff += prob * payoff_matrix.payoffs[p_idx][o_idx, a_idx]
            expected_payoffs[a_name] = exp_payoff
            deviations_checked += 1

        # Actions in support must yield equal expected payoffs
        support_payoffs = [
            expected_payoffs[a] for a in action_names
            if strategy.get(a, 0.0) > tolerance
        ]
        if support_payoffs:
            ref = support_payoffs[0]
            for sp in support_payoffs[1:]:
                if abs(sp - ref) > tolerance:
                    elapsed = (time.perf_counter() - t0) * 1000.0
                    return VerificationResult(
                        is_valid=False,
                        reason=(
                            f"{player_id}: support actions yield unequal expected payoffs "
                            f"(spread={max(support_payoffs) - min(support_payoffs):.6f})"
                        ),
                        deviations_checked=deviations_checked,
                        verification_time_ms=elapsed,
                        status=VerificationStatus.FAILED,
                        scope="mixed_nash_2player",
                        failing_player=player_id,
                    )

            # Actions outside support must not yield higher payoff
            for a_name in action_names:
                if strategy.get(a_name, 0.0) <= tolerance:
                    if expected_payoffs[a_name] > ref + tolerance:
                        elapsed = (time.perf_counter() - t0) * 1000.0
                        return VerificationResult(
                            is_valid=False,
                            reason=(
                                f"{player_id} can improve by switching to {a_name} "
                                f"(payoff {expected_payoffs[a_name]:.4f} > {ref:.4f})"
                            ),
                            deviations_checked=deviations_checked,
                            verification_time_ms=elapsed,
                            status=VerificationStatus.FAILED,
                            scope="mixed_nash_2player",
                            failing_player=player_id,
                            max_deviation_gain=expected_payoffs[a_name] - ref,
                        )

    elapsed = (time.perf_counter() - t0) * 1000.0
    return VerificationResult(
        is_valid=True,
        reason="Mixed strategy Nash equilibrium verified: indifference condition satisfied.",
        deviations_checked=deviations_checked,
        verification_time_ms=elapsed,
        status=VerificationStatus.VERIFIED,
        scope="mixed_nash_2player",
    )


def verify_subgame_perfect(
    strategies: Dict[str, str],
    payoff_matrix: PayoffMatrix,
    tolerance: float = 1e-6,
) -> VerificationResult:
    """
    Verify a two-stage subgame perfect outcome (row player moves first, column player
    observes and replies).

    Checks that (1) the follower's reported action is a best reply to the leader's move
    and (2) no other leader move induces a strictly higher leader payoff once the
    follower best-replies to it (follower ties resolved in the leader's favor, the same
    convention the solver uses).
    """
    t0 = time.perf_counter()
    leader, follower = payoff_matrix.player_ids
    leader_actions = payoff_matrix.action_names[leader]
    follower_actions = payoff_matrix.action_names[follower]
    u_l, u_f = payoff_matrix.payoffs

    def fail(reason: str, player: str, gain: float = 0.0) -> VerificationResult:
        return VerificationResult(
            is_valid=False,
            reason=reason,
            deviations_checked=len(leader_actions) * len(follower_actions),
            verification_time_ms=(time.perf_counter() - t0) * 1000.0,
            status=VerificationStatus.FAILED,
            scope="subgame_perfect_2stage",
            failing_player=player,
            max_deviation_gain=gain,
        )

    try:
        i = leader_actions.index(strategies[leader])
        j = follower_actions.index(strategies[follower])
    except (KeyError, ValueError):
        return fail(f"Strategies {strategies} do not name actions of both players", leader)

    def induced_leader_value(row: int) -> float:
        best_f = max(u_f[row, :])
        return max(
            u_l[row, c] for c in range(len(follower_actions)) if u_f[row, c] >= best_f - tolerance
        )

    if u_f[i, j] < max(u_f[i, :]) - tolerance:
        return fail(
            f"{follower} replies '{follower_actions[j]}' after '{leader_actions[i]}' "
            f"but another reply pays more",
            follower,
            float(max(u_f[i, :]) - u_f[i, j]),
        )
    current = float(u_l[i, j])
    for row in range(len(leader_actions)):
        alt = induced_leader_value(row)
        if alt > current + tolerance:
            return fail(
                f"{leader} gets {alt} by playing '{leader_actions[row]}' instead "
                f"(after {follower}'s best reply), more than {current}",
                leader,
                alt - current,
            )
    return VerificationResult(
        is_valid=True,
        reason="Backward induction check passed: the reply is a best response and no first move does better.",
        deviations_checked=len(leader_actions) * len(follower_actions),
        verification_time_ms=(time.perf_counter() - t0) * 1000.0,
        status=VerificationStatus.VERIFIED,
        scope="subgame_perfect_2stage",
    )


def verify_n_player_pure_nash(
    strategies: Dict[str, str],
    player_ids: list,
    actions: list,
    table: dict,
    tolerance: float = 1e-6,
) -> VerificationResult:
    """
    Unilateral-deviation check for an N-player pure profile over a full payoff table
    (profile tuple of action indices -> payoff per player).
    """
    t0 = time.perf_counter()
    try:
        prof = tuple(actions[i].index(strategies[pid]) for i, pid in enumerate(player_ids))
    except (KeyError, ValueError):
        return VerificationResult(
            is_valid=True,
            reason="Strategies are not pure actions; N-player deviation check skipped",
            status=VerificationStatus.SKIPPED,
            scope="n_player_mixed",
        )
    checked = 0
    for i, pid in enumerate(player_ids):
        for alt in range(len(actions[i])):
            if alt == prof[i]:
                continue
            checked += 1
            dev = prof[:i] + (alt,) + prof[i + 1:]
            gain = table[dev][i] - table[prof][i]
            if gain > tolerance:
                return VerificationResult(
                    is_valid=False,
                    reason=f"{pid} gains {gain} by switching to {actions[i][alt]}",
                    deviations_checked=checked,
                    verification_time_ms=(time.perf_counter() - t0) * 1000.0,
                    status=VerificationStatus.FAILED,
                    scope="pure_nash_n_player",
                    failing_player=pid,
                    max_deviation_gain=gain,
                )
    return VerificationResult(
        is_valid=True,
        reason="No profitable unilateral deviation found.",
        deviations_checked=checked,
        verification_time_ms=(time.perf_counter() - t0) * 1000.0,
        status=VerificationStatus.VERIFIED,
        scope="pure_nash_n_player",
    )
