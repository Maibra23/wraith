"""
Solvers module.

Exports solver base infrastructure and payoff matrix utilities.
"""

from backend.src.solvers.auction import (
    AuctionSetup,
    AuctionSolver,
    first_price_equilibrium,
    second_price_equilibrium,
)
from backend.src.solvers.bargaining import (
    BargainingSetup,
    BargainingSolver,
    compute_nash_bargaining,
    estimate_bargaining_power,
)
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.solvers.cooperative import (
    CharacteristicFunction,
    CooperativeSolver,
    is_in_core,
    shapley_value,
)
from backend.src.solvers.extensive import (
    ExtensiveFormSolver,
    GameNode,
    GameTree,
    backward_induction,
)
from backend.src.solvers.matrix import (
    MatrixGameSolver,
    find_mixed_equilibrium_2x2,
    find_pure_nash_equilibria,
)
from backend.src.solvers.payoff_matrix import (
    BOS_MATRIX,
    CHICKEN_MATRIX,
    COORDINATION_MATRIX,
    MATCHING_PENNIES_MATRIX,
    PD_MATRIX,
    PayoffMatrix,
    find_dominant_strategy,
    is_pareto_optimal,
)
from backend.src.solvers.factory import SolverFactory, default_factory
from backend.src.solvers.zero_sum import (
    ZeroSumSolver,
    find_saddle_point,
    solve_zero_sum_lp,
)

__all__ = [
    # auction
    "AuctionSetup",
    "AuctionSolver",
    "first_price_equilibrium",
    "second_price_equilibrium",
    # bargaining
    "BargainingSetup",
    "BargainingSolver",
    "compute_nash_bargaining",
    "estimate_bargaining_power",
    # base
    "SolverBase",
    "SolverResult",
    # cooperative
    "CharacteristicFunction",
    "CooperativeSolver",
    "is_in_core",
    "shapley_value",
    # extensive
    "ExtensiveFormSolver",
    "GameNode",
    "GameTree",
    "backward_induction",
    # matrix
    "MatrixGameSolver",
    "find_pure_nash_equilibria",
    "find_mixed_equilibrium_2x2",
    # payoff_matrix
    "PayoffMatrix",
    "PD_MATRIX",
    "COORDINATION_MATRIX",
    "CHICKEN_MATRIX",
    "BOS_MATRIX",
    "MATCHING_PENNIES_MATRIX",
    "find_dominant_strategy",
    "is_pareto_optimal",
    # factory
    "SolverFactory",
    "default_factory",
    # zero_sum
    "ZeroSumSolver",
    "find_saddle_point",
    "solve_zero_sum_lp",
]
