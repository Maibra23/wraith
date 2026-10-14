"""
Validation rules for solver results by game type.

Each rule returns True if the deterministic solver produced a valid,
complete result for that game type. When a rule returns False the
HybridSolverFactory falls back to the LLM solver.
"""

from __future__ import annotations

from typing import Callable, Dict

from backend.src.game_theory.definitions import GameType
from backend.src.solvers.base import SolverResult


def _has_bargaining_solution(result: SolverResult) -> bool:
    """Bargaining games need a BargainingSolution with non-trivial splits."""
    if not result.success or result.bargaining_solution is None:
        return False
    bs = result.bargaining_solution
    if not bs.equilibrium_split:
        return False
    splits = list(bs.equilibrium_split.values())
    if len(splits) < 2:
        return False
    if all(v == 0 for v in splits) and bs.deal_reached:
        return False
    return True


def _has_equilibrium(result: SolverResult) -> bool:
    """Sequential / matrix games need an EquilibriumResult with strategies and payoffs."""
    if not result.success or result.equilibrium is None:
        return False
    eq = result.equilibrium
    if not eq.strategies or not eq.payoffs:
        return False
    if len(eq.strategies) < 2 or len(eq.payoffs) < 2:
        return False
    return True


def _has_shapley_values(result: SolverResult) -> bool:
    """Cooperative games need an EquilibriumResult with non-trivial Shapley allocations."""
    if not result.success or result.equilibrium is None:
        return False
    eq = result.equilibrium
    if not eq.payoffs or len(eq.payoffs) < 2:
        return False
    if all(v == 0 for v in eq.payoffs.values()):
        return False
    return True


def _has_auction_result(result: SolverResult) -> bool:
    """Auction games need an EquilibriumResult with bid strategies and surplus payoffs."""
    if not result.success or result.equilibrium is None:
        return False
    eq = result.equilibrium
    if not eq.strategies or not eq.payoffs:
        return False
    return True


def _always_valid(result: SolverResult) -> bool:
    """Default: accept any successful result."""
    return result.success


VALIDATION_RULES: Dict[GameType, Callable[[SolverResult], bool]] = {
    GameType.NASH_BARGAINING: _has_bargaining_solution,
    GameType.ULTIMATUM_GAME: _has_bargaining_solution,
    GameType.ALTERNATING_OFFERS: _has_bargaining_solution,
    GameType.DIVIDE_DOLLAR: _has_bargaining_solution,
    GameType.KALAI_SMORODINSKY: _has_bargaining_solution,

    GameType.STACKELBERG: _has_equilibrium,
    GameType.CENTIPEDE: _has_equilibrium,
    GameType.TRUST_GAME: _has_equilibrium,
    GameType.ENTRY_DETERRENCE: _has_equilibrium,
    GameType.PUBLIC_GOODS: _has_equilibrium,
    GameType.TRAGEDY_OF_COMMONS: _has_equilibrium,
    GameType.VOLUNTEER_DILEMMA: _has_equilibrium,
    GameType.MINORITY_GAME: _has_equilibrium,

    GameType.COALITION_GAME: _has_shapley_values,
    GameType.COST_SHARING_GAME: _has_shapley_values,
    GameType.VOTING_GAME: _has_shapley_values,

    GameType.FIRST_PRICE_AUCTION: _has_auction_result,
    GameType.SECOND_PRICE_AUCTION: _has_auction_result,
    GameType.ALL_PAY_AUCTION: _has_auction_result,
    GameType.COMMON_VALUE_AUCTION: _has_auction_result,
}


def is_valid_result(result: SolverResult, game_type: GameType) -> bool:
    """Check whether *result* is a valid, complete solution for *game_type*."""
    rule = VALIDATION_RULES.get(game_type, _always_valid)
    return rule(result)
