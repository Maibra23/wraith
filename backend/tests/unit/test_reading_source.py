"""Every number shown under "Check our reading" says whether it is written in the scenario."""

from backend.src.api.reading import _numbers_in, build_reading, changed_entries
from backend.src.models.game import GameContext

PLAYERS = [{"id": "player_1", "label": "You"}, {"id": "player_2", "label": "Sam"}]
ACTIONS = {"player_1": ["Help", "Skip"], "player_2": ["Help", "Skip"]}


def _context(scenario: str, values: list[float]) -> GameContext:
    outcomes = ["Help, Help", "Help, Skip", "Skip, Help", "Skip, Skip"]
    payoffs = [{"player": "player_1", "outcome": o, "value": v} for o, v in zip(outcomes, values)]
    return GameContext.model_validate(
        {
            "raw_scenario": scenario,
            "players": PLAYERS,
            "actions": ACTIONS,
            "payoffs": payoffs,
            "timing": "simultaneous",
            "information": "complete",
            "confidence": 0.9,
        }
    )


def _sources(scenario: str, values: list[float]) -> list[str]:
    return [e.source for e in build_reading(_context(scenario, values)).entries]


def test_ranked_outcomes_are_inferred():
    assert set(_sources("Best is getting help, worst is helping alone.", [7, 0, 10, 4])) == {"inferred"}


def test_written_numbers_come_from_the_text():
    text = "If neither discounts we each make $3,000, both 2000. Alone I make $4,000.50 or lose 40."
    assert _sources(text, [3000, 4000.5, -40, 2000]) == ["text"] * 4


def test_a_scenario_can_have_both():
    assert _sources("Both helping is worth 7 to me.", [7, 0, 10, 4]) == ["text", "inferred", "inferred", "inferred"]


def test_scaled_amounts_come_from_the_text():
    text = "We keep $200k, they pay 1.5 million, a third pays 2M and there is a 30% chance."
    assert {200_000, 1_500_000, 2_000_000, 0.3} <= _numbers_in(text)


def test_amounts_written_in_words_come_from_the_text():
    text = "I would get five dollars, twenty-five for Sam, or two hundred and fifty thousand together."
    assert {5, 25, 250_000} <= _numbers_in(text)
    assert _numbers_in("Between five and ten") == {5, 10}


def test_digits_that_are_not_amounts_are_ignored():
    text = "In Q3 our B2B team meets at 9am or 10:30 on the 4th, if one of us can."
    assert _numbers_in(text) == set()


def test_numbers_the_user_changed_say_so():
    before = _context("Both helping is worth 7 to me.", [7, 0, 10, 4])
    after = _context("Both helping is worth 7 to me.", [7, 2, 10, 4])
    changed = changed_entries(before, after)
    assert [e.source for e in build_reading(after, changed).entries] == ["text", "changed", "inferred", "inferred"]
