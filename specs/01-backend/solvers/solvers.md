Deterministic Solvers Specification
1. SolverResult Dataclass
python@dataclass
class SolverResult:
    success: bool
    equilibrium: Optional[EquilibriumResult] = None
    bargaining_solution: Optional[BargainingSolution] = None
    all_equilibria: List[EquilibriumResult] = None
    solver_name: str = ""
    computation_time_ms: float = 0.0
    warnings: List[str] = None
    error_message: Optional[str] = None
2. SolverBase Abstract Class
pythonclass SolverBase(ABC):
    @property
    @abstractmethod
    def name(self) -> str: pass
    
    @property
    @abstractmethod
    def supported_game_types(self) -> List[GameType]: pass
    
    @property
    @abstractmethod
    def solution_concept(self) -> SolutionConcept: pass
    
    @abstractmethod
    def can_solve(self, context: GameContext, game_type: GameType) -> bool: pass
    
    @abstractmethod
    def solve(self, context: GameContext, game_type: GameType) -> SolverResult: pass
    
    def validate_context(self, context: GameContext) -> Tuple[bool, Optional[str]]:
        # Check players >= 2, actions defined
        pass
3. PayoffMatrix Class
pythonclass PayoffMatrix:
    def __init__(self, player_ids: List[str], action_names: Dict[str, List[str]], payoffs: List[np.ndarray]):
        self.player_ids = player_ids
        self.action_names = action_names
        self.payoffs = payoffs  # payoffs[player_idx][action_profile]
    
    @classmethod
    def from_explicit(cls, p1_actions, p2_actions, p1_payoffs, p2_payoffs): pass
    
    @classmethod
    def from_game_context(cls, context: GameContext): pass
    
    def get_payoff(self, action_profile: Dict[str, int]) -> Dict[str, float]: pass
4. Standard Game Matrices
python# Prisoner's Dilemma: (C,C)=3,3 (C,D)=0,5 (D,C)=5,0 (D,D)=1,1
PD_MATRIX = PayoffMatrix.from_explicit(
    ["Cooperate", "Defect"], ["Cooperate", "Defect"],
    [[3, 0], [5, 1]], [[3, 5], [0, 1]]
)

# Matching Pennies (zero-sum)
MATCHING_PENNIES = PayoffMatrix.from_explicit(
    ["Heads", "Tails"], ["Heads", "Tails"],
    [[1, -1], [-1, 1]], [[-1, 1], [1, -1]]
)
5. Matrix Solver Algorithms
Pure Nash Equilibrium
pythondef find_pure_nash(matrix):
    equilibria = []
    for i in range(num_p1_actions):
        for j in range(num_p2_actions):
            # Check if i is best response to j
            p1_best = matrix.payoffs[0][i,j] >= max(matrix.payoffs[0][:,j])
            # Check if j is best response to i
            p2_best = matrix.payoffs[1][i,j] >= max(matrix.payoffs[1][i,:])
            if p1_best and p2_best:
                equilibria.append((i, j))
    return equilibria
Mixed Nash (2×2)
pythondef find_mixed_2x2(matrix):
    # P1 mixes to make P2 indifferent
    # p = (d-b) / (a-b-c+d) for P2's payoffs
    # q = (d-b) / (a-b-c+d) for P1's payoffs
    # Return [p, 1-p], [q, 1-q], expected payoffs
6. Zero-Sum Solver
Saddle Point
pythondef find_saddle_point(p1_payoffs):
    row_mins = np.min(p1_payoffs, axis=1)
    col_maxs = np.max(p1_payoffs, axis=0)
    maximin = np.max(row_mins)
    minimax = np.min(col_maxs)
    if maximin == minimax:
        return saddle_point_location
    return None
LP for Mixed (scipy.optimize.linprog)
pythondef solve_zero_sum_lp(p1_payoffs):
    # max v s.t. sum_i p_i * A[i,j] >= v for all j
    # sum p_i = 1, p_i >= 0
7. Bargaining Solver
Nash Bargaining Solution
pythondef nash_bargaining(d1, d2, total_value, power=0.5):
    surplus = total_value - d1 - d2
    if surplus <= 0:
        return None  # No deal
    u1 = d1 + power * surplus
    u2 = d2 + (1 - power) * surplus
    return u1, u2
8. SolverFactory
pythonclass SolverFactory:
    def __init__(self):
        self._solvers = {}
        self.register(MatrixGameSolver())
        self.register(ZeroSumSolver())
        self.register(BargainingSolver())
    
    def get_solver(self, game_type: GameType) -> SolverBase:
        # Use SolverRouter to find appropriate solver
        pass
    
    def solve(self, context, game_type) -> SolverResult:
        solver = self.get_solver(game_type)
        return solver.solve(context, game_type)
        