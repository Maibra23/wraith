"""
Texts that a real run read or explained wrongly. Each context is what the language model returned
for the text; everything after the reading runs for real, and the explanation prompt is kept.
"""

import asyncio
import itertools
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from backend.src.api.reading import build_reading, drop_invented_zeros
from backend.src.api.routes.analyze import _format_response
from backend.src.core.analyzer import Analyzer
from backend.src.game_theory.definitions import GameType
from backend.src.llm.service import LLMService, _solution_text
from backend.src.models.game import GameContext
from backend.src.solvers.auction import extract_valuations
from backend.src.solvers.factory import SolverFactory
from backend.src.solvers.nplayer import payoff_source
from backend.src.utils.session import SessionStore
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier

FIXTURES = json.loads((Path(__file__).parent / "fixtures/example_contexts.json").read_text(encoding="utf-8"))
P1, P2, P3 = "player_1", "player_2", "player_3"


class SavedReading:
    """Stands in for the language model and keeps what the explanation is asked with."""

    def __init__(self, context):
        self.context = context
        self.explained = None

    async def parse_scenario(self, scenario):
        return self.context

    async def surface_assumptions(self, context, result):
        return {"critical_assumptions": [], "adjustable_parameters": []}

    async def explain_solution(self, context, game_type, solution, assumptions, pipeline_summary="", visuals=None):
        self.explained = {"solution": _solution_text(solution), "visuals": visuals}
        return "## Situation Summary\nText."

    async def disambiguate_classification(self, *args):
        raise AssertionError("the rules must be sure enough to skip the AI tie-breaker")


def reading_of(text, names, **fields):
    ids = [P1, P2, P3][:len(names)]
    return GameContext.model_validate({
        "raw_scenario": text,
        "players": [{"id": i, "label": n} for i, n in zip(ids, names)],
        **{"timing": "simultaneous", "information": "complete", "confidence": 0.9, **fields},
    })


def analyze(context):
    llm = SavedReading(context)
    store = SessionStore()
    analyzer = Analyzer(llm, SolverFactory(), EquilibriumVerifier(), session_store=store)
    result = asyncio.run(analyzer.analyze(context.raw_scenario))
    assert result.success, result.error_message
    store.save(result)
    return analyzer, result, llm


def respond(result):
    return asyncio.run(_format_response(result))


def table_of(names, actions, value):
    """All outcomes of a game, with `value(profile, i)` as the payoff of player i."""
    ids = [P1, P2, P3][:len(names)]
    return [
        {"player": p, "outcome": ", ".join(profile), "value": value(profile, i)}
        for profile in itertools.product(*[actions] * len(names)) for i, p in enumerate(ids)
    ]


# --- A sale with two price limits is a negotiation, not a final offer ------------------------

MOTORBIKE = ("I am selling my motorbike. I will not go below $3,200 and I know the buyer can pay up to "
             "$4,000. What price should we agree on?")


def motorbike(text=MOTORBIKE, timing="simultaneous"):
    return reading_of(
        text, ("You (seller)", "Buyer"),
        actions={P1: ["Offer", "Reject"], P2: ["Offer", "Reject"]}, payoffs=[],
        price_negotiation={"buyer": P2, "seller": P1, "buyer_max": 4000, "seller_min": 3200},
        # The parse repeats the limits as fallbacks; the solver does not use them
        outside_options={P1: 3200, P2: 4000}, timing=timing,
    )


def test_two_price_limits_are_bargained_to_the_middle():
    _, result, _ = analyze(motorbike())
    assert "bargaining" in result.classification.primary_classification
    response = respond(result)
    assert "Agreement at about 3,600" in response.solution.expected_outcome
    assert "Both parties gain" in response.solution.expected_outcome
    assert [(e.id, e.label) for e in response.reading.entries] == [
        ("PB", "The most Buyer would pay"), ("PS", "The least you (seller) would accept"),
    ]


def test_a_final_offer_is_still_an_ultimatum_and_says_who_gets_the_gain():
    _, result, _ = analyze(motorbike(MOTORBIKE + " It is my final offer, take it or leave it.", "sequential"))
    assert result.classification.primary_classification == "ultimatum_game"
    outcome = respond(result).solution.expected_outcome
    assert "all of it" in outcome and "Both parties gain" not in outcome


# --- An auction is solved from what winning is worth, never from made-up bids ----------------

PITCH = ("My company and two others are each preparing a pitch for the same $100,000 contract. Whatever we "
         "spend on our pitch is gone whether we win or not, and the client picks the pitch that had the most "
         "spent on it. Winning is worth the full $100,000 to each of us. How much should we spend?")
COMPANIES = ("My Company", "Other Company 1", "Other Company 2")


