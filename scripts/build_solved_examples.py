"""
Calculate the solved examples shown at /examples and save them for the frontend.

Run from the repository root: python -m scripts.build_solved_examples

The reading of each text (players, choices, numbers) is a saved answer of the production language
model, the same fixtures the tests use. Classification, solution, verification and charts come from
the real engine. No language model is called: the explanations are fixed texts, kept in EXAMPLES.
backend/tests/unit/test_solved_examples.py fails when the saved file and the solvers disagree.
"""

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List

from backend.src.api.routes.analyze import _format_response
from backend.src.core.analyzer import Analyzer
from backend.src.models.game import GameContext
from backend.src.solvers.factory import SolverFactory
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier

ROOT = Path(__file__).resolve().parents[1]
READINGS = ROOT / "backend/tests/unit/fixtures/example_contexts.json"
OUT_FILE = ROOT / "frontend/src/data/solved-examples.json"

EXAMPLES: List[Dict[str, Any]] = [
    {
        "id": "friends-move",
        "topic": "Prisoner's dilemma",
        "title": "Help a friend move?",
        "teaser": "Each side does better by not helping, and both end up worse off.",
        "summary": "You and Sam each decide whether to help, without knowing what the other will do. The text ranks the outcomes in words, so the reading turned the ranking into scores: 10 for getting help and giving none, 7 for helping each other, 4 for neither helping and 0 for helping alone.",
        "action": "If only this weekend counts, do not help. If Sam helps, not helping gives you 10 instead of 7. If Sam does not help, it gives you 4 instead of 0. Not helping is better in both cases, which makes it a dominant strategy.",
        "opponent_perspective": "Sam's scores mirror yours, so Sam reasons the same way and does not help either.",
        "outcome": "Nobody helps and each side gets 4. That result is stable, because helping alone would drop either of you to 0.",
        "insights": "- Helping each other would give both of you 7, more than the 4 of the stable result.\n- The problem is the missing commitment. A promise that both sides trust would change the numbers.",
        "caveats": "The scores show an order, not hours or money. If you and Sam will need each other again, helping can become the better choice, and this calculation leaves that out.",
        "assumptions": [
            "The choice is made once and has no effect on later favours.",
            "Sam ranks the four outcomes the same way you do, as the text says.",
        ],
    },
    {
        "id": "dinner-plans",
        "topic": "Coordination",
        "title": "Where to meet for dinner",
        "teaser": "Two good answers, and the mathematics does not choose between them.",
        "summary": "You and your partner have to pick the same place without talking. You prefer Thai, your partner prefers pizza, and both of you would rather eat together than alone. The reading scored the favourite place together as 8, the other place together as 3 and eating alone as 1.",
        "action": "Go to the Thai place if you expect your partner to go there too. It is one of two stable meeting points and the one that suits you best.",
        "opponent_perspective": "Your partner wants to be where you are. If your partner expects you at the pizza place, going there is the best choice for both of you.",
        "outcome": "Meeting at the Thai place gives you 8 and your partner 3. Meeting at the pizza place gives you 3 and your partner 8.",
        "insights": "- Both meetings are Nash equilibria: once you both expect one, nobody gains by going elsewhere.\n- There is a third equilibrium in which both choose at random. It gives each of you about 2.6, less than either meeting.",
        "caveats": "The calculation cannot say which meeting your partner expects. A habit helps more than the numbers here, such as the place you went to last time.",
        "assumptions": [
            "You cannot reach each other before you choose.",
            "Eating alone is equally bad for both of you, whichever place it is.",
        ],
    },
    {
        "id": "first-price-auction",
        "topic": "Auction",
        "title": "Silent auction for a cabin",
        "teaser": "How far below your own value should a sealed bid be?",
        "summary": "Five bidders each write one hidden bid. The highest bid wins and pays what it says. The weekend is worth $500 to you.",
        "action": "Write $400. With five bidders the equilibrium bid is four fifths of your own value.",
        "opponent_perspective": "The other bidders do not know your value either. Each of them bids four fifths of what the weekend is worth to them.",
        "outcome": "If $400 wins, you pay $400 for something worth $500 to you and gain $100. If somebody bids more, you pay nothing.",
        "insights": "- Bidding the full $500 can never gain you anything, because you would pay all that the weekend is worth.\n- More bidders mean a higher bid. With two bidders the same rule gives $250, with ten it gives $450.",
        "caveats": "The rule assumes that the bidders' values are spread evenly from zero up to some maximum. At a small fundraiser people may bid for the cause, and then the numbers are different.",
        "assumptions": [
            "Every bidder knows only their own value.",
            "Bidders care about the average gain and do not pay extra to avoid risk.",
        ],
    },
    {
        "id": "salary-negotiation",
        "topic": "Bargaining",
        "title": "Asking for a higher salary",
        "teaser": "What each side does without a deal decides the split.",
        "summary": "You can take another job at $80,000. The company would have to pay someone else about $95,000. Every salary between those two numbers is better for both sides than no deal.",
        "action": "Aim for about $87,500. It is the middle of the range and $2,500 more than the current offer.",
        "opponent_perspective": "Paying you $87,500 still saves the company $7,500 compared with hiring someone else at $95,000.",
        "outcome": "The range is $15,000 wide. An even split gives each side $7,500 compared with no deal.",
        "insights": "- Your other offer sets the bottom of the range. If it rises by $1,000, the even split rises by $500.\n- The rate for similar jobs sets the top of the range in the same way.",
        "caveats": "This is the Nash bargaining solution. It describes a fair split between equally strong sides and does not predict how a real talk will end.",
        "assumptions": [
            "The company really would pay about $95,000 to someone else.",
            "Only the salary counts, not other parts of the two jobs.",
        ],
    },
    {
        "id": "shared-taxi",
        "topic": "Cooperation",
        "title": "Splitting a taxi fare",
        "teaser": "A fair share of a $50 fare for three people on one road.",
        "summary": "Three people share one taxi along the same road. Alone the trips would cost $30, $40 and $50. Together the whole trip costs $50.",
        "action": "Pay $10. Ana pays $15 and Ben pays $25.",
        "opponent_perspective": "Ana and Ben also save. Ana pays $15 instead of $40, and Ben pays $25 instead of $50.",
        "outcome": "The three payments add up to the full $50, and nobody pays more than their own trip would cost.",
        "insights": "- The first $30 of the road is used by all three, so each pays $10 of it.\n- The next $10 is used by Ana and Ben, $5 each. The last $10 is used by Ben alone.\n- This is the Shapley value: the average extra cost each person adds.",
        "caveats": "The Shapley value is one idea of fairness. Other rules, such as splitting in proportion to the single fares, give other numbers.",
        "assumptions": [
            "The taxi passes your stop and Ana's stop without a detour.",
            "A smaller group would pay the fare of its longest trip.",
        ],
    },
    {
        "id": "job-signaling",
        "topic": "Signalling",
        "title": "Is a certificate worth it?",
        "teaser": "An exam pays off when it costs less for skilled people.",
        "summary": "Employers cannot see who is highly skilled. They pay $90,000 to people they believe are highly skilled and $70,000 to everyone else. The certificate costs a highly skilled person $2,000 and an average person $25,000.",
        "action": "Get certified. You receive $90,000 and pay $2,000 for the exam, which leaves $88,000. Without the certificate you would get $70,000.",
        "opponent_perspective": "In this result only highly skilled people get certified, so the employer can rely on the certificate and pays each person what they are worth.",
        "outcome": "A highly skilled applicant ends with $88,000 and an average one with $70,000. The $79,000 shown above is the average of these two, because half the applicants are highly skilled.",
        "insights": "- An average person would end with $65,000 after paying for the certificate, less than the $70,000 without it. That gap is why employers can believe the certificate.\n- If the exam cost everyone $2,000, it would prove nothing.",
        "caveats": "The game has other equilibria in which nobody gets certified. Which one applies depends on what employers believe, so check that employers in your field really pay more for this certificate.",
        "assumptions": [
            "About half of the applicants are highly skilled.",
            "Employers know what the certificate costs each kind of applicant.",
        ],
    },
]

