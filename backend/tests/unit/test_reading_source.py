"""Every number shown under "Check our reading" says whether it is written in the scenario."""

from backend.src.api.reading import build_reading
from backend.src.models.game import GameContext

PLAYERS = [{"id": "player_1", "label": "You"}, {"id": "player_2", "label": "Sam"}]
ACTIONS = {"player_1": ["Help", "Skip"], "player_2": ["Help", "Skip"]}


def _sources(scenario: str, values: list[float]) -> list[str]:
    outcomes = ["Help, Help", "Help, Skip", "Skip, Help", "Skip, Skip"]
    payoffs = [{"player": "player_1", "outcome": o, "value": v} for o, v in zip(outcomes, values)]
    context = GameContext.model_validate(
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
    return [e.source for e in build_reading(context).entries]


def test_ranked_outcomes_are_inferred():
    assert set(_sources("Best is getting help, worst is helping alone.", [7, 0, 10, 4])) == {"inferred"}


def test_written_numbers_come_from_the_text():
    text = "If neither discounts we each make $3,000, both 2000. Alone I make $4,000.50 or lose 40."
    assert _sources(text, [3000, 4000.5, -40, 2000]) == ["text"] * 4


def test_a_scenario_can_have_both():
    assert _sources("Both helping is worth 7 to me.", [7, 0, 10, 4]) == ["text", "inferred", "inferred", "inferred"]
