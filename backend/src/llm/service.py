"""LLM service: orchestrates client and prompts for game theory analysis."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple, Union

from .base import LLMBase
from .exceptions import (
    ClassificationError,
    ExplanationError,
    LLMError,
    ParsingError,
)
from .local_provider import LocalLLMProvider, get_initialized_provider
from .prompts import (
    AssumptionPrompt,
    ClassifyPrompt,
    ExplainPrompt,
    ParsePrompt,
)


class LLMService:
    """
    Orchestrates LLM operations for game theory analysis.

    Responsibilities:
    - Parse scenarios into GameContext
    - Disambiguate classification candidates
    - Generate solution explanations
    - Surface assumptions

    Does NOT:
    - Calculate equilibria
    - Perform mathematical operations
    - Solve games
    """

    def __init__(self, provider: Optional[LocalLLMProvider] = None) -> None:
        self._provider = provider
        self.parse_prompt = ParsePrompt()
        self.classify_prompt = ClassifyPrompt()
        self.explain_prompt = ExplainPrompt()
        self.assumption_prompt = AssumptionPrompt()

    async def _get_provider(self) -> LocalLLMProvider:
        if self._provider is None:
            self._provider = await get_initialized_provider()
        return self._provider

    async def parse_scenario(self, scenario: str) -> Any:
        """
        Parse natural language scenario into GameContext.

        Raises:
            ParsingError: On invalid JSON or schema violation.
        """
        from backend.src.models.game import GameContext

        prompt = self.parse_prompt.format_with_examples(scenario)
        schema = self.parse_prompt.output_schema
        provider = await self._get_provider()
        try:
            raw = await provider.complete_json(
                prompt=prompt,
                schema=schema,
                system_prompt=self.parse_prompt.system_prompt,
                temperature=0.3,
                max_tokens=4096,
            )
        except (json.JSONDecodeError, RuntimeError) as e:
            raise ParsingError(f"LLM returned invalid or failed response: {e}") from e
        if not self.parse_prompt.validate_output(raw):
            raise ParsingError("LLM output did not match required schema (missing required fields).")
        try:
            return GameContext(**raw)
        except Exception as e:
            raise ParsingError(f"Parsed output did not validate as GameContext: {e}") from e

    async def disambiguate_classification(
        self,
        context: Any,
        candidates: List[Tuple[Any, float]],
    ) -> Tuple[Any, float, str]:
        """
        Select most appropriate game type from rule-based candidates.

        Returns:
            (selected_type, confidence, reasoning) where selected_type is GameType.
        """
        from backend.src.game_theory.definitions import GameType

        candidates_formatted = ClassifyPrompt.format_candidates(candidates)
        player_labels = [p.label for p in context.players] if hasattr(context, "players") else []
        players_summary = ", ".join(player_labels) if player_labels else "Unknown"
        outside_str = str(context.outside_options) if getattr(context, "outside_options", None) else "None"
        prompt = self.classify_prompt.format(
            raw_scenario=getattr(context, "raw_scenario", ""),
            players_summary=players_summary,
            timing=getattr(context, "timing", ""),
            information=getattr(context, "information", ""),
            outside_options=outside_str,
            candidates_formatted=candidates_formatted,
        )
        schema = self.classify_prompt.output_schema
        provider = await self._get_provider()
        try:
            raw = await provider.complete_json(
                prompt=prompt,
                schema=schema,
                system_prompt=self.classify_prompt.system_prompt,
                temperature=0.3,
            )
        except (json.JSONDecodeError, RuntimeError) as e:
            raise ClassificationError(f"LLM classification failed: {e}") from e
        if not self.classify_prompt.validate_output(raw):
            raise ClassificationError("Classification output missing required fields.")
        selected_value = raw.get("selected_type")
        if not isinstance(selected_value, str):
            raise ClassificationError("selected_type must be a string.")
        candidate_values = {
            (gt.value if hasattr(gt, "value") else str(gt)) for gt, _ in candidates
        }
        if selected_value not in candidate_values:
            raise ClassificationError(
                f"Selected type '{selected_value}' is not in the provided candidates."
            )
        confidence = float(raw.get("confidence", 0.0))
        reasoning = str(raw.get("reasoning", ""))
        game_type = next(
            (gt for gt, _ in candidates if (gt.value if hasattr(gt, "value") else str(gt)) == selected_value),
            None,
        )
        if game_type is None:
            raise ClassificationError("Selected type not found in candidates.")
        return (game_type, confidence, reasoning)

    async def explain_solution(
        self,
        context: Any,
        game_type: Any,
        solution: Union[Any, Any],
        assumptions: List[str],
        pipeline_summary: str = "",
    ) -> str:
        """
        Generate markdown explanation of the solution for a business reader.

        Raises:
            ExplanationError: On LLM failure.
        """
        from backend.src.game_theory.definitions import GAME_CHARACTERISTICS

        chars = GAME_CHARACTERISTICS.get(game_type)
        if chars is not None:
            display_name = getattr(chars, "name", str(game_type))
            description = getattr(chars, "description", "")
        else:
            display_name = getattr(game_type, "value", str(game_type))
            description = ""
        solution_formatted = (
            solution.model_dump_json(indent=2)
            if hasattr(solution, "model_dump_json")
            else json.dumps(
                solution if isinstance(solution, dict) else {"solution": str(solution)},
                indent=2,
            )
        )
        assumptions_text = "\n".join(assumptions) if assumptions else "None stated."
        prompt = self.explain_prompt.format(
            raw_scenario=getattr(context, "raw_scenario", ""),
            game_type_display_name=display_name,
            game_type_description=description,
            solution_formatted=solution_formatted,
            assumptions=assumptions_text,
            pipeline_summary=pipeline_summary,
        )
        provider = await self._get_provider()
        try:
            return await provider.complete(
                prompt=prompt,
                system_prompt=self.explain_prompt.system_prompt,
                temperature=0.5,
                max_tokens=2048,
            )
        except RuntimeError as e:
            raise ExplanationError(f"Failed to generate explanation: {e}") from e

    async def surface_assumptions(self, context: Any, solution: Any) -> Dict[str, Any]:
        """
        Surface critical assumptions and adjustable parameters from the analysis.

        Returns:
            Dict with keys critical_assumptions and adjustable_parameters.
        """
        game_context_summary = _format_game_context_summary(context)
        solution_formatted = (
            solution.model_dump_json(indent=2)
            if hasattr(solution, "model_dump_json")
            else json.dumps(
                solution if isinstance(solution, dict) else {"solution": str(solution)},
                indent=2,
            )
        )
        prompt = self.assumption_prompt.format(
            raw_scenario=getattr(context, "raw_scenario", ""),
            game_context_summary=game_context_summary,
            solution_formatted=solution_formatted,
        )
        schema = self.assumption_prompt.output_schema
        provider = await self._get_provider()
        try:
            raw = await provider.complete_json(
                prompt=prompt,
                schema=schema,
                system_prompt=self.assumption_prompt.system_prompt,
                temperature=0.3,
            )
        except (json.JSONDecodeError, RuntimeError) as e:
            raise LLMError(f"Failed to surface assumptions: {e}") from e
        if not self.assumption_prompt.validate_output(raw):
            raise LLMError("Assumptions output missing required fields.")
        return {
            "critical_assumptions": raw.get("critical_assumptions", []),
            "adjustable_parameters": raw.get("adjustable_parameters", []),
        }


def _format_game_context_summary(context: Any) -> str:
    """Produce a short text summary of GameContext for prompts."""
    parts = []
    if hasattr(context, "players") and context.players:
        parts.append("Players: " + ", ".join([getattr(p, "label", str(p)) for p in context.players]))
    if hasattr(context, "timing"):
        parts.append(f"Timing: {context.timing}")
    if hasattr(context, "information"):
        parts.append(f"Information: {context.information}")
    if hasattr(context, "actions") and context.actions:
        parts.append("Actions: " + json.dumps(context.actions))
    return "\n".join(parts) if parts else str(context)
