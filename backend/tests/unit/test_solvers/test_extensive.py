"""
Unit tests for extensive form solver (GameNode, GameTree, backward_induction, ExtensiveFormSolver).
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.extensive import (
    ExtensiveFormSolver,
    GameNode,
    GameTree,
    backward_induction,
)


class TestGameNode:
    def test_terminal_node(self):
        node = GameNode(player="terminal", payoffs={"P1": 3.0, "P2": 1.0})
        assert node.is_terminal is True
        assert node.children == {}
        assert node.payoffs == {"P1": 3.0, "P2": 1.0}

    def test_decision_node(self):
        child = GameNode(player="terminal", payoffs={"P1": 1.0, "P2": 2.0})
        node = GameNode(player="P1", children={"Left": child})
        assert node.is_terminal is False
        assert "Left" in node.children
        assert node.children["Left"].is_terminal


class TestBackwardInductionSimple:
    """2-node tree: root chooses Left or Right; Left gives (2, 1), Right gives (1, 2)."""

    def test_backward_induction_simple(self):
        left = GameNode(player="terminal", payoffs={"P1": 2.0, "P2": 1.0})
        right = GameNode(player="terminal", payoffs={"P1": 1.0, "P2": 2.0})
        root = GameNode(player="P1", children={"Left": left, "Right": right})
        tree = GameTree(root=root)
        strategies, payoffs = backward_induction(tree)
        assert strategies["P1"] == "Left"
        assert payoffs["P1"] == 2.0
        assert payoffs["P2"] == 1.0


class TestUltimatumGame:
    def test_ultimatum_game_subgame_perfect(self):
        tree = GameTree.from_ultimatum(100.0, "proposer", "responder")
        strategies, payoffs = backward_induction(tree)
        assert "proposer" in strategies
        assert "responder" in strategies
        assert strategies["proposer"] == "Offer 0"
        assert strategies["responder"] == "Accept"
        assert payoffs["proposer"] == 100.0
        assert payoffs["responder"] == 0.0

    def test_ultimatum_small_pie(self):
        tree = GameTree.from_ultimatum(10.0, "P1", "P2")
        strategies, payoffs = backward_induction(tree)
        assert strategies["P1"] == "Offer 0"
        assert strategies["P2"] == "Accept"
        assert payoffs["P1"] == 10.0
        assert payoffs["P2"] == 0.0


class TestStackelberg:
    def test_stackelberg_leader_first_follower_best_responds(self):
        def payoff_func(leader_action: str, follower_action: str):
            # Leader chooses High or Low; Follower chooses A or B.
            # Best response to High: A gives (3,1), B gives (2,0) -> follower picks A
            # Best response to Low: A gives (1,0), B gives (2,2) -> follower picks B
            payoffs = {
                ("High", "A"): {"leader": 3.0, "follower": 1.0},
                ("High", "B"): {"leader": 2.0, "follower": 0.0},
                ("Low", "A"): {"leader": 1.0, "follower": 0.0},
                ("Low", "B"): {"leader": 2.0, "follower": 2.0},
            }
            return payoffs.get((leader_action, follower_action), {"leader": 0.0, "follower": 0.0})

        tree = GameTree.from_stackelberg(
            "leader", "follower",
            ["High", "Low"], ["A", "B"],
            payoff_func,
        )
        strategies, payoffs = backward_induction(tree)
        assert strategies["leader"] == "High"
        assert strategies["follower"] == "A"
        assert payoffs["leader"] == 3.0
        assert payoffs["follower"] == 1.0


class TestExtensiveFormSolver:
    def test_solver_metadata(self):
        solver = ExtensiveFormSolver()
        assert solver.name == "Extensive Form Solver"
        assert GameType.ULTIMATUM_GAME in solver.supported_game_types
        assert GameType.STACKELBERG in solver.supported_game_types
        assert GameType.ENTRY_DETERRENCE in solver.supported_game_types
        assert solver.solution_concept.value == "subgame_perfect"

    def test_can_solve_sequential_only(self):
        solver = ExtensiveFormSolver()
        ctx_seq = GameContext(
            raw_scenario="",
            players=[Player(id="p1", label="P1"), Player(id="p2", label="P2")],
            actions={"p1": ["A"], "p2": ["B"]},
            payoffs=[],
            timing="sequential",
            information="complete",
            confidence=0.9,
        )
        ctx_sim = GameContext(
            raw_scenario="",
            players=[Player(id="p1", label="P1"), Player(id="p2", label="P2")],
            actions={"p1": ["A"], "p2": ["B"]},
            payoffs=[],
            timing="simultaneous",
            information="complete",
            confidence=0.9,
        )
        assert solver.can_solve(ctx_seq, GameType.ULTIMATUM_GAME) is True
        assert solver.can_solve(ctx_sim, GameType.ULTIMATUM_GAME) is False

    def test_solve_ultimatum_via_solver(self):
        solver = ExtensiveFormSolver()
        ctx = GameContext(
            raw_scenario="Ultimatum with 100 to split",
            players=[
                Player(id="proposer", label="Proposer"),
                Player(id="responder", label="Responder"),
            ],
            actions={
                "proposer": ["Offer 0", "Offer 1"],
                "responder": ["Accept", "Reject"],
            },
            payoffs=[],
            timing="sequential",
            information="complete",
            confidence=0.9,
        )
        result = solver.solve(ctx, GameType.ULTIMATUM_GAME)
        assert result.success
        assert result.equilibrium is not None
        assert result.equilibrium.equilibrium_type == "subgame_perfect"
        assert "proposer" in result.equilibrium.strategies
        assert "responder" in result.equilibrium.strategies
        assert result.equilibrium.strategies["responder"] == "Accept"
