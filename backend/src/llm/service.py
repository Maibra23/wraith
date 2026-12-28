"""LLM service: orchestrates client and prompts for game theory analysis."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from backend.src.models.game import CountPayoff, Payoff

from .base import LLMBase
from .exceptions import (
    ClassificationError,
    ExplanationError,
    LLMError,
    ParsingError,
)
from .provider_factory import get_initialized_provider
from .prompts.audit import PayoffAuditPrompt, audit_entries
from .prompts import (
    AssumptionPrompt,
    ClassifyPrompt,
    ExplainPrompt,
    ParsePrompt,
)

logger = logging.getLogger(__name__)


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9$%.]+", " ", text.lower()).strip()


def _quoted_from(scenario: str, evidence: Any) -> bool:
    """True when the model's evidence is copied from the scenario."""
    words = _norm(str(evidence or ""))
    return len(words) >= 12 and words in _norm(scenario)


def _set_audited_value(context: Any, entry_id: str, value: float) -> bool:
    """
    Write a corrected number back to the field that audit_entries() listed as entry_id. Ids starting
    with M, H or C (see missing_entries in api/reading.py) stand for a number the text left out; those
    add a payoff.
    """
    try:
        if entry_id == "PB":
            context.price_negotiation.buyer_max = value
        elif entry_id == "PS":
            context.price_negotiation.seller_min = value
        elif entry_id.startswith("P"):
            context.payoffs[int(entry_id[1:])].value = value
        elif entry_id.startswith("G"):
            context.group_payoff_rule.payoffs[int(entry_id[1:])].value = value
        elif entry_id.startswith("S") and entry_id[-1] in "sr":
            entry = context.signaling.payoffs[int(entry_id[1:-1])]
            if entry_id.endswith("s"):
                entry.sender = value
            else:
                entry.receiver = value
        elif entry_id.startswith("O:"):
            if entry_id[2:] not in {p.id for p in context.players}:
                return False
            context.outside_options = {**(context.outside_options or {}), entry_id[2:]: value}
        elif entry_id.startswith("M"):
            who, *choices = (int(part) for part in entry_id[1:].split("-"))
            if len(choices) != len(context.players):
                return False
            outcome = ", ".join(context.actions[p.id][k] for p, k in zip(context.players, choices))
            context.payoffs.append(Payoff(player=context.players[who].id, outcome=outcome, value=value))
        elif entry_id.startswith("H"):
            given = context.payoffs[int(entry_id[1:])]
            other = next(p.id for p in context.players[:2] if p.id != given.player)
            context.payoffs.append(Payoff(player=other, outcome=given.outcome, value=value))
        elif entry_id.startswith("C"):
            members = [context.players[int(part)].id for part in entry_id[1:].split("-")]
            context.payoffs.append(Payoff(player=members[0], outcome=", ".join(members), value=value))
        else:
            return False
    except (AttributeError, IndexError, KeyError, ValueError, TypeError):
        return False
    return True


MAX_OTHER_EQUILIBRIA = 10


def _solution_facts(solution: Any) -> Dict[str, Any]:
    """One solution for a prompt, with its numbers under a name that says what they are."""
    if not hasattr(solution, "model_dump"):
        return solution if isinstance(solution, dict) else {"solution": str(solution)}
    facts = solution.model_dump(mode="json", exclude_none=True)
    meaning = facts.pop("payoffs_meaning", None)
    gains = facts.pop("expected_gains", None)
    if meaning == "bids":
        facts["bids" if solution.is_pure_strategy else "average_bids"] = facts.pop("payoffs")
        if gains is not None:
            facts["average_gain_after_paying"] = gains
    elif meaning == "cost_shares":
        facts["what_each_player_pays"] = facts.pop("payoffs")
    return facts


