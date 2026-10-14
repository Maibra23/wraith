"""
Tests for signaling game solver and visualization integration.

Validates that:
- ExtensiveFormSolver computes receiver_strategy_by_signal per signal
- beliefs are shown only when the parse describes sender types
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


def test_signaling_tree_without_types_shows_no_invented_beliefs():
    """
    Without sender types there is nothing to hold beliefs about, so message edges must not
    carry belief labels (the old tree showed 100% / uniform 'beliefs' over messages).
    """
    solver = ExtensiveFormSolver()
    ctx = _signaling_context("beer_quiche")
    solver_result = solver.solve(ctx, GameType.BEER_QUICHE)
    viz = _build_game_tree_viz(ctx, solver_result, "beer_quiche")
    sender_edges = [e for e in viz.data.get("edges", []) if e.get("from") == "root"]
    assert sender_edges
    assert all(not e.get("belief_label") for e in sender_edges)


def test_signaling_tree_with_types_shows_bayesian_beliefs():
    """With sender types, each message edge shows the receiver's posterior over types."""
    from backend.src.models.game import SignalingStructure, SignalPayoff, SignalType
    from backend.src.solvers.factory import SolverFactory

    rows = [
        ("High", "Certify", "High wage", 70, 20), ("High", "Certify", "Low wage", 30, 0),
        ("High", "Skip", "High wage", 100, 20), ("High", "Skip", "Low wage", 60, 0),
        ("Low", "Certify", "High wage", 30, -40), ("Low", "Certify", "Low wage", -10, 0),
        ("Low", "Skip", "High wage", 100, -40), ("Low", "Skip", "Low wage", 60, 0),
    ]
    ctx = GameContext(
        raw_scenario="Candidates may certify before an employer sets a wage.",
        players=[Player(id="player_1", label="Candidate"), Player(id="player_2", label="Employer")],
        actions={"player_1": ["Certify", "Skip"], "player_2": ["High wage", "Low wage"]},
        timing="sequential", information="asymmetric", confidence=0.9,
        signaling=SignalingStructure(
            sender="player_1", receiver="player_2",
            types=[SignalType(name="High", prior=0.5), SignalType(name="Low", prior=0.5)],
            payoffs=[SignalPayoff(type=t, message=m, response=r, sender=a, receiver=b) for t, m, r, a, b in rows],
        ),
    )
    result = SolverFactory().solve(ctx, GameType.JOB_MARKET_SIGNALING)
    viz = _build_game_tree_viz(ctx, result, "job_market_signaling")
    edges = viz.data["edges"]
    chance = [e for e in edges if e["from"] == "root"]
    assert {e["action"] for e in chance} == {"High", "Low"}
    assert all(e["probability"] == 0.5 for e in chance)
    certify = [e for e in edges if e["action"] == "Certify"]
    assert all("High 100%" in e["belief_label"] for e in certify)
    # Each type's equilibrium play is on the highlighted path
    on_path = {(e["from"], e["action"]) for e in edges if e.get("is_equilibrium_path")}
    assert any(a == "Certify" for _, a in on_path) and any(a == "Skip" for _, a in on_path)
    assert viz.data["payoff_order"] == ["Candidate", "Employer"]

