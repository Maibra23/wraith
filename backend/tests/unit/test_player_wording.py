"""
Sentences and labels that name a player: "You" takes second-person grammar, a bidder's value is
not called a fallback, and internal ids such as player_1 never reach the user.
"""

import pytest

from backend.src.api.reading import build_reading
from backend.src.api.visualization_builder import build_visualizations
from backend.src.core.analyzer import Analyzer
from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext
from backend.src.solvers.bargaining import BargainingSolver
from backend.src.solvers.extensive import ExtensiveFormSolver
from backend.src.solvers.signaling import SignalingSolver
from backend.src.utils.player_names import possessive, subject, verb_for


def _ctx(labels, **fields):
    return GameContext.model_validate({
        "raw_scenario": "A test scenario.",
        "players": [{"id": f"player_{i}", "label": label} for i, label in enumerate(labels, 1)],
        "actions": {f"player_{i}": ["Take part"] for i in range(1, len(labels) + 1)},
        "timing": "simultaneous", "information": "complete", "confidence": 0.9, **fields,
    })


def _labels(context, game_type=None):
    return [(e.group, e.label) for e in build_reading(context, game_type=game_type).entries]


@pytest.mark.parametrize("name", ["You", "you", " You ", "You (buyer)"])
def test_you_takes_second_person(name):
    assert (subject(name), possessive(name), possessive(name, start=True)) == ("you", "your", "Your")
    assert [verb_for(name, v) for v in ("pays", "is", "has", "does")] == ["pay", "are", "have", "do"]


@pytest.mark.parametrize("name", ["Sam", "Young", "You and Sam"])
def test_other_names_take_third_person(name):
    assert (subject(name), possessive(name), verb_for(name, "pays")) == (name, f"{name}'s", "pays")


class TestOutsideOptions:
    context = _ctx(["You", "Rival"], outside_options={"player_1": 450.0, "player_2": 300.0})

    def _slider_labels(self, game_type):
        params = Analyzer._generate_fallback_parameters(Analyzer, self.context, game_type, None)
        return [p["label"] for p in params if p["parameter"].startswith("outside_options.")]

    @pytest.mark.parametrize("game_type", ["first_price_auction", GameType.FIRST_PRICE_AUCTION])
    def test_auction_value_is_what_winning_is_worth(self, game_type):
        assert _labels(self.context, game_type) == [
            ("What winning is worth", "You"), ("What winning is worth", "Rival")]
        assert self._slider_labels(game_type) == ["What winning is worth to you", "What winning is worth to Rival"]

    @pytest.mark.parametrize("game_type", ["nash_bargaining", None])
    def test_negotiation_keeps_the_fallback(self, game_type):
        assert _labels(self.context, game_type) == [
            ("Fallback if there is no deal", "You"), ("Fallback if there is no deal", "Rival")]
        assert self._slider_labels(game_type) == ["What you get with no deal", "What Rival gets with no deal"]

    @pytest.mark.parametrize("game_type", [GameType.NASH_BARGAINING, GameType.GRIM_TRIGGER, GameType.CHICKEN])
    def test_no_slider_without_a_number_the_solver_uses(self, game_type):
        params = Analyzer._generate_fallback_parameters(Analyzer, _ctx(["You", "Rival"]), game_type, None)
        assert params == []

    def test_positive_payoff_is_the_value_so_the_option_stays_a_fallback(self):
        context = _ctx(["You", "Rival"], outside_options={"player_1": 5.0},
                       payoffs=[{"player": "player_1", "outcome": "win", "value": 450}])
        assert ("Fallback if there is no deal", "You") in _labels(context, "first_price_auction")


def test_coalitions_are_listed_by_name():
    context = _ctx(["You", "Maya", "Sam"], payoffs=[
        {"player": "player_2", "outcome": "player_2", "value": 1},
        {"player": "player_2", "outcome": "player_1,player_2,player_3", "value": 2},
        {"player": "player_1", "outcome": "player_2, player_3", "value": 3},
    ])
    assert [label for _, label in _labels(context)] == [
        "Maya alone", "Maya with you and Sam", "You when: Maya and Sam"]


