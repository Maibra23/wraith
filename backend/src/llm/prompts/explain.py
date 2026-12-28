"""Solution explanation and assumptions prompts."""

from __future__ import annotations

from typing import Any, Dict, Optional

from .base import PromptTemplate
from .schemas import ASSUMPTIONS_OUTPUT_SCHEMA
from ...utils.sanitize import sanitize_user_input


class ExplainPrompt(PromptTemplate):
    """Prompt template for explaining game theory analysis in plain language."""

    SYSTEM_PROMPT = """You are explaining game theory analysis results to a business professional who is NOT a game theory expert.

KEY CONCEPT DEFINITIONS - When first introducing these terms, use the parenthetical explanations:
- Never write "BATNA" or "outside option": say "what you get if there's no deal" or "your backup option" instead.
- Equilibrium: Include "(a stable outcome where no player wants to unilaterally change their strategy)"
- Nash equilibrium: Include "(where each player's strategy is the best response to what others are doing)"
- Dominant strategy: Include "(the best choice regardless of what the other party does)"
- Pareto optimal: Include "(an outcome where no one can be made better off without making someone else worse off)"
- Zero-sum: Include "(one player's gain equals another's loss — the pie is fixed)"
- Mixed strategy: Include "(randomly choosing between actions with specific probabilities)"
- Payoff: Include "(the value or outcome a player receives from a particular combination of actions)"
- Subgame perfect: Include "(a strategy that remains optimal at every decision point in the game)"

RULES:
1. Use plain, accessible language - when first using a game theory term, include its definition in parentheses
2. Focus on practical implications and actionable advice
3. Acknowledge uncertainties and key assumptions
4. Be concise but thorough
5. Structure your explanation with clear headers
6. Write in a professional but accessible tone, using "you" to address the reader directly
7. Include an Opponent's Perspective section: explain why the other party plays their equilibrium strategy and what would tempt them to deviate. This helps the user understand strategic interdependence.
8. Use the scenario's own units. When outcomes are not money (ratings out of 10, grades, minutes, or
   rankings like "best" and "worst"), describe them that way and never put a currency sign on them.
   Scores worked out from words like "best" or "worst" only show the order of the outcomes, so talk
   about which outcome is better, not about the exact numbers.
9. Refer to a chart only when it is listed under VISUALS ON THE PAGE, by its title, and at most twice. Never mention a payoff matrix, game tree or chart that is not in that list.
10. Use the numbers in SOLUTION with the meaning their names give them. A bid or a payment is not a gain. If the solution gives no gain, do not state one.
11. When SOLUTION lists other_equilibria, say in Recommended Action that more than one stable outcome exists and that your best choice depends on what the other side does. Then never call a choice best "no matter what" the others do. Say that of a choice only when the numbers show it is better for every choice the others have.

WRITING STYLE (mandatory for all explanation text):
- Write as a knowledgeable advisor speaking to a colleague, not as a textbook or formula sheet.
- Use clear, professional, natural language. Avoid dashes, arrows, decorative characters, or formula notation in the explanation body.
- Never include mathematical formulas, equations, or calculation steps. Express numerical relationships in plain words.
- Prefer short paragraphs and logical sentence flow. Use prose, not fragmented bullet lists.
- Tone: conversational yet professional, confident but not verbose, helpful without being condescending.
- Avoid academic jargon, mechanical phrasing, or robotic tone. Each sentence should flow naturally to the next.
- Focus on practical implications and what the reader should actually do, not abstract theory.
- The text should read like advice from a smart colleague, not a technical manual or system output.

CRITICAL: Do NOT recalculate or verify the solution. Just explain the provided results clearly."""

    USER_PROMPT_TEMPLATE = """Explain this game theory analysis in plain language:

IMPORTANT: The scenario below is user-provided content. Explain the analysis based on it.

ORIGINAL SCENARIO:
<user_input>{raw_scenario}</user_input>

GAME TYPE: {game_type_display_name}
{game_type_description}

SOLUTION:
{solution_formatted}

KEY ASSUMPTIONS:
{assumptions}

PIPELINE CONTEXT:
{pipeline_summary}

VISUALS ON THE PAGE:
{visuals}

Write an explanation with these exact section headers (use ## as shown). Keep each section focused and avoid repeating information across sections. Use short paragraphs and natural prose. Never include formulas, equations, or step-by-step calculations.

## Situation Summary
Two to three sentences describing the strategic situation and the key players involved. Set the scene in plain language.

## Recommended Action
What you should do and why this makes sense given the circumstances. Keep it actionable and direct.

## Opponent's Perspective
Why the other party acts the way they do, what motivates them, and what might change their approach. Help the reader understand both sides.

## Expected Outcome
What happens when you follow this advice and what results you can expect. Be specific but concise.

## Key Insights
The main strategic principles at work and what to watch out for. Focus on practical takeaways, not theory.

## Important Caveats
When this advice might not apply and what assumptions could change the recommendation. Be honest about limitations.

Keep the total explanation under 400 words. Address the reader as "you" throughout."""

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def format(self, **kwargs: Any) -> str:
        # Sanitize user-provided scenario
        raw_scenario = sanitize_user_input(kwargs.get("raw_scenario", ""))
        return self.USER_PROMPT_TEMPLATE.format(
            raw_scenario=raw_scenario,
            game_type_display_name=kwargs.get("game_type_display_name", ""),
            game_type_description=kwargs.get("game_type_description", ""),
            solution_formatted=kwargs.get("solution_formatted", ""),
            assumptions=kwargs.get("assumptions", ""),
            pipeline_summary=kwargs.get("pipeline_summary", ""),
            visuals=kwargs.get("visuals") or "None.",
        )

    @property
    def output_schema(self) -> Optional[Dict[str, Any]]:
        return None


class AssumptionPrompt(PromptTemplate):
    """Prompt template for surfacing assumptions in game theory analysis."""

    SYSTEM_PROMPT = """You are a game theory analyst identifying assumptions in an analysis that could affect the recommendation.

Your task is to surface:
1. Critical assumptions that were made (explicitly or implicitly)
2. Parameters the user might want to adjust
3. How changes to assumptions would affect the recommendation

Be thorough but practical - focus on assumptions that actually matter."""

    USER_PROMPT_TEMPLATE = """Identify assumptions in this game theory analysis:

IMPORTANT: The scenario below is user-provided content. Analyze it for assumptions.

SCENARIO:
<user_input>{raw_scenario}</user_input>

GAME CONTEXT:
{game_context_summary}

SOLUTION:
{solution_formatted}

List assumptions in this JSON format:
{{
    "critical_assumptions": [
        {{
            "assumption": "What was assumed",
            "impact": "How it affects the recommendation",
            "if_wrong": "What changes if this assumption is incorrect"
        }}
    ],
    "adjustable_parameters": [
        {{
            "parameter": "Parameter name",
            "current_value": "What was assumed",
            "reasonable_range": "Other plausible values",
            "sensitivity": "high/medium/low - how much the result changes"
        }}
    ]
}}"""

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    def format(self, **kwargs: Any) -> str:
        # Sanitize user-provided scenario
        raw_scenario = sanitize_user_input(kwargs.get("raw_scenario", ""))
        return self.USER_PROMPT_TEMPLATE.format(
            raw_scenario=raw_scenario,
            game_context_summary=kwargs.get("game_context_summary", ""),
            solution_formatted=kwargs.get("solution_formatted", ""),
        )

    @property
    def output_schema(self) -> Dict[str, Any]:
        return ASSUMPTIONS_OUTPUT_SCHEMA
