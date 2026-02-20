"""
Tests for signaling game solver and visualization integration.

Validates that:
- ExtensiveFormSolver computes receiver_strategy_by_signal per signal
- edge_beliefs are populated for signaling game types
- visualization_builder emits belief_label on tree edges
- receiver_strategy_by_signal is used to highlight contingent equilibrium paths
"""

import pytest
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player, Payoff
from backend.src.solvers.extensive import ExtensiveFormSolver
from backend.src.api.visualization_builder import _build_game_tree_viz, _game_type_from_str
from backend.src.solvers.base import SolverResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _signaling_context(game_type_str: str) -> GameContext:
    """Minimal two-player signaling context for testing."""
    return GameContext(
        raw_scenario=f"Test {game_type_str} signaling game",
        players=[
            Player(id="player_1", label="Sender"),
            Player(id="player_2", label="Receiver"),
        ],
        actions={
            "player_1": ["Signal_A", "Signal_B"],
            "player_2": ["Accept", "Reject"],
        },
        payoffs=[
            Payoff(player="player_1", outcome="Signal_A,Accept", value=5.0),
            Payoff(player="player_2", outcome="Signal_A,Accept", value=3.0),
            Payoff(player="player_1", outcome="Signal_A,Reject", value=0.0),
            Payoff(player="player_2", outcome="Signal_A,Reject", value=1.0),
            Payoff(player="player_1", outcome="Signal_B,Accept", value=3.0),
            Payoff(player="player_2", outcome="Signal_B,Accept", value=1.0),
            Payoff(player="player_1", outcome="Signal_B,Reject", value=1.0),
            Payoff(player="player_2", outcome="Signal_B,Reject", value=2.0),
        ],
        timing="sequential",
        information="asymmetric",
        confidence=0.9,
    )


# ---------------------------------------------------------------------------
# Solver tests
# ---------------------------------------------------------------------------

def test_beer_quiche_solver_has_receiver_strategy_by_signal():
    """ExtensiveFormSolver must populate receiver_strategy_by_signal for beer_quiche."""
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("beer_quiche")
    result = solver.solve(ctx, GameType.BEER_QUICHE)

    assert result.success is True
    assert result.equilibrium is not None
    rbs = result.equilibrium.receiver_strategy_by_signal
    assert rbs is not None, "receiver_strategy_by_signal must be populated for signaling games"
    # Must have an entry for each sender action
    for action in ctx.actions["player_1"]:
        assert action in rbs, f"Missing receiver strategy for signal '{action}'"


def test_job_market_signaling_receiver_per_signal():
    """ExtensiveFormSolver must compute per-signal receiver strategies for job_market_signaling."""
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("job_market_signaling")
    result = solver.solve(ctx, GameType.JOB_MARKET_SIGNALING)

    assert result.success is True
    assert result.equilibrium is not None
    rbs = result.equilibrium.receiver_strategy_by_signal
    assert rbs is not None
    # All receiver actions must be valid actions for player_2
    valid_actions = set(ctx.actions["player_2"])
    for signal, action in rbs.items():
        assert action in valid_actions, (
            f"Receiver strategy '{action}' for signal '{signal}' is not a valid action"
        )


def test_cheap_talk_solver_receiver_strategy_by_signal():
    """ExtensiveFormSolver must compute per-signal receiver strategies for cheap_talk."""
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("cheap_talk")
    result = solver.solve(ctx, GameType.CHEAP_TALK)

    assert result.success is True
    assert result.equilibrium is not None
    rbs = result.equilibrium.receiver_strategy_by_signal
    assert rbs is not None
    assert len(rbs) == len(ctx.actions["player_1"])


def test_signaling_game_tree_viz_uses_receiver_strategy_by_signal():
    """
    visualization_builder must highlight receiver edges per signal (contingent strategy),
    not use a single global receiver action across all signal branches.
    """
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("beer_quiche")
    solver_result = solver.solve(ctx, GameType.BEER_QUICHE)
    assert solver_result.success

    viz = _build_game_tree_viz(ctx, solver_result, "beer_quiche")
    assert viz.type == "game_tree"

    edges = viz.data.get("edges", [])
    receiver_edges = [e for e in edges if e.get("from", "").startswith("n")]

    # Each receiver edge must reflect the contingent equilibrium for its branch,
    # not the same global action for all branches.
    eq_receiver_edges = [e for e in receiver_edges if e.get("is_equilibrium_path")]
    # There should be at least one highlighted receiver edge (the equilibrium response)
    assert len(eq_receiver_edges) >= 1, "No receiver equilibrium path highlighted"

    # Verify is_equilibrium_path differs across branches (contingent, not global)
    # If receiver_strategy_by_signal is used, only the correct branch per signal is highlighted.
    all_receiver_marked = all(e.get("is_equilibrium_path") for e in receiver_edges)
    assert not all_receiver_marked, (
        "All receiver edges are highlighted — contingent strategy not being applied"
    )


def test_beer_quiche_visualization_has_belief_labels():
    """
    Game tree edges from sender node must carry belief_label and belief_probability
    for signaling games.
    """
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("beer_quiche")
    solver_result = solver.solve(ctx, GameType.BEER_QUICHE)
    assert solver_result.success

    viz = _build_game_tree_viz(ctx, solver_result, "beer_quiche")
    edges = viz.data.get("edges", [])

    # Sender edges (from root to receiver decision nodes) must have belief_label
    sender_edges = [e for e in edges if e.get("from") == "root"]
    assert len(sender_edges) > 0, "No sender edges found"

    for edge in sender_edges:
        assert "belief_label" in edge, (
            f"Sender edge '{edge.get('action')}' missing belief_label"
        )
        assert "belief_probability" in edge, (
            f"Sender edge '{edge.get('action')}' missing belief_probability"
        )
        prob = edge["belief_probability"]
        assert 0.0 <= prob <= 1.0, f"belief_probability {prob} out of [0, 1]"
