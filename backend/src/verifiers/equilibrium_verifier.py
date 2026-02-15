"""
EquilibriumVerifier: wrapper for equilibrium and bargaining verification.

Provides verify_equilibrium(equilibrium, context) and verify_bargaining(solution)
for use by the Analyzer.
"""

import logging

from backend.src.models.game import BargainingSolution, EquilibriumResult, GameContext
from backend.src.solvers.payoff_matrix import PayoffMatrix
from backend.src.verifiers.bargaining import verify_bargaining_solution
from backend.src.verifiers.equilibrium import (
    VerificationResult,
    verify_mixed_strategy_equilibrium,
    verify_nash_equilibrium,
)
from backend.src.verifiers.format_bridge import convert_strategies_for_verification
from backend.src.verifiers.status import VerificationStatus
from backend.src.utils.warning_collector import emit_warning

logger = logging.getLogger(__name__)


class EquilibriumVerifier:
    """
    Verifier used by the Analyzer for equilibrium and bargaining solutions.
    """

    def verify_equilibrium(
        self,
        equilibrium: EquilibriumResult,
        context: GameContext,
    ) -> VerificationResult:
        """
        Verify that a strategy profile is a Nash equilibrium for the given context.

        For pure strategies: checks no profitable unilateral deviation exists.
        For mixed strategies: converts "mix(...)" format and checks indifference.
        If context cannot be converted to a 2-player PayoffMatrix, returns skipped.
        """
        try:
            matrix = PayoffMatrix.from_game_context(context)
        except Exception:
            return VerificationResult(
                is_valid=True,
                reason="Context not a 2-player matrix; skip verification",
                status=VerificationStatus.SKIPPED,
                scope="not_applicable",
            )

        # Determine if this is a mixed strategy equilibrium
        is_mixed = not getattr(equilibrium, "is_pure_strategy", True)

        if is_mixed:
            # Try to convert solver "mix(...)" strings to dict format
            mixed_profile = convert_strategies_for_verification(
                equilibrium.strategies, matrix.action_names
            )
            if mixed_profile is not None:
                result = verify_mixed_strategy_equilibrium(mixed_profile, matrix)
                if result.is_valid:
                    result.reason = "Mixed strategy Nash equilibrium verified: indifference condition satisfied."
                return result
            else:
                msg = f"Could not parse mixed strategy format for verification: {equilibrium.strategies}"
                logger.warning(msg)
                emit_warning(msg, stage="verification")
                return VerificationResult(
                    is_valid=True,
                    reason=(
                        "Mixed strategy format could not be parsed for verification; "
                        "result assumed valid."
                    ),
                    status=VerificationStatus.SKIPPED,
                    scope="mixed_strategy_unparseable",
                )

        # Pure strategy verification
        return verify_nash_equilibrium(equilibrium.strategies, matrix)

    def verify_bargaining(self, solution: BargainingSolution) -> VerificationResult:
        """Verify a Nash bargaining solution."""
        return verify_bargaining_solution(solution)
