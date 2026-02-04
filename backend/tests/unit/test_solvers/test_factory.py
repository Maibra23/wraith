"""
Unit tests for SolverFactory routing.
"""

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.factory import SolverFactory, default_factory


def _pd_context() -> GameContext:
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=3.0),
        Payoff(player="player_2", outcome="0_0", value=3.0),
        Payoff(player="player_1", outcome="0_1", value=0.0),
        Payoff(player="player_2", outcome="0_1", value=5.0),
        Payoff(player="player_1", outcome="1_0", value=5.0),
        Payoff(player="player_2", outcome="1_0", value=0.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=1.0),
    ]
    return GameContext(
        raw_scenario="",
        players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
        actions={"player_1": ["Cooperate", "Defect"], "player_2": ["Cooperate", "Defect"]},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _matching_pennies_context() -> GameContext:
    payoffs = [
        Payoff(player="player_1", outcome="0_0", value=1.0),
        Payoff(player="player_2", outcome="0_0", value=-1.0),
        Payoff(player="player_1", outcome="0_1", value=-1.0),
        Payoff(player="player_2", outcome="0_1", value=1.0),
        Payoff(player="player_1", outcome="1_0", value=-1.0),
        Payoff(player="player_2", outcome="1_0", value=1.0),
        Payoff(player="player_1", outcome="1_1", value=1.0),
        Payoff(player="player_2", outcome="1_1", value=-1.0),
    ]
    return GameContext(
        raw_scenario="",
        players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
        actions={"player_1": ["Heads", "Tails"], "player_2": ["Heads", "Tails"]},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


def _bargaining_context() -> GameContext:
    payoffs = [
        Payoff(player="player_1", outcome="agreement", value=50.0),
        Payoff(player="player_2", outcome="agreement", value=50.0),
    ]
    return GameContext(
        raw_scenario="",
        players=[Player(id="player_1", label="P1"), Player(id="player_2", label="P2")],
        actions={"player_1": ["Accept", "Reject"], "player_2": ["Offer", "Withdraw"]},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
        outside_options={"player_1": 30.0, "player_2": 20.0},
    )


class TestSolverFactoryRouting:
    def test_routes_pd_to_matrix(self):
        factory = SolverFactory()
        solver = factory.get_solver(GameType.PRISONERS_DILEMMA)
        assert solver is not None
        assert solver.name == "Matrix Game Solver"

    def test_routes_zero_sum(self):
        factory = SolverFactory()
        solver = factory.get_solver(GameType.MATCHING_PENNIES)
        assert solver is not None
        assert solver.name == "Zero-Sum Solver"

    def test_routes_bargaining(self):
        factory = SolverFactory()
        solver = factory.get_solver(GameType.NASH_BARGAINING)
        assert solver is not None
        assert solver.name == "Bargaining Solver"

    def test_can_solve(self):
        factory = SolverFactory()
        assert factory.can_solve(GameType.PRISONERS_DILEMMA) is True
        assert factory.can_solve(GameType.MATCHING_PENNIES) is True
        assert factory.can_solve(GameType.NASH_BARGAINING) is True
        solver = factory.get_solver(GameType.BEER_QUICHE)
        assert solver is None
        assert factory.can_solve(GameType.BEER_QUICHE) is False

    def test_solve_delegates(self):
        factory = SolverFactory()
        context = _pd_context()
        result = factory.solve(context, GameType.PRISONERS_DILEMMA)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.strategies["player_1"] == "Defect"
        assert result.equilibrium.strategies["player_2"] == "Defect"
        assert result.solver_name == "Matrix Game Solver"


class TestSolveDelegatesFull:
    def test_solve_matching_pennies_via_factory(self):
        factory = SolverFactory()
        context = _matching_pennies_context()
        result = factory.solve(context, GameType.MATCHING_PENNIES)
        assert result.success
        assert result.equilibrium is not None
        assert result.solver_name == "Zero-Sum Solver"

    def test_solve_bargaining_via_factory(self):
        factory = SolverFactory()
        context = _bargaining_context()
        result = factory.solve(context, GameType.NASH_BARGAINING)
        assert result.success
        assert result.bargaining_solution is not None
        assert result.solver_name == "Bargaining Solver"

    def test_no_solver_returns_failed_result(self):
        factory = SolverFactory()
        context = _pd_context()
        result = factory.solve(context, GameType.BEER_QUICHE)
        assert result.success is False
        assert result.error_message is not None
        assert "No solver" in result.error_message or "BEER" in result.error_message.upper() or "beer" in result.error_message


class TestDefaultFactory:
    def test_default_factory_exists(self):
        assert default_factory is not None
        assert isinstance(default_factory, SolverFactory)

    def test_default_factory_routes_pd(self):
        solver = default_factory.get_solver(GameType.PRISONERS_DILEMMA)
        assert solver is not None
        assert solver.name == "Matrix Game Solver"
