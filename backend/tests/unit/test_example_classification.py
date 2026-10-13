"""
Regression tests: every frontend example scenario must classify to the right game type.

Fixtures in fixtures/example_contexts.json are real GameContext parses produced by the
production LLM (Qwen3-235B-Instruct-2507) for frontend/src/lib/scenario-examples.ts, so
these tests exercise the rule-based classifier on the exact shape the parser emits
(e.g. outcomes as action profiles like "Help, Skip").
"""

import json
from pathlib import Path

import pytest

from backend.src.core.analyzer import DISAMBIGUATION_THRESHOLD
from backend.src.game_theory.rules import GameClassifier, _classify_2x2_matrix

FIXTURES = json.loads(
    (Path(__file__).parent / "fixtures" / "example_contexts.json").read_text(encoding="utf-8")
)

# Expected types derived from each scenario's payoffs/structure, not its UI category label.
EXPECTED = {
    "friends-move": {"prisoners_dilemma"},            # T300 > R200 > P-50 > S-100
    "teammates-presentation": {"harmony"},            # R500 > T400, S100 > P0: preparing dominates
    "two-firms-pricing": {"prisoners_dilemma"},       # T15 > R10 > P6 > S5
    "couple-climate": {"prisoners_dilemma"},          # T12 > R8 > P3 > S2
    "roommate-couch": {"alternating_offers", "nash_bargaining"},
    "couple-gift-card": {"alternating_offers", "nash_bargaining"},
    "salary-negotiation": {"alternating_offers", "nash_bargaining", "ultimatum_game"},
    "vendor-contract": {"alternating_offers", "nash_bargaining"},
    "classmates-project": {"stackelberg"},            # second mover observes the first
    "entrant-incumbent": {"entry_deterrence"},
    "trust-game": {"trust_game"},
    "friends-weekend": {"repeated_prisoners_dilemma"},
    "gas-stations": {"repeated_prisoners_dilemma"},
    "roommates-internet": {"public_goods"},
    "classmates-volunteer": {"volunteer_dilemma"},
    "farmers-commons": {"public_goods", "tragedy_of_commons"},
    "job-signaling": {"job_market_signaling"},
    "cheap-talk-party": {"cheap_talk"},
    "first-price-auction": {"first_price_auction"},
    "second-price-auction": {"second_price_auction"},
    "all-pay-contest": {"all_pay_auction"},
    "three-friends-subscription": {"cost_sharing_game", "coalition_game"},
    "classmates-cost-share": {"cost_sharing_game", "coalition_game"},
    "coalition-joint-venture": {"coalition_game"},
}


def test_every_example_has_a_fixture():
    assert set(FIXTURES) == set(EXPECTED)


@pytest.mark.parametrize("example_id", sorted(EXPECTED))
def test_example_classifies_correctly_without_llm_disambiguation(example_id):
    result = GameClassifier().classify(FIXTURES[example_id])
    assert result.game_type.value in EXPECTED[example_id], result.reasoning
    # Above threshold -> deterministic; the non-deterministic LLM tie-breaker is not invoked
    assert result.confidence >= DISAMBIGUATION_THRESHOLD, (result.confidence, result.reasoning)


class TestClassify2x2Matrix:
    @staticmethod
    def _sym(R, S, T, P):
        """Symmetric game with action 0 = cooperate, 1 = defect."""
        u1 = [[R, S], [T, P]]
        u2 = [[R, T], [S, P]]
        return u1, u2

    def test_prisoners_dilemma(self):
        assert _classify_2x2_matrix(*self._sym(R=3, S=0, T=5, P=1)) == "pd"

    def test_chicken(self):
        assert _classify_2x2_matrix(*self._sym(R=3, S=1, T=5, P=0)) == "chicken"

    def test_stag_hunt(self):
        assert _classify_2x2_matrix(*self._sym(R=5, S=0, T=3, P=2)) == "stag_hunt"

    def test_harmony(self):
        assert _classify_2x2_matrix(*self._sym(R=500, S=100, T=400, P=0)) == "harmony"

    def test_action_order_does_not_matter(self):
        # Defect listed first: same PD, mirrored indices
        u1 = [[1, 5], [0, 3]]
        u2 = [[1, 0], [5, 3]]
        assert _classify_2x2_matrix(u1, u2) == "pd"

    def test_battle_of_sexes(self):
        u1 = [[3, 0], [0, 2]]
        u2 = [[2, 0], [0, 3]]
        assert _classify_2x2_matrix(u1, u2) == "battle_of_sexes"

    def test_matching_pennies(self):
        u1 = [[1, -1], [-1, 1]]
        u2 = [[-1, 1], [1, -1]]
        assert _classify_2x2_matrix(u1, u2) == "matching_pennies"