@pytest.mark.parametrize("buyer, seller, expected", [
    ("You (buyer)", "Seller", ["The most you (buyer) would pay", "The least Seller would accept"]),
    ("Ana", "You", ["The most Ana (buyer) would pay", "The least you (seller) would accept"]),
])
def test_price_limits_name_the_role_once(buyer, seller, expected):
    context = _ctx([buyer, seller], price_negotiation={
        "buyer": "player_1", "seller": "player_2", "buyer_max": 100, "seller_min": 80})
    assert [label for group, label in _labels(context) if group == "Price limits"] == expected


def test_price_deal_sentences():
    limits = {"buyer": "player_1", "seller": "player_2"}
    deal = _ctx(["You (buyer)", "Ana"], price_negotiation={**limits, "buyer_max": 100, "seller_min": 80})
    terms = BargainingSolver().solve(deal, GameType.NASH_BARGAINING).bargaining_solution.terms
    assert "90: you would pay at most 100 and Ana would accept" in terms
    no_deal = _ctx(["Ana", "You"], price_negotiation={**limits, "buyer_max": 80, "seller_min": 100})
    terms = BargainingSolver().solve(no_deal, GameType.NASH_BARGAINING).bargaining_solution.terms
    assert "Ana will pay at most 80, but you need at least 100" in terms


def _two_by_two(labels, actions, cells, **fields):
    outcomes = [f"{a}, {b}" for a in actions[0] for b in actions[1]]
    payoffs = [{"player": f"player_{i}", "outcome": o, "value": v}
               for o, pair in zip(outcomes, cells) for i, v in enumerate(pair, 1)]
    return _ctx(labels, actions={"player_1": actions[0], "player_2": actions[1]}, payoffs=payoffs, **fields)


def test_move_order_sentences():
    cells = [(3, 1), (0, 0), (1, 2), (1, 0)]
    context = _two_by_two(["You", "Shop"], (["Enter", "Stay out"], ["Share", "Fight"]), cells, timing="sequential")
    result = ExtensiveFormSolver().solve(context, GameType.STACKELBERG)
    note = result.equilibrium.stability_explanation
    assert "Shop's best reply to each move" in note
    assert "your options pay" in note and "so you play 'Enter'" in note
    tree = next(v for v in build_visualizations("stackelberg", context, result) if v.type == "game_tree")
    assert tree.description.startswith("You move first, then Shop responds. Solid lines mark Shop's best reply")

    context.players[0].label, context.players[1].label = "Shop", "You"
    result = ExtensiveFormSolver().solve(context, GameType.STACKELBERG)
    assert "Your best reply to each move" in result.equilibrium.stability_explanation
    tree = next(v for v in build_visualizations("stackelberg", context, result) if v.type == "game_tree")
    assert tree.description.startswith("Shop moves first, then you respond. Solid lines mark your best reply")


def test_repeated_game_chart_says_your():
    context = _two_by_two(["You", "Sam"], (["Help", "Skip"], ["Help", "Skip"]), [(3, 3), (0, 5), (5, 0), (1, 1)])
    chart = next(v for v in build_visualizations("repeated_prisoners_dilemma", context, None) if v.type == "timeline")
    assert chart.description.startswith("Your running total under three paths")


def test_hidden_information_sentences():
    payoffs = [
        {"type": t, "message": m, "response": r, "sender": match, "receiver": match}
        for t, good in (("Good", "Go"), ("Bad", "Stay")) for m in ("Say good", "Say bad") for r in ("Go", "Stay")
        for match in [10.0 if r == good else 0.0]
    ]
    context = _ctx(
        ["You", "Jordan"], timing="sequential", information="asymmetric",
        actions={"player_1": ["Say good", "Say bad"], "player_2": ["Go", "Stay"]},
        signaling={"sender": "player_1", "receiver": "player_2", "payoffs": payoffs,
                   "types": [{"name": "Good", "prior": 0.5}, {"name": "Bad", "prior": 0.5}]},
    )
    assert [label for _, label in _labels(context) if label.endswith("message 'Say good', response 'Go'")] == [
        f"{who} payoff when type '{t}', message 'Say good', response 'Go'"
        for t in ("Good", "Bad") for who in ("Your", "Jordan's")]
    result = SignalingSolver().solve(context, GameType.CHEAP_TALK)
    assert "None of your types gains" in result.equilibrium.stability_explanation
    tree = next(v for v in build_visualizations("cheap_talk", context, result) if v.type == "game_tree")
    assert tree.description.startswith("Chance decides your type; you pick a message; Jordan sees only the message.")
