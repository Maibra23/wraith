"""
Solver base infrastructure.

Defines SolverResult and the abstract SolverBase interface
for deterministic game theory solvers.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import (
    BargainingSolution,
    EquilibriumResult,
    GameContext,
)


# Every solver message about a number the user did not give ends with a request that contains this.
# The API shows such a message as it is, because it names what to add.
ASKS_FOR_NUMBERS = "for an exact answer"


@dataclass
class SolverMetadata:
    """
    Metadata about how a result was produced.

    Attributes:
        solver_type: "deterministic" or "llm_fallback"
        verified: Whether mathematical verification passed
        verification_errors: List of verification failures (if any)
        llm_model: Name of LLM model used (if llm_fallback)
        confidence: Confidence score 0.0-1.0 (lower for LLM fallback)
        fallback_reason: Deterministic solver's error when the LLM fallback was used
    """
    solver_type: str = "deterministic"
    verified: bool = False
    verification_errors: List[str] = field(default_factory=list)
    llm_model: Optional[str] = None
    confidence: float = 1.0
    fallback_reason: Optional[str] = None  # why the deterministic solver could not answer


@dataclass
class SolverResult:
    """
    Result of a solver run.

    Attributes:
        success: Whether the solver completed successfully.
        equilibrium: Single equilibrium result (for equilibrium solvers).
        bargaining_solution: Bargaining outcome (for bargaining solvers).
        all_equilibria: All equilibria found (e.g. multiple Nash).
        solver_name: Name of the solver that produced this result.
        computation_time_ms: Wall-clock time in milliseconds.
        warnings: Non-fatal warnings (e.g. incomplete payoffs).
        error_message: Fatal error message when success is False.
        metadata: Information about solver type and verification status.
    """

    success: bool
    equilibrium: Optional[EquilibriumResult] = None
    bargaining_solution: Optional[BargainingSolution] = None
    all_equilibria: List[EquilibriumResult] = field(default_factory=list)
    solver_name: str = ""
    computation_time_ms: float = 0.0
    warnings: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    metadata: Optional[SolverMetadata] = None


def is_estimate(result: Optional[SolverResult]) -> bool:
    """True when the answer is an estimate by the language model and not calculated."""
    metadata = result.metadata if result else None
    return metadata is not None and metadata.solver_type == "llm_fallback"


class SolverBase(ABC):
    """
    Abstract base class for game theory solvers.

    Concrete solvers implement name, supported_game_types, solution_concept,
    can_solve, and solve. validate_context is shared and checks basic
    context validity (players, actions).
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Solver display name."""
        pass

    @property
    @abstractmethod
    def supported_game_types(self) -> List[GameType]:
        """Game types this solver can handle."""
        pass

    @property
    @abstractmethod
    def solution_concept(self) -> SolutionConcept:
        """Solution concept used by this solver."""
        pass

    @abstractmethod
    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        """
        Return True if this solver can solve the given context for the game type.

        Args:
            context: Parsed game context.
            game_type: Classified game type.

        Returns:
            True if solver applies.
        """
        pass

    @abstractmethod
    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        """
        Solve the game and return a SolverResult.

        Args:
            context: Parsed game context.
            game_type: Classified game type.

        Returns:
            SolverResult with equilibrium and/or bargaining_solution on success.
        """
        pass

    def validate_context(self, context: GameContext) -> Tuple[bool, Optional[str]]:
        """
        Check that context has required structure for solving.

        Validates:
        - At least 2 players.
        - Each player has an id present in context.actions.
        - Each player has at least one action.

        Args:
            context: Game context to validate.

        Returns:
            (True, None) if valid; (False, error_message) otherwise.
        """
        if len(context.players) < 2:
            return False, "Game must have at least 2 players"

        player_ids = {p.id for p in context.players}
        if not context.actions:
            return False, "Actions must be defined"

        for pid in player_ids:
            if pid not in context.actions:
                return False, f"Player {pid} has no actions defined"
            actions = context.actions[pid]
            if not actions:
                return False, f"Player {pid} has empty action list"

        return True, None
