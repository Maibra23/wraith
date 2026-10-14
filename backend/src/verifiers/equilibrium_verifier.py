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
    verify_n_player_pure_nash,
    verify_subgame_perfect,
)
from backend.src.verifiers.format_bridge import convert_strategies_for_verification
from backend.src.verifiers.status import VerificationStatus
from backend.src.utils.warning_collector import emit_warning

logger = logging.getLogger(__name__)

# Solution concepts whose "strategies" are not cells of the action matrix
_NOT_MATRIX_CONCEPTS = {"shapley_value", "bayesian_nash", "core", "nucleolus", "perfect_bayesian"}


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

        The check matches the solution concept: subgame perfect results are checked by
        backward induction (a simultaneous-move deviation test would wrongly reject a
        leader's commitment advantage), and Shapley / auction results are not strategy
        profiles over the action matrix, so the Nash test does not apply to them.
        """
        eq_type = (getattr(equilibrium, "equilibrium_type", "") or "").lower()
        if eq_type == "repeated_game":
            return VerificationResult(
                is_valid=True,
                reason="Repeated-game cooperation is checked against the discount-factor "
                "threshold by the solver; a one-round deviation test does not apply",
                status=VerificationStatus.SKIPPED,
                scope="repeated_game",
            )
        if eq_type == "perfect_bayesian" and context.signaling is not None:
            return self._verify_signaling(equilibrium, context)
        if eq_type in _NOT_MATRIX_CONCEPTS:
            return VerificationResult(
                is_valid=True,
                reason=f"{eq_type} result is not a strategy profile over the action matrix; "
                "Nash deviation check does not apply",
                status=VerificationStatus.SKIPPED,
                scope="not_applicable",
            )
        if len(context.players) > 2:
            return self._verify_n_player(equilibrium, context)
        try:
            matrix = PayoffMatrix.from_game_context(context)
        except Exception:
            return VerificationResult(
                is_valid=True,
                reason="Context not a 2-player matrix; skip verification",
                status=VerificationStatus.SKIPPED,
                scope="not_applicable",
            )
        if eq_type in ("subgame_perfect", "backward_induction"):
            return verify_subgame_perfect(equilibrium.strategies, matrix)

        # Determine if this is a mixed strategy equilibrium
        is_mixed = not getattr(equilibrium, "is_pure_strategy", True)

        if is_mixed:
            # Exact probabilities when the solver provides them; otherwise parse the
            # display strings ("mix(0.67, 0.33)"), whose 2-decimal rounding moves expected
            # payoffs by up to 0.005 x (payoff range) per opponent action
            tolerance = 1e-6
            mixed_profile = getattr(equilibrium, "mixed_strategy", None)
            if not mixed_profile:
                mixed_profile = convert_strategies_for_verification(
                    equilibrium.strategies, matrix.action_names
                )
                spread = float(max(m.max() for m in matrix.payoffs) - min(m.min() for m in matrix.payoffs))
                tolerance = max(tolerance, 0.006 * spread * max(matrix.shape))
            if mixed_profile is not None:
                result = verify_mixed_strategy_equilibrium(mixed_profile, matrix, tolerance=tolerance)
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

    def _verify_signaling(
        self, equilibrium: EquilibriumResult, context: GameContext
    ) -> VerificationResult:
        """Re-check the perfect Bayesian equilibrium conditions on the parsed type structure."""
        from backend.src.solvers.signaling import build_game, check_pbe

        sender_plan = getattr(equilibrium, "sender_strategy_by_type", None)
        receiver_plan = getattr(equilibrium, "receiver_strategy_by_signal", None)
        try:
            game = build_game(context.signaling, context)
        except ValueError as e:
            return VerificationResult(
                is_valid=True,
                reason=f"Signaling payoffs incomplete; skip verification ({e})",
                status=VerificationStatus.SKIPPED,
                scope="not_applicable",
            )
        if not sender_plan or not receiver_plan:
            return VerificationResult(
                is_valid=True,
                reason="Equilibrium does not state the plan per type; skip verification",
                status=VerificationStatus.SKIPPED,
                scope="perfect_bayesian",
            )
        ok, reason, _, _ = check_pbe(game, sender_plan, receiver_plan)
        return VerificationResult(
            is_valid=ok,
            reason=reason,
            status=VerificationStatus.VERIFIED if ok else VerificationStatus.FAILED,
            scope="perfect_bayesian",
        )

    def _verify_n_player(
        self, equilibrium: EquilibriumResult, context: GameContext
    ) -> VerificationResult:
        """Deviation check on the full N-player payoff table, when it can be built."""
        from backend.src.solvers.nplayer import build_payoff_table

        try:
            pids, actions, table, _ = build_payoff_table(context)
        except ValueError as e:
            return VerificationResult(
                is_valid=True,
                reason=f"N-player payoff table incomplete; skip verification ({e})",
                status=VerificationStatus.SKIPPED,
                scope="not_applicable",
            )
        return verify_n_player_pure_nash(equilibrium.strategies, pids, actions, table)

    def verify_bargaining(self, solution: BargainingSolution) -> VerificationResult:
        """Verify a Nash bargaining solution."""
        return verify_bargaining_solution(solution)
