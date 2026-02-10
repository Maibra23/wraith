"""
Unit tests for PayoffMatrix.from_game_context outcome parsing.

Verifies index format, comma-separated, substring, and fuzzy matching
for ambiguous or variably formatted payoff descriptions.
"""

import pytest

from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.payoff_matrix import PayoffMatrix


def _base_context(actions_p1, actions_p2, payoffs):
    return GameContext(
        raw_scenario="Test",
        players=[
            Player(id="player_1", label="P1"),
            Player(id="player_2", label="P2"),
        ],
        actions={"player_1": actions_p1, "player_2": actions_p2},
        payoffs=payoffs,
        timing="simultaneous",
        information="complete",
        confidence=0.9,
    )


class TestFromGameContextIndexFormat:
    """Outcome format: i_j (e.g. 0_1)."""

    def test_index_format_builds_matrix(self):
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
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0 and matrix.payoffs[1][0, 0] == 3.0
        assert matrix.payoffs[0][1, 1] == 1.0 and matrix.payoffs[1][1, 1] == 1.0


class TestFromGameContextCommaSeparated:
    """Outcome format: 'action_p1, action_p2'."""

    def test_comma_separated_exact_match(self):
        payoffs = [
            Payoff(player="player_1", outcome="Keep High, Keep High", value=5.0),
            Payoff(player="player_2", outcome="Keep High, Keep High", value=5.0),
            Payoff(player="player_1", outcome="Cut Price, Keep High", value=8.0),
            Payoff(player="player_2", outcome="Cut Price, Keep High", value=1.0),
            Payoff(player="player_1", outcome="Keep High, Cut Price", value=1.0),
            Payoff(player="player_2", outcome="Keep High, Cut Price", value=8.0),
            Payoff(player="player_1", outcome="Cut Price, Cut Price", value=2.0),
            Payoff(player="player_2", outcome="Cut Price, Cut Price", value=2.0),
        ]
        ctx = _base_context(
            ["Keep High", "Cut Price"],
            ["Keep High", "Cut Price"],
            payoffs,
        )
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 5.0
        assert matrix.payoffs[0][1, 0] == 8.0
        assert matrix.payoffs[0][0, 1] == 1.0
        assert matrix.payoffs[0][1, 1] == 2.0

    def test_comma_separated_case_insensitive(self):
        payoffs = [
            Payoff(player="player_1", outcome="swerve, swerve", value=0.0),
            Payoff(player="player_2", outcome="swerve, swerve", value=0.0),
            Payoff(player="player_1", outcome="Swerve, Stay", value=-1.0),
            Payoff(player="player_2", outcome="Swerve, Stay", value=1.0),
            Payoff(player="player_1", outcome="Stay, Swerve", value=1.0),
            Payoff(player="player_2", outcome="Stay, Swerve", value=-1.0),
            Payoff(player="player_1", outcome="Stay, Stay", value=-10.0),
            Payoff(player="player_2", outcome="Stay, Stay", value=-10.0),
        ]
        ctx = _base_context(["Swerve", "Stay"], ["Swerve", "Stay"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 1] == -1.0
        assert matrix.payoffs[0][1, 1] == -10.0


class TestFromGameContextSubstring:
    """Outcome contains both action names (substring match). (0,0) and (1,1) use substring; (0,1)/(1,0) use comma to avoid ambiguity."""

    def test_substring_both_actions_present(self):
        payoffs = [
            Payoff(player="player_1", outcome="When both Cooperate they get 3", value=3.0),
            Payoff(player="player_2", outcome="When both Cooperate they get 3", value=3.0),
            Payoff(player="player_1", outcome="Cooperate, Defect", value=0.0),
            Payoff(player="player_2", outcome="Cooperate, Defect", value=5.0),
            Payoff(player="player_1", outcome="Defect, Cooperate", value=5.0),
            Payoff(player="player_2", outcome="Defect, Cooperate", value=0.0),
            Payoff(player="player_1", outcome="Both Defect", value=1.0),
            Payoff(player="player_2", outcome="Both Defect", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0
        assert matrix.payoffs[0][1, 0] == 5.0
        assert matrix.payoffs[0][0, 1] == 0.0
        assert matrix.payoffs[0][1, 1] == 1.0


class TestFromGameContextFuzzy:
    """Fuzzy word matching (score >= 2) for ambiguous descriptions. (0,0)/(1,1) fuzzy; (0,1)/(1,0) comma."""

    def test_fuzzy_word_matching(self):
        payoffs = [
            Payoff(player="player_1", outcome="both choose High price", value=5.0),
            Payoff(player="player_2", outcome="both choose High price", value=5.0),
            Payoff(player="player_1", outcome="High price, Low price", value=1.0),
            Payoff(player="player_2", outcome="High price, Low price", value=8.0),
            Payoff(player="player_1", outcome="Low price, High price", value=8.0),
            Payoff(player="player_2", outcome="Low price, High price", value=1.0),
            Payoff(player="player_1", outcome="both Low price", value=2.0),
            Payoff(player="player_2", outcome="both Low price", value=2.0),
        ]
        ctx = _base_context(
            ["High price", "Low price"],
            ["High price", "Low price"],
            payoffs,
        )
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 5.0
        assert matrix.payoffs[0][1, 0] == 8.0
        assert matrix.payoffs[0][0, 1] == 1.0
        assert matrix.payoffs[0][1, 1] == 2.0


class TestFromGameContextEdgeCases:
    """Incomplete payoffs or unrecognized format raise."""

    def test_incomplete_payoffs_raise(self):
        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=3.0),
            Payoff(player="player_2", outcome="0_0", value=3.0),
        ]
        ctx = _base_context(["A", "B"], ["A", "B"], payoffs)
        with pytest.raises(ValueError) as exc_info:
            PayoffMatrix.from_game_context(ctx)
        assert "incomplete" in str(exc_info.value).lower() or "not recognized" in str(exc_info.value).lower()

    def test_ambiguous_outcome_unrecognized_raises(self):
        payoffs = [
            Payoff(player="player_1", outcome="xyz", value=1.0),
            Payoff(player="player_2", outcome="xyz", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        with pytest.raises(ValueError):
            PayoffMatrix.from_game_context(ctx)
