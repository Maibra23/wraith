"""
Unit tests for PayoffMatrix.from_game_context outcome parsing.

Verifies index format, comma-separated, substring, and fuzzy matching
for ambiguous or variably formatted payoff descriptions.
"""

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Payoff, Player
from backend.src.solvers.payoff_matrix import PayoffMatrix, build_canonical_matrix
from backend.src.solvers.matrix import MatrixGameSolver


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

    def test_and_separator_builds_matrix(self):
        """Outcome format 'action1 and action2' (LLM may use 'and' instead of comma)."""
        payoffs = [
            Payoff(player="player_1", outcome="Cooperate and Cooperate", value=3.0),
            Payoff(player="player_2", outcome="Cooperate and Cooperate", value=3.0),
            Payoff(player="player_1", outcome="Defect and Cooperate", value=5.0),
            Payoff(player="player_2", outcome="Defect and Cooperate", value=0.0),
            Payoff(player="player_1", outcome="Cooperate and Defect", value=0.0),
            Payoff(player="player_2", outcome="Cooperate and Defect", value=5.0),
            Payoff(player="player_1", outcome="Defect and Defect", value=1.0),
            Payoff(player="player_2", outcome="Defect and Defect", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0 and matrix.payoffs[1][0, 0] == 3.0
        assert matrix.payoffs[0][1, 1] == 1.0 and matrix.payoffs[1][1, 1] == 1.0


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


class TestFromGameContextBothPattern:
    """Outcome uses 'Both X' or 'mutual X' phrasing (common LLM output)."""

    def test_both_cooperate_pattern(self):
        payoffs = [
            Payoff(player="player_1", outcome="Both Cooperate", value=3.0),
            Payoff(player="player_2", outcome="Both Cooperate", value=3.0),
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
        assert matrix.payoffs[0][1, 1] == 1.0

    def test_mutual_keyword(self):
        payoffs = [
            Payoff(player="player_1", outcome="Mutual cooperation", value=3.0),
            Payoff(player="player_2", outcome="Mutual cooperation", value=3.0),
            Payoff(player="player_1", outcome="Cooperate, Defect", value=0.0),
            Payoff(player="player_2", outcome="Cooperate, Defect", value=5.0),
            Payoff(player="player_1", outcome="Defect, Cooperate", value=5.0),
            Payoff(player="player_2", outcome="Defect, Cooperate", value=0.0),
            Payoff(player="player_1", outcome="Mutual defection", value=1.0),
            Payoff(player="player_2", outcome="Mutual defection", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0
        assert matrix.payoffs[0][1, 1] == 1.0


class TestFromGameContextVsSeparator:
    """LLM may use 'vs' as separator."""

    def test_vs_separator(self):
        payoffs = [
            Payoff(player="player_1", outcome="Cooperate vs Cooperate", value=3.0),
            Payoff(player="player_2", outcome="Cooperate vs Cooperate", value=3.0),
            Payoff(player="player_1", outcome="Defect vs Cooperate", value=5.0),
            Payoff(player="player_2", outcome="Defect vs Cooperate", value=0.0),
            Payoff(player="player_1", outcome="Cooperate vs Defect", value=0.0),
            Payoff(player="player_2", outcome="Cooperate vs Defect", value=5.0),
            Payoff(player="player_1", outcome="Defect vs Defect", value=1.0),
            Payoff(player="player_2", outcome="Defect vs Defect", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0
        assert matrix.payoffs[0][1, 0] == 5.0


class TestFromGameContextDescriptiveOutcomes:
    """LLM outputs verbose/descriptive outcome strings."""

    def test_verbose_descriptions(self):
        """Outcome strings with LLM filler like 'player chooses' or 'both select'."""
        payoffs = [
            Payoff(player="player_1", outcome="both players choose to keep prices high", value=5.0),
            Payoff(player="player_2", outcome="both players choose to keep prices high", value=5.0),
            Payoff(player="player_1", outcome="Cut prices, Keep prices high", value=8.0),
            Payoff(player="player_2", outcome="Cut prices, Keep prices high", value=1.0),
            Payoff(player="player_1", outcome="Keep prices high, Cut prices", value=1.0),
            Payoff(player="player_2", outcome="Keep prices high, Cut prices", value=8.0),
            Payoff(player="player_1", outcome="both cut prices", value=2.0),
            Payoff(player="player_2", outcome="both cut prices", value=2.0),
        ]
        ctx = _base_context(
            ["Keep prices high", "Cut prices"],
            ["Keep prices high", "Cut prices"],
            payoffs,
        )
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 5.0
        assert matrix.payoffs[0][1, 0] == 8.0
        assert matrix.payoffs[0][0, 1] == 1.0
        assert matrix.payoffs[0][1, 1] == 2.0


class TestFromGameContextPartialRecovery:
    """Partial matrix recovery when some payoffs are present."""

    def test_symmetric_mirror_recovery(self):
        """If one player has full payoffs but other is missing, mirror for symmetric game."""
        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=3.0),
            Payoff(player="player_1", outcome="0_1", value=0.0),
            Payoff(player="player_1", outcome="1_0", value=5.0),
            Payoff(player="player_1", outcome="1_1", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        # Player 1 payoffs should be as given
        assert matrix.payoffs[0][0, 0] == 3.0
        assert matrix.payoffs[0][0, 1] == 0.0
        # Player 2 payoffs should be transposed (symmetric assumption)
        assert matrix.payoffs[1][0, 0] == 3.0
        assert matrix.payoffs[1][1, 0] == 0.0

    def test_partial_fill_with_zeros(self):
        """If we have >50% coverage, fill remaining with 0.0."""
        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=3.0),
            Payoff(player="player_2", outcome="0_0", value=3.0),
            Payoff(player="player_1", outcome="0_1", value=0.0),
            Payoff(player="player_2", outcome="0_1", value=5.0),
            Payoff(player="player_1", outcome="1_0", value=5.0),
            Payoff(player="player_2", outcome="1_0", value=0.0),
            # Missing: 1_1 for both players (25% missing = 75% coverage)
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0
        # Missing cell filled with 0.0
        assert matrix.payoffs[0][1, 1] == 0.0
        assert matrix.payoffs[1][1, 1] == 0.0


class TestFromGameContextSlashSeparator:
    """LLM may use slash as separator."""

    def test_slash_separator(self):
        payoffs = [
            Payoff(player="player_1", outcome="Cooperate / Cooperate", value=3.0),
            Payoff(player="player_2", outcome="Cooperate / Cooperate", value=3.0),
            Payoff(player="player_1", outcome="Defect / Cooperate", value=5.0),
            Payoff(player="player_2", outcome="Defect / Cooperate", value=0.0),
            Payoff(player="player_1", outcome="Cooperate / Defect", value=0.0),
            Payoff(player="player_2", outcome="Cooperate / Defect", value=5.0),
            Payoff(player="player_1", outcome="Defect / Defect", value=1.0),
            Payoff(player="player_2", outcome="Defect / Defect", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        matrix = PayoffMatrix.from_game_context(ctx)
        assert matrix.shape == (2, 2)
        assert matrix.payoffs[0][0, 0] == 3.0
        assert matrix.payoffs[0][1, 0] == 5.0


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
        assert "incomplete" in str(exc_info.value).lower()

    def test_ambiguous_outcome_unrecognized_raises(self):
        payoffs = [
            Payoff(player="player_1", outcome="xyz", value=1.0),
            Payoff(player="player_2", outcome="xyz", value=1.0),
        ]
        ctx = _base_context(["Cooperate", "Defect"], ["Cooperate", "Defect"], payoffs)
        with pytest.raises(ValueError):
            PayoffMatrix.from_game_context(ctx)

    def test_diagnostic_error_message(self):
        """Error message should include actionable diagnostics."""
        payoffs = [
            Payoff(player="player_1", outcome="0_0", value=3.0),
            Payoff(player="player_2", outcome="0_0", value=3.0),
        ]
        ctx = _base_context(["A", "B"], ["A", "B"], payoffs)
        with pytest.raises(ValueError) as exc_info:
            PayoffMatrix.from_game_context(ctx)
        msg = str(exc_info.value)
        # Should include fill counts and action names
        assert "1/4" in msg or "filled" in msg.lower() or "Actions" in msg


class TestCanonicalFallback:
    """Canonical fallback when from_game_context fails (e.g. no payoffs at all)."""

    def test_canonical_pd_fallback(self):
        """Solver should use canonical PD payoffs when no payoffs provided."""
        ctx = _base_context(
            ["Keep prices high", "Cut prices"],
            ["Keep prices high", "Cut prices"],
            [],  # Empty payoffs!
        )
        result = MatrixGameSolver().solve(ctx, GameType.PRISONERS_DILEMMA)
        assert result.success is True
        assert result.equilibrium is not None
        assert "textbook" in (result.warnings[0] if result.warnings else "").lower() or len(result.warnings) > 0

    def test_canonical_chicken_fallback(self):
        """Solver should use canonical Chicken payoffs when payoffs missing."""
        ctx = _base_context(["Swerve", "Stay"], ["Swerve", "Stay"], [])
        result = MatrixGameSolver().solve(ctx, GameType.CHICKEN)
        assert result.success is True
        assert result.equilibrium is not None

    def test_canonical_matrix_uses_context_action_names(self):
        """Canonical fallback should use the action names from the context."""
        ctx = _base_context(
            ["Keep prices high", "Cut prices"],
            ["Keep prices high", "Cut prices"],
            [],
        )
        matrix = build_canonical_matrix("prisoners_dilemma", ctx)
        assert matrix is not None
        assert matrix.action_names[ctx.players[0].id] == ["Keep prices high", "Cut prices"]

    def test_canonical_returns_none_for_unknown_type(self):
        """build_canonical_matrix returns None for unknown game types."""
        ctx = _base_context(["A", "B"], ["A", "B"], [])
        result = build_canonical_matrix("nonexistent_game", ctx)
        assert result is None

    def test_solver_with_unparseable_outcomes_falls_back(self):
        """When outcomes are gibberish, solver falls back to canonical."""
        payoffs = [
            Payoff(player="player_1", outcome="xyzzy gibberish", value=99.0),
            Payoff(player="player_2", outcome="xyzzy gibberish", value=99.0),
        ]
        ctx = _base_context(
            ["Keep prices high", "Cut prices"],
            ["Keep prices high", "Cut prices"],
            payoffs,
        )
        result = MatrixGameSolver().solve(ctx, GameType.PRISONERS_DILEMMA)
        assert result.success is True
        assert result.equilibrium is not None
