"""
Bargaining solution verification.

Verifies Nash bargaining solutions satisfy individual rationality,
Pareto efficiency, and the split formula u_i = d_i + power_i × surplus.
"""

import time

from backend.src.models.game import BargainingSolution
from backend.src.verifiers.equilibrium import VerificationResult
from backend.src.verifiers.status import VerificationStatus


def verify_individual_rationality(
    solution: BargainingSolution,
    tolerance: float = 1e-6,
) -> bool:
    """
    Check each player receives at least their BATNA (reservation value).

    Returns True if for all players: equilibrium_split[player] >= reservation_values[player].
    """
    for player, payoff in solution.equilibrium_split.items():
        reservation = solution.reservation_values.get(player, 0.0)
        if payoff < reservation - tolerance:
            return False
    return True


def verify_pareto_efficiency(
    solution: BargainingSolution,
    tolerance: float = 1e-6,
) -> bool:
    """
    Check allocations sum to total value (reservation sum + surplus).

    Returns True if sum(equilibrium_split) == sum(reservation_values) + total_surplus.
    """
    total_allocated = sum(solution.equilibrium_split.values())
    expected_total = sum(solution.reservation_values.values()) + solution.total_surplus
    return abs(total_allocated - expected_total) <= tolerance


def verify_bargaining_solution(
    solution: BargainingSolution,
    tolerance: float = 1e-6,
) -> VerificationResult:
    """
    Verify bargaining solution satisfies:
    1. Individual rationality: u_i >= d_i for each player
    2. Pareto efficiency: sum of allocations = total value
    3. Formula: u_i = d_i + power_i × surplus for each player
    """
    t0 = time.perf_counter()
    checks = 0

    for player, payoff in solution.equilibrium_split.items():
        checks += 1
        reservation = solution.reservation_values.get(player, 0.0)
        if payoff < reservation - tolerance:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return VerificationResult(
                is_valid=False,
                reason=f"{player} gets {payoff} < reservation {reservation}",
                deviations_checked=checks,
                verification_time_ms=elapsed_ms,
                status=VerificationStatus.FAILED,
                scope="bargaining_solution",
                failing_player=player,
            )

    total_allocated = sum(solution.equilibrium_split.values())
    expected_total = sum(solution.reservation_values.values()) + solution.total_surplus
    checks += 1
    if abs(total_allocated - expected_total) > tolerance:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return VerificationResult(
            is_valid=False,
            reason=(
                f"Allocation sum {total_allocated} != expected {expected_total} "
                f"(reservations + surplus)"
            ),
            deviations_checked=checks,
            verification_time_ms=elapsed_ms,
            status=VerificationStatus.FAILED,
            scope="bargaining_solution",
        )

    surplus = solution.total_surplus
    for player in solution.equilibrium_split:
        checks += 1
        d_i = solution.reservation_values.get(player, 0.0)
        power_i = solution.bargaining_power.get(player, 0.0)
        expected_u = d_i + power_i * surplus
        actual_u = solution.equilibrium_split[player]
        if abs(actual_u - expected_u) > tolerance:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return VerificationResult(
                is_valid=False,
                reason=(
                    f"{player}: u_i = {actual_u} != d_i + power_i * surplus = {expected_u}"
                ),
                deviations_checked=checks,
                verification_time_ms=elapsed_ms,
                status=VerificationStatus.FAILED,
                scope="bargaining_solution",
                failing_player=player,
            )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return VerificationResult(
        is_valid=True,
        reason="Bargaining solution verified: individual rationality, Pareto efficiency, and formula check passed.",
        deviations_checked=checks,
        verification_time_ms=elapsed_ms,
        status=VerificationStatus.VERIFIED,
        scope="bargaining_solution",
    )