def pitch():
    spend = ["Spend high", "Spend low"]
    return reading_of(
        PITCH, COMPANIES, actions=dict.fromkeys((P1, P2, P3), spend),
        payoffs=table_of(COMPANIES, spend, lambda profile, i: -1 if profile[i] == spend[0] else 0),
        outside_options=dict.fromkeys((P1, P2, P3), 100_000),
    )


def test_made_up_bids_leave_the_reading_of_an_auction():
    _, result, _ = analyze(pitch())
    assert result.classification.primary_classification == "all_pay_auction"
    reading = respond(result).reading
    assert [e.value for e in reading.entries] == [100_000] * 3
    assert reading.table is None and reading.matrix is None


def test_a_made_up_bid_does_not_lower_the_value_of_the_prize():
    context = pitch()
    spend = context.actions[P1]
    context.outside_options = None
    context.payoffs = reading_of(PITCH, COMPANIES, actions=context.actions, payoffs=table_of(
        COMPANIES, spend, lambda profile, i: 90_000 if profile[i] == spend[0] else -10_000)).payoffs
    analyzer, result, _ = analyze(context)
    reading = respond(result).reading
    assert [(e.value, e.source) for e in reading.entries] == [(100_000, "text")] * 3
    # A value the user sets is not in the text either, and it stays
    again = asyncio.run(analyzer.correct_reading(result.session_id, {reading.entries[0].id: 90_000}))
    assert respond(again).reading.entries[0].value == 90_000


@pytest.mark.parametrize("text, values", [
    ("The contract is worth $90,000 to us and $80,000 to Delta.", {P1: 90_000, P2: 80_000}),
    ("The contract is worth $90,000 to both of us.", {P1: 90_000, P2: 90_000}),
])
def test_a_value_to_us_is_read(text, values):
    assert extract_valuations(reading_of(text, ("My firm", "Delta"), actions={})) == values


def test_an_auction_does_not_warn_about_payoffs_it_never_uses():
    note = "The text gives no amount for Rival in the case 'High, Low', so the calculation uses nothing (0)."
    for context, kept in ((pitch(), False), (cafes(), True)):
        context.coercion_warnings = [note, "Another note."]
        _, result, _ = analyze(context)
        warnings = respond(result).warnings
        assert (note in warnings) is kept
        assert "Another note." in warnings


def test_the_explanation_is_told_what_the_auction_numbers_mean():
    _, _, llm = analyze(pitch())
    facts = json.loads(llm.explained["solution"])["solution"]
    assert "payoffs" not in facts
    assert facts["average_bids"][P1] == pytest.approx(100_000 / 3)
    assert facts["average_gain_after_paying"][P1] == pytest.approx(0)


def test_a_corrected_value_keeps_the_auction_type():
    analyzer, result, _ = analyze(pitch())
    entry = respond(result).reading.entries[0]
    again = asyncio.run(analyzer.correct_reading(result.session_id, {entry.id: 90_000}))
    assert again.success, again.error_message
    assert again.classification.primary_classification == "all_pay_auction"


# --- A number the text leaves out stays missing, also when the parse wrote 0 for it ----------

SALE, NORMAL = "Run a sale", "Keep normal prices"
SHOPS = ("My shop and the shop next door each choose to run a sale or keep normal prices. If we both run a sale "
         "we each make $2,000. If we both keep normal prices we each make $5,000. If I run a sale and they do "
         "not, I make $6,000. What should I do?")


def shops(text=SHOPS):
    pays = [(P1, SALE, SALE, 2000), (P2, SALE, SALE, 2000), (P1, NORMAL, NORMAL, 5000), (P2, NORMAL, NORMAL, 5000),
            (P1, SALE, NORMAL, 6000), (P2, SALE, NORMAL, 0)]
    return reading_of(
        text, ("My Shop", "Shop Next Door"), actions=dict.fromkeys((P1, P2), [SALE, NORMAL]),
        payoffs=[{"player": p, "outcome": f"{a}, {b}", "value": v} for p, a, b, v in pays],
    )


def test_a_zero_the_text_never_gives_is_dropped_and_shown_as_missing():
    context = shops()
    drop_invented_zeros(context)
    assert 0 not in [p.value for p in context.payoffs] and len(context.payoffs) == 5
    reading = build_reading(context, game_type="prisoners_dilemma", solved_exactly=False)
    missing = [e for e in reading.entries if e.source == "missing"]
    assert len(missing) == 3 and all(e.value is None for e in missing)
    assert len(reading.table.rows) == 4


def test_a_zero_the_text_does_give_is_kept():
    context = shops(SHOPS.replace("I make $6,000.", "I make $6,000 and they make nothing."))
    drop_invented_zeros(context)
    assert [p.value for p in context.payoffs].count(0) == 1


