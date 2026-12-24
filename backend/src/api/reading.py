"""
"How we read your scenario": every number the AI took from the text, in plain words, so the
user can spot a misread value and correct it. Corrections are written back through the same
entry ids (see `apply_reading_values`) and the game is re-solved without another AI call.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Set, Tuple

from backend.src.llm.prompts.audit import audit_entries
from backend.src.models.game import GameContext
from backend.src.models.responses import Reading, ReadingCell, ReadingEntry, ReadingMatrix

MAX_ENTRIES = 200


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def _labels(context: GameContext) -> Dict[str, str]:
    return {p.id: (p.label or p.id) for p in context.players}


def _payoff_matrix(context: GameContext) -> Optional[ReadingMatrix]:
    """Two-player payoffs as a table when every cell has both players' payoffs, else None."""
    if len(context.players) != 2 or not context.payoffs:
        return None
    p1, p2 = context.players[0].id, context.players[1].id
    rows = list((context.actions or {}).get(p1) or [])
    cols = list((context.actions or {}).get(p2) or [])
    if not rows or not cols:
        return None
    row_ix = {_norm(a): i for i, a in enumerate(rows)}
    col_ix = {_norm(a): j for j, a in enumerate(cols)}
    found: Dict[Tuple[int, int, str], str] = {}
    for k, pay in enumerate(context.payoffs):
        parts = [_norm(s) for s in (pay.outcome or "").split(",")]
        if len(parts) != 2 or parts[0] not in row_ix or parts[1] not in col_ix:
            return None
        key = (row_ix[parts[0]], col_ix[parts[1]], pay.player)
        if key in found or pay.player not in (p1, p2):
            return None  # duplicates or unknown players: a list is clearer than a guessed table
        found[key] = f"P{k}"
    cells: List[List[ReadingCell]] = []
    for i in range(len(rows)):
        line = []
        for j in range(len(cols)):
            a, b = found.get((i, j, p1)), found.get((i, j, p2))
            if a is None or b is None:
                return None
            line.append(ReadingCell(p1=a, p2=b))
        cells.append(line)
    labels = _labels(context)
    return ReadingMatrix(row_player=labels[p1], col_player=labels[p2], rows=rows, cols=cols, cells=cells)


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers_in(text: str) -> Set[float]:
    """Every number written with digits in the scenario ("$1,200" gives 1200.0)."""
    return {float(m.replace(",", "")) for m in _NUMBER.findall(text or "")}


def _group_and_label(context: GameContext, entry_id: str, description: str) -> Tuple[str, str]:
    labels = _labels(context)
    if entry_id.startswith("P") and entry_id[1:].isdigit():
        pay = context.payoffs[int(entry_id[1:])]
        return "Payoffs", f"{labels.get(pay.player, pay.player)} when: {pay.outcome}"
    if entry_id.startswith("G"):
        rule = context.group_payoff_rule
        e = rule.payoffs[int(entry_id[1:])]
        others = e.total - 1 if _norm(e.action) == _norm(rule.counted_action) else e.total
        return ("Payoff by how many choose '" + rule.counted_action + "'",
                f"Choose '{e.action}' while {others} other(s) choose '{rule.counted_action}'")
    if entry_id.startswith("S"):
        return "Payoffs by private type", description[0].upper() + description[1:]
    if entry_id in ("PB", "PS"):
        return "Price limits", description[0].upper() + description[1:]
    if entry_id.startswith("O:"):
        return "Fallback if there is no deal", labels.get(entry_id[2:], entry_id[2:])
    return "Other numbers", description


def build_reading(context: Optional[GameContext]) -> Optional[Reading]:
    """Every number the parse extracted, grouped and labeled for the user, or None if there are none."""
    if context is None:
        return None
    written = _numbers_in(getattr(context, "raw_scenario", "") or "")
    entries = []
    for entry_id, description, value in audit_entries(context)[:MAX_ENTRIES]:
        group, label = _group_and_label(context, entry_id, description)
        # A loss is written without its sign ("I lose 40"), so compare magnitudes.
        source = "text" if abs(float(value)) in written else "inferred"
        entries.append(ReadingEntry(id=entry_id, group=group, label=label, value=float(value), source=source))
    if not entries:
        return None
    return Reading(entries=entries, matrix=_payoff_matrix(context))
