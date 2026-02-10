"""Unit tests for visualization_builder (priority and category ordering)."""
import pytest
from backend.src.api.visualization_builder import build_visualizations
from backend.src.models.game import GameContext, Player


def _minimal_context():
    return GameContext(
        players=[Player(id="p1", label="P1"), Player(id="p2", label="P2")],
        actions={"p1": ["A", "B"], "p2": ["X", "Y"]},
        payoffs=[],
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


class _Sol:
    def __init__(self, strategies=None, payoffs=None, pure=True):
        s = strategies or {"p1": "A", "p2": "X"}
        p = payoffs or {"p1": 1.0, "p2": 2.0}
        class Eq:
            strategies = s
            payoffs = p
            is_pure_strategy = pure
        self.equilibrium = Eq()


def test_classic_2x2_priority_order():
    ctx = _minimal_context()
    vizs = build_visualizations("prisoners_dilemma", ctx, _Sol())
    types = [v.type for v in vizs]
    priorities = [v.priority for v in vizs]
    assert "matrix" in types
    assert priorities[0] == "primary"
    assert types[0] == "matrix"
    primary = [v for v in vizs if v.priority == "primary"]
    assert len(primary) == 1
    assert primary[0].type == "matrix"


def test_repeated_no_bar():
    ctx = _minimal_context()
    vizs = build_visualizations("repeated_prisoners_dilemma", ctx, _Sol())
    types = [v.type for v in vizs]
    assert "timeline" in types
    assert types[0] == "timeline"
    assert types[1] == "matrix"
    assert "bar" not in types


def test_cooperative_shapley_primary_bar_advanced():
    ctx = _minimal_context()
    vizs = build_visualizations("coalition_game", ctx, _Sol())
    types = [v.type for v in vizs]
    priorities = [v.priority for v in vizs]
    assert types[0] == "shapley_breakdown"
    assert priorities[0] == "primary"
    bars = [v for v in vizs if v.type == "bar"]
    if bars:
        assert bars[0].priority == "advanced"


def test_visualization_has_priority_field():
    ctx = _minimal_context()
    vizs = build_visualizations("prisoners_dilemma", ctx, _Sol())
    for v in vizs:
        assert hasattr(v, "priority")
        assert v.priority in ("primary", "secondary", "advanced")