@pytest.mark.parametrize("name", ["coffee-truck", "friends-move", "roommate-couch", "friend-business", "all-pay-contest"])
def test_zeros_of_the_saved_readings_are_kept(name):
    context = GameContext(**FIXTURES[name].get("context", FIXTURES[name]))
    before = list(context.payoffs)
    drop_invented_zeros(context)
    assert context.payoffs == before


# --- Three players: one table, and the same facts are not listed a second time ---------------

OPEN, CLOSED = "Open", "Stay closed"
CAFES = ("Three cafes, mine, Bella's and Nord, each decide to open on Sunday or stay closed. If all three open, each "
         "earns $100. If exactly two open, those two earn $250 each and the closed one earns $0. If only one "
         "opens, it earns $600 and the others earn $0. If nobody opens, everyone earns $0. Should I open?")
BY_OPEN = {1: 600, 2: 250, 3: 100}


def cafes(skip=()):
    names = ("You", "Bella's", "Nord")
    payoffs = table_of(names, [OPEN, CLOSED], lambda prof, i: BY_OPEN[prof.count(OPEN)] if prof[i] == OPEN else 0)
    return reading_of(
        CAFES, names, actions=dict.fromkeys((P1, P2, P3), [OPEN, CLOSED]),
        payoffs=[p for k, p in enumerate(payoffs) if k not in skip],
        group_payoff_rule=None if skip else {"counted_action": OPEN, "payoffs": [
            *({"action": OPEN, "total": k, "value": v} for k, v in BY_OPEN.items()),
            *({"action": CLOSED, "total": k, "value": 0} for k in range(3)),
        ]},
    )


def test_three_players_get_one_table_without_the_group_rule():
    context = cafes()
    assert payoff_source(context) == "table"
    reading = build_reading(context, game_type="public_goods")
    assert len(reading.entries) == 24 and {e.id[0] for e in reading.entries} == {"P"}
    assert reading.matrix is None
    assert reading.table.players == ["You", "Bella's", "Nord"]
    assert [r.choices for r in reading.table.rows] == [list(c) for c in itertools.product([OPEN, CLOSED], repeat=3)]
    by_id = {e.id: e.value for e in reading.entries}
    # You and Nord open, Bella's stays closed
    assert [by_id[i] for i in reading.table.rows[2].entries] == [250, 0, 250]


def test_a_correction_in_the_table_is_not_overruled_by_the_group_rule():
    analyzer, result, _ = analyze(cafes())
    row = respond(result).reading.table.rows[0]  # all three open
    again = asyncio.run(analyzer.correct_reading(result.session_id, dict.fromkeys(row.entries, -50)))
    assert again.success, again.error_message
    assert again.game_context.group_payoff_rule is None
    assert list(again.solution.equilibrium.strategies.values()) != [OPEN] * 3


def test_a_gap_in_a_three_player_table_can_be_filled_in():
    context = cafes(skip={4})  # Bella's payoff when you and Bella's open
    reading = build_reading(context, game_type="public_goods", solved_exactly=False)
    row = reading.table.rows[1]
    assert row.choices == [OPEN, OPEN, CLOSED]
    gap = next(e for e in reading.entries if e.id == row.entries[1])
    assert gap.value is None and gap.source == "missing" and len(reading.table.rows) == 8


# --- Costs are read as plain amounts ---------------------------------------------------------

def test_costs_are_shown_as_amounts_and_corrected_the_same_way():
    analyzer, result, llm = analyze(GameContext(**FIXTURES["shared-taxi"]))
    entries = respond(result).reading.entries
    assert {e.group for e in entries} == {"Costs"} and all(e.value > 0 for e in entries)
    assert "what_each_player_pays" in json.loads(llm.explained["solution"])["solution"]
    alone = next(e for e in entries if e.value == 30)
    again = asyncio.run(analyzer.correct_reading(result.session_id, {alone.id: 24}))
    assert again.success, again.error_message
    assert again.game_context.payoffs[int(alone.id[1:])].value == -24


# --- The explanation knows which charts are on the page --------------------------------------

def test_the_explanation_is_told_the_chart_titles():
    _, result, llm = analyze(cafes())
    shown = [v.title for v in respond(result).visualization if v.type != "none"]
    assert shown and llm.explained["visuals"] == shown


def test_the_chart_titles_reach_the_prompt():
    provider = MagicMock()
    provider.complete = AsyncMock(return_value="## Situation Summary")
    service = LLMService()
    service._get_provider = AsyncMock(return_value=provider)
    _, result, _ = analyze(cafes())
    asyncio.run(service.explain_solution(
        result.game_context, "public_goods", result.solution, [], visuals=["Payoffs by outcome"],
    ))
    assert "VISUALS ON THE PAGE:\nPayoffs by outcome" in provider.complete.call_args.kwargs["prompt"]