def _solution_text(solution: Any) -> str:
    """An equilibrium, a bargaining solution or a whole solver result, as JSON for a prompt."""
    primary = getattr(solution, "equilibrium", None) or getattr(solution, "bargaining_solution", None)
    if primary is None:
        return json.dumps(_solution_facts(solution), indent=2)
    facts: Dict[str, Any] = {"solution": _solution_facts(primary)}
    others = [_solution_facts(e) for e in solution.all_equilibria if e != primary]
    if others:
        facts["other_equilibria"] = others[:MAX_OTHER_EQUILIBRIA]
    if solution.warnings:
        facts["notes"] = list(solution.warnings)
    return json.dumps(facts, indent=2)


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

    def __init__(self, provider: Optional[LLMBase] = None) -> None:
        self._provider = provider
        self.parse_prompt = ParsePrompt()
        self.classify_prompt = ClassifyPrompt()
        self.explain_prompt = ExplainPrompt()
        self.assumption_prompt = AssumptionPrompt()
        self.audit_prompt = PayoffAuditPrompt()

    async def _get_provider(self) -> LLMBase:
        if self._provider is None:
            self._provider = await get_initialized_provider()
        return self._provider

    async def audit_payoffs(self, context: Any, apply: bool = True) -> Any:
        """
        Re-check the parsed numbers against the scenario text with a second, short LLM call.

        The model recomputes every number from the text on its own. A different value replaces
        the parsed one only when its evidence is copied verbatim from the scenario, and each
        change is recorded in context.parse_corrections so the user sees it. If nearly every
        number disagrees, the check has probably misread the game, so nothing is changed.
        Returns a corrected copy of the context (or the original when nothing applies).
        """
        entries = audit_entries(context)[:60]
        if not entries or not context.raw_scenario:
            return context
        provider = await self._get_provider()
        raw = await provider.complete_json(
            prompt=self.audit_prompt.format(scenario=context.raw_scenario, entries=entries),
            schema=self.audit_prompt.output_schema,
            system_prompt=self.audit_prompt.system_prompt,
            temperature=0.1,
            max_tokens=min(4000, 200 + 60 * len(entries)),
        )
        checks = raw.get("checks") if isinstance(raw, dict) else None
        if not isinstance(checks, list):
            return context
        by_id = {eid: (desc, value) for eid, desc, value in entries}
        proposals = []
        for item in checks:
            if not isinstance(item, dict) or str(item.get("id", "")) not in by_id:
                continue
            try:
                implied = float(item["text_value"])
            except (KeyError, TypeError, ValueError):
                continue  # null: the text does not determine this number
            if abs(implied - float(by_id[str(item["id"])][1])) > 1e-9:
                proposals.append({**item, "value": implied})
        if not proposals:
            return context
        if len(proposals) > 3 and len(proposals) > 0.75 * len(entries):
            fixed = context.model_copy(deep=True)
            fixed.parse_corrections.append(
                f"The payoff check flagged {len(proposals)} of {len(entries)} numbers, which suggests "
                "it misread the scenario, so no numbers were changed."
            )
            return fixed

        fixed = context.model_copy(deep=True)
        for item in proposals[:30]:
            if not isinstance(item, dict):
                continue
            eid = str(item.get("id", ""))
            evidence = str(item.get("evidence", "")).strip().strip('"“”')
            try:
                new_value = float(item.get("value"))
            except (TypeError, ValueError):
                continue
            if eid not in by_id or not _quoted_from(context.raw_scenario, evidence):
                continue
            desc, old_value = by_id[eid]
            if abs(new_value - float(old_value)) < 1e-9:
                continue
            if not apply:
                fixed.parse_corrections.append(
                    f"Please double-check: {desc} was read as {float(old_value):g}, but the scenario "
                    f"may imply {new_value:g} (\"{evidence}\"). The analysis used {float(old_value):g}."
                )
                continue
            if not _set_audited_value(fixed, eid, new_value):
                continue
            fixed.parse_corrections.append(
                f"Checked against your scenario: {desc} was read as {float(old_value):g} and corrected "
                f"to {new_value:g} (\"{evidence}\")."
            )
        return fixed if fixed.parse_corrections else context

    async def parse_scenario(self, scenario: str) -> Any:
        """
        Parse natural language scenario into GameContext.

        Raises:
            ParsingError: On invalid JSON or schema violation.
        """
        from backend.src.models.game import GameContext

        prompt = self.parse_prompt.format_with_examples(scenario)
        schema = self.parse_prompt.schema_for(scenario)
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
            context = GameContext(**raw)
        except Exception as e:
            raise ParsingError(f"Parsed output did not validate as GameContext: {e}") from e
        return await self._read_group_cases(context)

    async def _read_group_cases(self, context: Any) -> Any:
        """
        Some models leave numbers out of a group rule although the text states them ("if exactly two
        open, those two earn $250"). A second, short call then asks for each missing case. Only a
        number with a quote from the text is taken over, so a case the text leaves open stays open.
        """
        rule = context.group_payoff_rule
        acts = list((context.actions or {}).get(context.players[0].id) or [])
        n = len(context.players)
        if (
            rule is None or rule.group_size or context.payoffs or not 3 <= n <= 10
            or len(acts) != 2 or rule.counted_action not in acts
            or any((context.actions or {}).get(p.id) != acts for p in context.players)
        ):
            return context
        given = {(e.action, e.total) for e in rule.payoffs}
        cases = [
            CountPayoff(action=a, total=t, value=0)
            for a in acts
            for t in (range(1, n + 1) if a == rule.counted_action else range(n))
            if (a, t) not in given
        ]
        if not cases:
            return context
        asked = context.model_copy(deep=True)
        asked.group_payoff_rule.payoffs = cases
        asked.outside_options = None
        entries = [e for e in audit_entries(asked) if e[0].startswith("G")]
        try:
            provider = await self._get_provider()
            raw = await provider.complete_json(
                prompt=self.audit_prompt.format(scenario=context.raw_scenario, entries=entries),
                schema=self.audit_prompt.output_schema,
                system_prompt=self.audit_prompt.system_prompt,
                temperature=0.1,
                max_tokens=200 + 80 * len(entries),
            )
            answers = {str(c["id"]): c for c in raw["checks"]}
        except Exception as e:
            logger.warning("Group cases not read, the parse is used as it is: %r", e)
            return context
        found = []
        for (eid, _, _), case in zip(entries, cases):
            answer = answers.get(eid) or {}
            value = answer.get("text_value")
            if isinstance(value, (int, float)) and _quoted_from(context.raw_scenario, answer.get("evidence")):
                found.append(case.model_copy(update={"value": float(value)}))
        if not found:
            return context
        asked = context.model_copy(deep=True)
        asked.group_payoff_rule.payoffs = rule.payoffs + found
        if len(found) == len(cases):
            asked.coercion_warnings = [
                w for w in asked.coercion_warnings if not w.startswith("The text does not say what '")
            ]
        return asked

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
        visuals: Optional[List[str]] = None,
    ) -> str:
        """
        Generate markdown explanation of the solution for a business reader. `visuals` are the
        titles of the charts on the page, the only ones the text may refer to.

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
        assumptions_text = "\n".join(assumptions) if assumptions else "None stated."
        prompt = self.explain_prompt.format(
            raw_scenario=getattr(context, "raw_scenario", ""),
            game_type_display_name=display_name,
            game_type_description=description,
            solution_formatted=_solution_text(solution),
            assumptions=assumptions_text,
            pipeline_summary=pipeline_summary,
            visuals="\n".join(visuals or []),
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
        prompt = self.assumption_prompt.format(
            raw_scenario=getattr(context, "raw_scenario", ""),
            game_context_summary=game_context_summary,
            solution_formatted=_solution_text(solution),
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
