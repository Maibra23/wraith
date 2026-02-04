"""
Nash equilibrium verification for matrix games.

Verifies that a strategy profile is a Nash equilibrium by checking
that no player has a profitable unilateral deviation.
"""

import time
from dataclasses import dataclass
from typing import Dict, Optional

from backend.src.solvers.payoff_matrix import PayoffMatrix


@dataclass
class VerificationResult:
    """Result of a verification check."""

    is_valid: bool
    reason: Optional[str] = None
    deviations_checked: int = 0
    verification_time_ms: float = 0.0


def verify_no_profitable_deviation(
    player_id: str,
    strategies: Dict[str, str],
    matrix: PayoffMatrix,
    tolerance: float = 1e-10,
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
    tolerance: float = 1e-10,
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
                return VerificationResult(
                    is_valid=False,
                    reason=(
                        f"{player_id} can improve from {current_payoff} to {alt_payoff} "
                        f"by deviating to {alt_name}"
                    ),
                    deviations_checked=deviations_checked,
                    verification_time_ms=elapsed_ms,
                )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return VerificationResult(
        is_valid=True,
        deviations_checked=deviations_checked,
        verification_time_ms=elapsed_ms,
    )
