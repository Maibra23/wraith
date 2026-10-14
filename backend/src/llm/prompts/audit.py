"""
Payoff audit prompt: re-check extracted numbers against the scenario text.

The parse step turns a scenario into many numbers; a single wrong one (e.g. a free rider
given -200 instead of +200) can flip the equilibrium. This prompt lists every extracted
number with an id and asks the model to work out, independently and for each one, the
value the scenario text implies, citing the words it used. Asking only for "numbers that
look wrong" made the model answer "none" without checking; recomputing each forces the work.
The caller accepts a different value only when its evidence is copied from the scenario.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .base import PromptTemplate
from ...utils.sanitize import wrap_user_input

PAYOFF_AUDIT_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "required": ["checks"],
    "properties": {
        "checks": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "text_value", "evidence"],
                "properties": {
                    "id": {"type": "string"},
                    "text_value": {"type": ["number", "null"]},
                    "evidence": {"type": "string"},
                },
            },
        },
    },
}


def audit_entries(context: Any) -> List[Tuple[str, str, float]]:
    """(id, description, current value) for every number the parse extracted."""
    labels = {p.id: (p.label or p.id) for p in context.players}
    entries: List[Tuple[str, str, float]] = []
    for i, p in enumerate(context.payoffs or []):
        entries.append((f"P{i}", f"{labels.get(p.player, p.player)}'s payoff when the outcome is '{p.outcome}'", p.value))
    rule = getattr(context, "group_payoff_rule", None)
    if rule is not None:
        for i, e in enumerate(rule.payoffs):
            entries.append((
                f"G{i}",
                f"payoff to a player who chooses '{e.action}' when {e.total} player(s) in total "
                f"(counting this player if they chose it) choose '{rule.counted_action}'",
                e.value,
            ))
    sig = getattr(context, "signaling", None)
    if sig is not None:
        for i, e in enumerate(sig.payoffs):
            where = f"type '{e.type}', message '{e.message}', response '{e.response}'"
            entries.append((f"S{i}s", f"{labels.get(sig.sender, 'sender')}'s payoff when {where}", e.sender))
            entries.append((f"S{i}r", f"{labels.get(sig.receiver, 'receiver')}'s payoff when {where}", e.receiver))
    pn = getattr(context, "price_negotiation", None)
    if pn is not None:
        entries.append(("PB", f"most {labels.get(pn.buyer, pn.buyer)} (buyer) would pay", pn.buyer_max))
        entries.append(("PS", f"least {labels.get(pn.seller, pn.seller)} (seller) would accept", pn.seller_min))
    for pid, v in (context.outside_options or {}).items():
        entries.append((f"O:{pid}", f"{labels.get(pid, pid)}'s fallback if there is no agreement", v))
    return entries


class PayoffAuditPrompt(PromptTemplate):
    """Ask the model which extracted numbers contradict the scenario text."""

    SYSTEM_PROMPT = (
        "You check numbers that were extracted from a scenario against the scenario text. "
        "You only report a number as wrong when the text clearly implies a different value. "
        "Return only valid JSON."
    )

    @property
    def system_prompt(self) -> str:
        return self.SYSTEM_PROMPT

    @property
    def output_schema(self) -> Dict[str, Any]:
        return PAYOFF_AUDIT_SCHEMA

    def format(self, **kwargs: Any) -> str:
        scenario: str = kwargs["scenario"]
        entries: List[Tuple[str, str, float]] = kwargs["entries"]
        lines = "\n".join(f"{eid}: {desc}" for eid, desc, _value in entries)
        return f"""Scenario:
{wrap_user_input(scenario, sanitize=True)}

For each item below, work out the number the scenario implies for that exact situation, using
only the scenario's own rules and numbers (for example: a player who skips paying keeps their
money but still gets any shared benefit; a cost is subtracted from the benefit; "with three
contributors" means three players in total chose to contribute).

Items:
{lines}

Return JSON: {{"checks": [{{"id": "P0", "text_value": 200, "evidence": "<the phrase copied EXACTLY
from the scenario that gives or determines this value>"}}, ...]}} with one entry per item, in order.
Use text_value null when the scenario does not determine the number."""
