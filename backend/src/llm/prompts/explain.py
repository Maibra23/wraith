"""Solution explanation and assumptions prompts."""

from __future__ import annotations

from typing import Any, Dict, Optional

from .base import PromptTemplate
from .schemas import ASSUMPTIONS_OUTPUT_SCHEMA
from ...utils.sanitize import sanitize_user_input


class ExplainPrompt(PromptTemplate):
    """Prompt template for explaining game theory analysis in plain language."""

    SYSTEM_PROMPT = """You are explaining game theory analysis results to a business professional who is NOT a game theory expert.

RULES:
1. Use plain, accessible language - avoid or explain jargon
2. Focus on practical implications and actionable advice
3. Acknowledge uncertainties and key assumptions
4. Be concise but thorough
5. Structure your explanation with clear headers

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

Write an explanation with these sections:

## Situation Summary
2-3 sentences: What kind of strategic situation is this? Who are the key players?

## Recommended Action
What should the user do? Why is this the optimal strategy?

## Expected Outcome
What happens if they follow this advice? What payoffs can they expect?

## Key Insights
What game theory principles apply? What should they watch out for?

## Important Caveats
What assumptions affect this analysis? When might the recommendation change?

Write in a professional but accessible tone. Use "you" to address the reader directly."""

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