_SECTIONS = [
    ("Situation Summary", "summary"),
    ("Recommended Action", "action"),
    ("Opponent's Perspective", "opponent_perspective"),
    ("Expected Outcome", "outcome"),
    ("Key Insights", "insights"),
    ("Important Caveats", "caveats"),
]


class SavedTexts:
    """Stands in for the language model: a saved reading and a fixed explanation."""

    def __init__(self, context: GameContext, example: Dict[str, Any]):
        self.context = context
        self.example = example

    async def parse_scenario(self, scenario: str) -> GameContext:
        return self.context

    async def surface_assumptions(self, context: Any, result: Any) -> Dict[str, Any]:
        return {
            "critical_assumptions": [{"assumption": a} for a in self.example["assumptions"]],
            "adjustable_parameters": [],
        }

    async def explain_solution(self, *args: Any, **kwargs: Any) -> str:
        return "\n".join(f"## {title}\n{self.example[key]}" for title, key in _SECTIONS)

    async def disambiguate_classification(self, *args: Any) -> Any:
        raise RuntimeError(f"{self.example['id']} is not clear enough for the rules alone")


async def solve(example: Dict[str, Any], reading: Dict[str, Any]) -> Dict[str, Any]:
    context = GameContext(**reading)
    analyzer = Analyzer(SavedTexts(context, example), SolverFactory(), EquilibriumVerifier())
    analysis = await analyzer.analyze(context.raw_scenario)
    if not analysis.success:
        raise RuntimeError(f"{example['id']}: {analysis.error_message}")
    result = (await _format_response(analysis)).model_dump(mode="json")
    result["analysis_id"] = example["id"]
    # The engine adds sliders of its own; they need the backend, so the saved result has none.
    result["interactive_params"] = {}
    # No model ran, and the time differs on every run.
    result["metadata"].update(model_used="", processing_time_ms=0)
    return {
        **{key: example[key] for key in ("id", "topic", "title", "teaser")},
        "scenario": context.raw_scenario,
        "result": result,
    }


async def build() -> List[Dict[str, Any]]:
    readings = json.loads(READINGS.read_text(encoding="utf-8"))
    return [await solve(e, readings[e["id"]].get("context", readings[e["id"]])) for e in EXAMPLES]


if __name__ == "__main__":
    solved = asyncio.run(build())
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with OUT_FILE.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(solved, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"Saved {len(solved)} solved examples to {OUT_FILE.relative_to(ROOT)}")
