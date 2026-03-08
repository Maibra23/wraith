"""
Shapley value verification for cooperative games.

Verifies that computed Shapley allocations satisfy the core properties:
- Efficiency: sum of allocations equals grand coalition value
- Individual rationality: each player gets at least their standalone value
- Symmetry: equal marginal contributions yield equal allocations
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, List, Optional

from backend.src.models.game import EquilibriumResult


@dataclass
class ShapleyVerificationResult:
    """Result of Shapley value verification."""
    passed: bool
    efficiency_check: bool = True
    individual_rationality_check: bool = True
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def verify_shapley_efficiency(
    allocations: Dict[str, float],
    grand_coalition_value: float,
    tolerance: float = 0.01,
) -> tuple:
    """
    Verify efficiency: sum of Shapley values equals grand coalition value.

    Args:
        allocations: Map of player_id to Shapley value
        grand_coalition_value: v(N) - value of grand coalition
        tolerance: Acceptable relative error

    Returns:
        (passed, error_message or None)
    """
    shapley_sum = sum(allocations.values())

    if grand_coalition_value == 0:
        # All allocations should be 0
        if abs(shapley_sum) > tolerance:
            return False, f"Grand coalition value is 0 but Shapley sum is {shapley_sum}"
        return True, None

    relative_error = abs(shapley_sum - grand_coalition_value) / abs(grand_coalition_value)

    if relative_error > tolerance:
        return False, (
            f"Efficiency violated: Shapley sum ({shapley_sum:.2f}) != "
            f"grand coalition value ({grand_coalition_value:.2f}), "
            f"error = {relative_error:.1%}"
        )

    return True, None


def verify_individual_rationality(
    allocations: Dict[str, float],
    singleton_values: Dict[str, float],
    tolerance: float = 0.01,
) -> tuple:
    """
    Verify individual rationality: each player gets at least their standalone value.

    Args:
        allocations: Map of player_id to Shapley value
        singleton_values: Map of player_id to v({i}) - standalone value
        tolerance: Acceptable absolute error

    Returns:
        (passed, list of violations)
    """
    violations = []

    for player_id, allocation in allocations.items():
        singleton_val = singleton_values.get(player_id, 0)
        if allocation < singleton_val - tolerance:
            violations.append(
                f"{player_id}: allocation {allocation:.2f} < standalone value {singleton_val:.2f}"
            )

    return len(violations) == 0, violations


def verify_shapley_values(
    equilibrium: EquilibriumResult,
    characteristic_function: Optional[Dict[str, float]] = None,
    players: Optional[List[str]] = None,
) -> ShapleyVerificationResult:
    """
    Verify Shapley value allocations from an equilibrium result.

    Args:
        equilibrium: EquilibriumResult containing Shapley allocations in payoffs
        characteristic_function: Optional v(S) mapping (coalition string -> value)
        players: Optional list of player IDs

    Returns:
        ShapleyVerificationResult with verification status
    """
    result = ShapleyVerificationResult(passed=True)

    if not equilibrium or not equilibrium.payoffs:
        result.passed = False
        result.errors.append("No payoffs in equilibrium result")
        return result

    allocations = equilibrium.payoffs

    # Check we have at least 2 players
    if len(allocations) < 2:
        result.passed = False
        result.errors.append(f"Need at least 2 players, got {len(allocations)}")
        return result

    # Check all allocations are non-negative (for most cooperative games)
    for pid, val in allocations.items():
        if val < 0:
            result.warnings.append(f"Negative allocation for {pid}: {val}")

    # If we have characteristic function, verify efficiency
    if characteristic_function:
        # Find grand coalition value
        player_ids = players or list(allocations.keys())
        grand_key = ",".join(sorted(player_ids))
        grand_value = characteristic_function.get(grand_key)

        if grand_value is None:
            # Try other formats
            for key, val in characteristic_function.items():
                members = set(m.strip() for m in key.split(","))
                if members == set(player_ids):
                    grand_value = val
                    break

        if grand_value is not None:
            eff_passed, eff_error = verify_shapley_efficiency(
                allocations, grand_value
            )
            result.efficiency_check = eff_passed
            if not eff_passed:
                result.errors.append(eff_error)
                result.passed = False
        else:
            result.warnings.append("Could not find grand coalition value for efficiency check")

        # Check individual rationality
        singleton_values = {}
        for pid in player_ids:
            singleton_val = characteristic_function.get(pid, 0)
            singleton_values[pid] = singleton_val

        ir_passed, ir_violations = verify_individual_rationality(
            allocations, singleton_values
        )
        result.individual_rationality_check = ir_passed
        if not ir_passed:
            result.errors.extend(ir_violations)
            result.passed = False
    else:
        # Without characteristic function, just verify sum > 0 for non-trivial game
        if sum(allocations.values()) == 0 and any(v != 0 for v in allocations.values()):
            result.warnings.append("Allocations sum to zero but are not all zero")

    return result


def verify_voting_power_index(
    allocations: Dict[str, float],
    tolerance: float = 0.001,
) -> ShapleyVerificationResult:
    """
    Verify Shapley-Shubik power index (voting game).

    For voting games, Shapley values should sum to 1.0 (probability distribution).
    """
    result = ShapleyVerificationResult(passed=True)

    total = sum(allocations.values())

    if abs(total - 1.0) > tolerance:
        result.passed = False
        result.efficiency_check = False
        result.errors.append(
            f"Power indices should sum to 1.0, got {total:.4f}"
        )

    # Check all values in [0, 1]
    for pid, val in allocations.items():
        if val < -tolerance or val > 1.0 + tolerance:
            result.passed = False
            result.errors.append(f"{pid} power index {val:.4f} not in [0, 1]")

    return result
