"""
Solver factory for automatic routing by game type.
"""

from typing import List, Optional

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext
from backend.src.solvers.auction import AuctionSolver
from backend.src.solvers.bargaining import BargainingSolver
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.cooperative import CooperativeSolver
from backend.src.solvers.extensive import ExtensiveFormSolver
from backend.src.solvers.matrix import MatrixGameSolver
from backend.src.solvers.zero_sum import ZeroSumSolver


class SolverFactory:
    """
    Registry of solvers with routing by game type.

    get_solver returns the first registered solver whose supported_game_types
    contains the requested game type. solve() and can_solve() delegate to
    the routed solver.
    """

    def __init__(self) -> None:
        self._solvers: List[SolverBase] = []
        # Register ZeroSum before Matrix so MATCHING_PENNIES routes to ZeroSumSolver
        self.register(ZeroSumSolver())
        self.register(MatrixGameSolver())
        self.register(BargainingSolver())
        self.register(ExtensiveFormSolver())
        self.register(CooperativeSolver())
        self.register(AuctionSolver())

    def register(self, solver: SolverBase) -> None:
        """Add a solver to the registry (first registered has priority for overlapping types)."""
        self._solvers.append(solver)

    def get_solver(self, game_type: GameType) -> Optional[SolverBase]:
        """
        Return the first solver that supports the given game type.
        """
        for solver in self._solvers:
            if game_type in solver.supported_game_types:
                return solver
        return None

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        """
        Route to the appropriate solver and return its result.
        If no solver supports the game type, return a failed SolverResult.
        """
        solver = self.get_solver(game_type)
        if solver is None:
            return SolverResult(
                success=False,
                solver_name="",
                error_message=f"No solver registered for game type: {game_type.value}",
            )
        return solver.solve(context, game_type)

    def can_solve(self, game_type: GameType) -> bool:
        """Return True if any registered solver supports the game type."""
        return self.get_solver(game_type) is not None


default_factory = SolverFactory()