# --- The explanation knows that the outcome shown is not the only stable one -----------------

CAFES = (
    "Three cafes, mine, Bella's and Nord, each decide to open on Sunday or stay closed. If all three open, "
    "each earns $100. If exactly two open, those two earn $250 each and the closed one earns $0. If only one "
    "opens, it earns $600 and the others earn $0. If nobody opens, everyone earns $0. Should I open?"
)


def _cafes(rule):
    ids = ["player_1", "player_2", "player_3"]
    return dict(
        raw_scenario=CAFES, players=[{"id": i, "label": i} for i in ids], payoffs=[],
        actions={i: ["Open", "Stay closed"] for i in ids}, timing="simultaneous", information="complete",
        constraints=[], confidence=0.95, ambiguities=[], group_payoff_rule=rule,
    )


def _parse_cafes(rule, checks):
    """The parse of the cafes with these two model answers, and how many calls it took."""
    provider = MagicMock()
    provider.complete_json = AsyncMock(side_effect=[_cafes(rule), checks])
    service = LLMService()
    service._get_provider = AsyncMock(return_value=provider)
    return asyncio.run(service.parse_scenario(CAFES)), provider.complete_json


EMPTY_AMOUNTS = {"own_amount": 0, "per_count_amount": 0, "threshold": None, "threshold_amount": 0}


def test_numbers_left_out_of_a_group_rule_are_asked_for_once_more():
    """Seen live: the backup model gave a rule of zeros and the page answered 'only you open'."""
    values = {"G0": 600, "G1": 250, "G2": 100, "G3": 0, "G4": 0, "G5": 0}
    quote = "If exactly two open, those two earn $250 each"
    checks = {"checks": [{"id": k, "text_value": v, "evidence": quote} for k, v in values.items()]}
    context, calls = _parse_cafes({"counted_action": "Open", "payoffs": [], "amounts": EMPTY_AMOUNTS}, checks)
    assert calls.await_count == 2 and context.coercion_warnings == []
    result = SolverFactory().solve(context, GameType.PUBLIC_GOODS)
    assert set(result.equilibrium.strategies.values()) == {"Open"}
    assert set(result.equilibrium.payoffs.values()) == {100.0}


def test_a_case_without_a_quote_from_the_text_stays_missing():
    given = [{"action": "Open", "total": t, "value": v} for t, v in ((1, 600), (2, 250), (3, 100))]
    checks = {"checks": [
        {"id": "G0", "text_value": 0, "evidence": "If nobody opens, everyone earns $0"},
        {"id": "G1", "text_value": 50, "evidence": "a closed cafe still saves some rent"},
        {"id": "G2", "text_value": None, "evidence": ""},
    ]}
    context, _ = _parse_cafes({"counted_action": "Open", "payoffs": given}, checks)
    assert [(e.action, e.total) for e in context.group_payoff_rule.payoffs][3:] == [("Stay closed", 0)]


def test_a_complete_group_rule_costs_no_second_call():
    rule = {"counted_action": "Open", "payoffs": [
        {"action": "Open", "total": t, "value": v} for t, v in ((1, 600), (2, 250), (3, 100))
    ] + [{"action": "Stay closed", "total": t, "value": 0} for t in range(3)]}
    _, calls = _parse_cafes(rule, None)
    assert calls.await_count == 1


def test_an_unused_threshold_does_not_lose_the_group_rule():
    """Seen with the backup model: 'threshold_amount': null made the whole rule unreadable."""
    amounts = {"own_amount": -10, "per_count_amount": 4, "threshold": None, "threshold_amount": None}
    context = GameContext(**_cafes({"counted_action": "Open", "payoffs": [], "amounts": amounts}))
    values = {(e.action, e.total): e.value for e in context.group_payoff_rule.payoffs}
    assert values[("Open", 1)] == -6 and values[("Stay closed", 2)] == 8


def test_the_explanation_is_told_the_other_equilibria():
    places = ["Park", "Station"]
    earnings = {("Park", "Park"): (300, 300), ("Station", "Station"): (200, 200),
                ("Park", "Station"): (500, 400), ("Station", "Park"): (400, 500)}
    _, _, llm = analyze(reading_of(
        "Two food trucks, mine and Rosa's, choose between the park and the station.", ["You", "Rosa"],
        actions={P1: places, P2: places},
        payoffs=[{"player": p, "outcome": ", ".join(o), "value": v[i]}
                 for o, v in earnings.items() for i, p in enumerate((P1, P2))],
    ))
    told = json.loads(llm.explained["solution"])
    assert told["solution"]["strategies"] == {P1: "Park", P2: "Station"}
    assert {P1: "Station", P2: "Park"} in [e["strategies"] for e in told["other_equilibria"]]
