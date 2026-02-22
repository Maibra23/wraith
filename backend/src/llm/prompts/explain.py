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
- BATNA: Include "(best alternative to negotiated agreement — your backup option if no deal is reached)"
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
8. Where it helps, reference the visualizations the user will see: e.g. "As shown in the payoff matrix above, ..." or "The game tree illustrates ..." or "In the chart, your equilibrium payoff is ...". Use one or two such callouts so the explanation ties to the visuals.

WRITING STYLE (mandatory for all explanation text):
- Use clear, professional, natural language. Do not use dashes as structure markers, decorative characters, angle brackets, or other non-standard symbols in the explanation body.
- Prefer short paragraphs and logical sentence flow with natural transitions. Avoid long, fragmented bullet lists; use prose.
- Tone: analytical but accessible, professional but readable, informative but concise, confident not verbose, educational not academic.
- Do not use overly technical phrasing, mechanical or robotic tone, or excessively long sentences.
- Each section should naturally communicate what happened, why it happened, what it means for the user, practical interpretation, and decision-relevant insights. The text should read like a professional analytical report, not system output or logs.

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

Write an explanation with these exact section headers (use ## as shown). Use short paragraphs and prose; avoid bullet-heavy lists and do not use em dashes, angle brackets, or decorative symbols in the body text.

## Situation Summary
Two to three sentences: what kind of strategic situation this is and who the key players are. Use plain prose.

## Recommended Action
What the user should do and why this is the optimal strategy. Use clear sentences.

## Opponent's Perspective
Why the other party plays their equilibrium strategy, their incentives, and what would tempt them to deviate. Write in prose so the user sees both sides.

## Expected Outcome
What happens if they follow this advice and what payoffs they can expect. Keep it concise.

## Key Insights
What game theory principles apply and what they should watch out for. Prefer short paragraphs over lists.

## Important Caveats
What assumptions affect this analysis and when the recommendation might change. Use natural prose.

Where relevant, briefly reference the visualizations (e.g. "The payoff matrix shows ...", "The game tree above ...", "In the chart ...") so the explanation connects to what the user sees on screen. Use a professional but accessible tone and address the reader as "you"."""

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
