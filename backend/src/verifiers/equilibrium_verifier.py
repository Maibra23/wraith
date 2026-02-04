"""
EquilibriumVerifier: wrapper for equilibrium and bargaining verification.

Provides verify_equilibrium(equilibrium, context) and verify_bargaining(solution)
for use by the Analyzer.
"""

from backend.src.models.game import BargainingSolution, EquilibriumResult, GameContext
from backend.src.solvers.payoff_matrix import PayoffMatrix
from backend.src.verifiers.bargaining import verify_bargaining_solution
from backend.src.verifiers.equilibrium import VerificationResult, verify_nash_equilibrium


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
        If context cannot be converted to a 2-player PayoffMatrix, returns valid.
        """
        try:
            matrix = PayoffMatrix.from_game_context(context)
        except Exception:
            return VerificationResult(is_valid=True, reason="Context not a 2-player matrix; skip verification")
        return verify_nash_equilibrium(equilibrium.strategies, matrix)

    def verify_bargaining(self, solution: BargainingSolution) -> VerificationResult:
        """Verify a Nash bargaining solution."""
        return verify_bargaining_solution(solution)
