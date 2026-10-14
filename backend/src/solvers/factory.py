"""
Solver factory for automatic routing by game type.

Includes SolverFactory (deterministic only) and HybridSolverFactory
(deterministic-first with LLM fallback).
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Dict, List, Optional, Set, TYPE_CHECKING

from backend.src.game_theory.definitions import GameType, Timing, get_game_characteristics
from backend.src.models.game import GameContext
from backend.src.solvers.auction import AuctionSolver
from backend.src.solvers.bargaining import BargainingSolver
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.cooperative import CooperativeSolver
from backend.src.solvers.extensive import ExtensiveFormSolver
from backend.src.solvers.matrix import MatrixGameSolver
from backend.src.solvers.nplayer import NPlayerGameSolver
from backend.src.solvers.signaling import SignalingSolver
from backend.src.solvers.validation_rules import is_valid_result
from backend.src.solvers.zero_sum import ZeroSumSolver

if TYPE_CHECKING:
    from backend.src.solvers.llm_solver import LLMSolver

logger = logging.getLogger(__name__)


# Fallback mappings for game types without dedicated solvers
# Maps unsupported game types to a suggested solver and explanation
_FALLBACK_ROUTING: Dict[GameType, tuple] = {
    # Repeated games can be analyzed as single-round matrix games
    GameType.REPEATED_PRISONERS_DILEMMA: (
        "matrix",
        "Repeated play is analyzed from the single-round payoffs: the one-round equilibrium "
        "plus the cooperation that repetition can sustain (folk theorem, grim trigger)."
    ),
    GameType.GRIM_TRIGGER: (
        "matrix",
        "Trigger strategies are analyzed using the single-round payoff structure."
    ),
    GameType.TIT_FOR_TAT: (
        "matrix",
        "Tit-for-tat is analyzed using the underlying stage game payoffs."
    ),
    GameType.FORGIVING_TIT_FOR_TAT: (
        "matrix",
        "Forgiving tit-for-tat is analyzed using the underlying stage game payoffs "
        "(approximated by tit-for-tat's cooperation threshold)."
    ),
    # Multi-player games can use matrix solver for 2-player versions
    GameType.PUBLIC_GOODS: (
        "matrix",
        "Public goods games with 2 players are analyzed as matrix games. "
        "N-player public goods use a simplified 2-player approximation."
    ),
    GameType.TRAGEDY_OF_COMMONS: (
        "matrix",
        "Commons dilemmas with 2 players are analyzed as matrix games."
    ),
    GameType.VOLUNTEER_DILEMMA: (
        "matrix",
        "Volunteer dilemmas with 2 players are analyzed as matrix games."
    ),
    GameType.MINORITY_GAME: (
        "matrix",
        "Minority games with 2 players are analyzed as matrix games."
    ),
    # Signaling games can use extensive form
    GameType.BEER_QUICHE: (
        "extensive",
        "Signaling games are analyzed using backward induction in extensive form."
    ),
    GameType.JOB_MARKET_SIGNALING: (
        "extensive",
        "Job market signaling is analyzed using sequential game structure."
    ),
    GameType.CHEAP_TALK: (
        "extensive",
        "Cheap talk games are analyzed using sequential game structure."
    ),
}


class SolverFactory:
    """
    Registry of solvers with routing by game type.

    get_solver returns the first registered solver whose supported_game_types
    contains the requested game type. solve() and can_solve() delegate to
    the routed solver.

    For game types without dedicated solvers, fallback routing provides
    approximate analysis using related solvers.
    """

    def __init__(self) -> None:
        self._solvers: List[SolverBase] = []
        self._solver_by_name: Dict[str, SolverBase] = {}
        # Register ZeroSum before Matrix so MATCHING_PENNIES routes to ZeroSumSolver
        self.register(ZeroSumSolver())
        self.register(MatrixGameSolver())
        self.register(BargainingSolver())
        # Before ExtensiveFormSolver: exact PBE when the parse has sender types, else defers to it
        self.register(SignalingSolver())
        self.register(ExtensiveFormSolver())
        self.register(CooperativeSolver())
        self.register(AuctionSolver())
        self.register(NPlayerGameSolver())

    def register(self, solver: SolverBase) -> None:
        """Add a solver to the registry (first registered has priority for overlapping types)."""
        self._solvers.append(solver)
        # Map by simplified name for fallback routing
        name_key = solver.name.lower().split()[0]  # e.g., "Matrix" from "Matrix Game Solver"
        self._solver_by_name[name_key] = solver

    def get_solver(self, game_type: GameType) -> Optional[SolverBase]:
        """
        Return the first solver that supports the given game type.
        """
        for solver in self._solvers:
            if game_type in solver.supported_game_types:
                return solver
        return None

    def _find_fallback_solver(
        self, game_type: GameType, context: GameContext
    ) -> tuple:
        """
        Find a fallback solver for unsupported game types.

        Returns:
            (solver, warning_message) or (None, error_message)
        """
        # Check explicit fallback mappings
        if game_type in _FALLBACK_ROUTING:
            solver_key, explanation = _FALLBACK_ROUTING[game_type]
            solver = self._solver_by_name.get(solver_key)
            if solver is not None:
                return (solver, explanation)

        # Infer fallback from game characteristics
        try:
            chars = get_game_characteristics(game_type)
        except KeyError:
            return (None, f"Unknown game type: {game_type.value}")

        # Sequential games -> extensive form solver
        if chars.timing == Timing.SEQUENTIAL:
            solver = self._solver_by_name.get("extensive")
            if solver:
                return (
                    solver,
                    f"Sequential game '{game_type.value}' routed to extensive form solver."
                )

        # Simultaneous 2-player -> matrix solver
        if chars.timing == Timing.SIMULTANEOUS and chars.num_players == (2, 2):
            solver = self._solver_by_name.get("matrix")
            if solver:
                return (
                    solver,
                    f"Simultaneous 2-player game '{game_type.value}' routed to matrix solver."
                )

        # No fallback available
        supported_types = self._get_supported_types_summary()
        return (
            None,
            f"No solver registered for game type: {game_type.value}. "
            f"Supported game categories: {supported_types}"
        )

    def _get_supported_types_summary(self) -> str:
        """Get a summary of supported game type categories."""
        categories = {
            "matrix games (Prisoner's Dilemma, Coordination, etc.)",
            "bargaining (Nash, Ultimatum, Alternating Offers)",
            "sequential games (Stackelberg, Entry Deterrence, Trust)",
            "auctions (First-Price, Second-Price, All-Pay)",
            "cooperative games (Coalition, Cost Sharing, Voting)",
        }
        return ", ".join(sorted(categories))

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        """
        Route to the appropriate solver and return its result.
        If no direct solver supports the game type, attempt fallback routing.
        """
        solver = self.get_solver(game_type)
        warnings: List[str] = []

        if solver is None:
            # Try fallback routing
            fallback_result = self._find_fallback_solver(game_type, context)
            solver, message = fallback_result

            if solver is None:
                return SolverResult(
                    success=False,
                    solver_name="",
                    error_message=message,
                )
            # Add fallback warning
            warnings.append(message)
            # When matrix solver is used as fallback (e.g. tit_for_tat, public_goods),
            # ensure context has actions so validate_context passes and canonical matrix can be built.
            if (
                game_type not in solver.supported_game_types
                and len(context.players) == 2
                and (not context.actions or any(not context.actions.get(p.id) for p in context.players))
            ):
                context.actions = {p.id: ["Action 1", "Action 2"] for p in context.players}

        result = solver.solve(context, game_type)

        # Attach any fallback warnings to the result
        if warnings and result.success:
            existing_warnings = getattr(result, 'warnings', []) or []
            # replace() keeps every other field (all_equilibria, metadata)
            result = dataclasses.replace(result, warnings=existing_warnings + warnings)

        return result

    def can_solve(self, game_type: GameType) -> bool:
        """Return True if any registered solver supports the game type (including fallbacks)."""
        if self.get_solver(game_type) is not None:
            return True
        # Check if fallback is available via explicit mapping or characteristics
        if game_type in _FALLBACK_ROUTING:
            solver_key, _ = _FALLBACK_ROUTING[game_type]
            return solver_key in self._solver_by_name
        return False


default_factory = SolverFactory()


class HybridSolverFactory:
    """
    Deterministic-first solver with LLM fallback.

    Tries the deterministic SolverFactory first; if the result fails
    validation for the specific game type, delegates to LLMSolver.
    Adds metadata to track which solver was used and verification status.
    """

    def __init__(self, llm_solver: "LLMSolver") -> None:
        self._deterministic = SolverFactory()
        self._llm_solver = llm_solver

    async def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        from backend.src.solvers.base import SolverMetadata

        result = self._deterministic.solve(context, game_type)
        if is_valid_result(result, game_type):
            # Mark as deterministic with high confidence
            result.metadata = SolverMetadata(
                solver_type="deterministic",
                verified=True,
                confidence=1.0,
            )
            return result

        logger.info(
            "[HYBRID] Deterministic solver %s for %s, falling back to LLM",
            "failed" if not result.success else "produced incomplete result",
            game_type.value,
        )
        llm_result = await self._llm_solver.solve(context, game_type)

        # Build metadata for LLM result
        verification_errors = []
        verified = False

        if llm_result.success:
            # Attempt basic verification of LLM output
            verified, verification_errors = self._verify_llm_result(
                llm_result, context, game_type
            )

            existing_warnings = list(llm_result.warnings or [])
            if result.error_message:
                existing_warnings.insert(
                    0,
                    f"Deterministic solver could not solve: {result.error_message}",
                )
            if not verified and verification_errors:
                existing_warnings.append(
                    f"LLM result verification: {'; '.join(verification_errors)}"
                )

            llm_result = SolverResult(
                success=llm_result.success,
                equilibrium=llm_result.equilibrium,
                bargaining_solution=llm_result.bargaining_solution,
                all_equilibria=llm_result.all_equilibria,
                solver_name=llm_result.solver_name,
                computation_time_ms=llm_result.computation_time_ms,
                warnings=existing_warnings,
                error_message=llm_result.error_message,
                metadata=SolverMetadata(
                    solver_type="llm_fallback",
                    verified=verified,
                    verification_errors=verification_errors,
                    llm_model=getattr(self._llm_solver, "_active_model_name", None),
                    confidence=0.85 if verified else 0.6,
                    fallback_reason=result.error_message,
                ),
            )
        else:
            llm_result.metadata = SolverMetadata(
                solver_type="llm_fallback",
                verified=False,
                confidence=0.0,
                fallback_reason=result.error_message,
            )

        return llm_result

    def _verify_llm_result(
        self, result: SolverResult, context: GameContext, game_type: GameType
    ) -> tuple:
        """
        Basic verification of LLM-computed results.

        Returns:
            (verified: bool, errors: List[str])
        """
        errors = []

        # Verify bargaining solution
        if result.bargaining_solution:
            bs = result.bargaining_solution
            # Check individual rationality: split >= BATNA
            for pid, share in bs.equilibrium_split.items():
                batna = bs.reservation_values.get(pid, 0)
                if share < batna - 0.01:
                    errors.append(f"{pid} share {share} < BATNA {batna}")

            # Check efficiency: sum of shares should use full surplus
            total_share = sum(bs.equilibrium_split.values())
            total_batna = sum(bs.reservation_values.values())
            expected_total = total_batna + bs.total_surplus
            if abs(total_share - expected_total) > expected_total * 0.1:
                errors.append(f"Surplus mismatch: shares={total_share}, expected={expected_total}")

        # Verify equilibrium (Shapley, etc.)
        if result.equilibrium and result.equilibrium.payoffs:
            payoffs = result.equilibrium.payoffs
            # Check all players have payoffs
            player_ids = [p.id for p in context.players]
            missing = [p for p in player_ids if p not in payoffs]
            if missing:
                errors.append(f"Missing payoffs for: {missing}")

            # Check no negative payoffs (for most games)
            if game_type.value not in [
                "entry_deterrence", "trust_game",
                "public_goods", "tragedy_of_commons", "volunteer_dilemma", "minority_game",
            ]:
                negative = [p for p, v in payoffs.items() if v < 0]
                if negative:
                    errors.append(f"Negative payoffs for: {negative}")

        return len(errors) == 0, errors

    def can_solve(self, game_type: GameType) -> bool:
        from backend.src.solvers.llm_solver import SUPPORTED_TYPES
        return self._deterministic.can_solve(game_type) or game_type in SUPPORTED_TYPES
