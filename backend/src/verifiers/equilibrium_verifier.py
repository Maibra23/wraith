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
        if context.group_payoff_rule is not None and context.group_payoff_rule.group_size:
            population = self._verify_population(equilibrium, context)
            if population is not None:
                return population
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

    def _verify_population(
        self, equilibrium: EquilibriumResult, context: GameContext
    ):
        """
        Large group solved by head-count: rebuild the head-count payoffs from the parse and check
        that neither group gains by switching (pure) or that both choices pay the same (mixed).
        """
        from backend.src.solvers.nplayer import population_game

        try:
            g = population_game(context)
        except ValueError as e:
            return VerificationResult(
                is_valid=True, reason=f"Group payoff rule incomplete; skip verification ({e})",
                status=VerificationStatus.SKIPPED, scope="not_applicable",
            )
        if g is None:
            return None
        n, tol = g.size, 1e-6 * max(1.0, max(abs(v) for v in g.with_counted + g.without))
        counts = equilibrium.group_counts or {}
        if equilibrium.is_pure_strategy and g.counted in counts:
            k = counts[g.counted]
            gains = []
            if k > 0:  # someone choosing the counted action switches: k-1 others still choose it
                gains.append((g.counted, g.without[k - 1] - g.with_counted[k - 1]))
            if k < n:  # someone choosing the other action switches: k others choose the counted one
                gains.append((g.other, g.with_counted[k] - g.without[k]))
            worst = max(gains, key=lambda x: x[1]) if gains else (None, 0.0)
            ok = worst[1] <= tol
            return VerificationResult(
                is_valid=ok,
                reason=(f"No one gains by switching alone ({k} of {n} choose '{g.counted}')." if ok else
                        f"Someone choosing '{worst[0]}' gains {worst[1]:g} by switching"),
                deviations_checked=len(gains),
                status=VerificationStatus.VERIFIED if ok else VerificationStatus.FAILED,
                scope="pure_nash_head_count",
                max_deviation_gain=0.0 if ok else worst[1],
            )
        mix = next(iter((equilibrium.mixed_strategy or {}).values()), None)
        if mix and g.counted in mix and 0.0 < mix[g.counted] < 1.0:
            with_c, without = g.expected(mix[g.counted])
            ok = abs(with_c - without) <= tol
            return VerificationResult(
                is_valid=ok,
                reason=(f"Both choices pay the same on average ({with_c:g} vs {without:g})." if ok else
                        f"Choices don't pay the same on average ({with_c:g} vs {without:g})"),
                deviations_checked=1,
                status=VerificationStatus.VERIFIED if ok else VerificationStatus.FAILED,
                scope="mixed_nash_head_count",
            )
        return VerificationResult(
            is_valid=True, reason="Answer is not a head-count profile; skip verification",
            status=VerificationStatus.SKIPPED, scope="not_applicable",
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
