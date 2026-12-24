"""
"How we read your scenario": every number the AI took from the text, in plain words, so the
user can spot a misread value and correct it. Corrections are written back through the same
entry ids (see `apply_reading_values`) and the game is re-solved without another AI call.
"""

from __future__ import annotations

import re
from typing import Collection, Dict, List, Optional, Set, Tuple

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


_SCALES = {
    "k": 1e3, "thousand": 1e3, "m": 1e6, "mn": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9,
}
# Digits, with what follows them ("$200k", "2 million", "30%"). Digits inside a word or name ("B2B", "Q3")
# and ordinals or clock times ("1st", "9am", "9:30") are not amounts.
_NUMBER = re.compile(
    r"(?<![\w:.])(\d[\d,]*(?:\.\d+)?)(?!\d|:\d|(?:st|nd|rd|th|am|pm)\b)"
    r"(?:\s*(%|percent\b)|\s*(k|mn?|bn?|thousand|million|billion)\b)?",
    re.IGNORECASE,
)
_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split()
)}
_TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), start=2)}
_WORD_SCALES = {"hundred": 1e2, "thousand": 1e3, "million": 1e6, "billion": 1e9}
_NUMBER_WORDS = re.compile(
    r"\b(?:" + "|".join([*_UNITS, *_TENS]) + r")(?:(?:[\s-]+|(?:(?<=hundred)|(?<=thousand)|(?<=million))\s+and\s+)(?:" + "|".join([*_UNITS, *_TENS, *_WORD_SCALES]) + r"))*\b",
    re.IGNORECASE,
)


def _from_words(phrase: str) -> float:
    """"two hundred and fifty thousand" gives 250000.0."""
    total = part = 0.0
    for word in re.split(r"[\s-]+", phrase.lower()):
        if word in _UNITS:
            part += _UNITS[word]
        elif word in _TENS:
            part += _TENS[word]
        elif word == "hundred":
            part *= 100
        elif word in _WORD_SCALES:
            total, part = total + part * _WORD_SCALES[word], 0.0
    return total + part


def _numbers_in(text: str) -> Set[float]:
    """Every amount written in the scenario: "$1,200", "200k", "2 million", "30%" (also 0.3) and "fifty"."""
    found: Set[float] = set()
    for digits, percent, scale in _NUMBER.findall(text or ""):
        value = float(digits.replace(",", ""))
        found.add(value)
        if percent:
            found.add(value / 100)
        elif scale:
            found.add(value * _SCALES[scale.lower()])
    for match in _NUMBER_WORDS.finditer(text or ""):
        # "one" on its own is rarely an amount ("if one of us"), so it proves nothing.
        if match.group().lower() != "one":
            found.add(_from_words(match.group()))
    return {round(value, 6) for value in found}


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


def changed_entries(before: Optional[GameContext], after: Optional[GameContext]) -> Set[str]:
    """Ids of the numbers that differ between two versions of the same game."""
    if before is None or after is None:
        return set()
    old = {entry_id: value for entry_id, _, value in audit_entries(before)}
    return {entry_id for entry_id, _, value in audit_entries(after) if entry_id in old and old[entry_id] != value}


def build_reading(context: Optional[GameContext], changed: Collection[str] = ()) -> Optional[Reading]:
    """
    Every number the parse extracted, grouped and labeled for the user, or None if there are none.
    `changed` holds the ids of the numbers the user set.
    """
    if context is None:
        return None
    written = _numbers_in(getattr(context, "raw_scenario", "") or "")
    entries = []
    for entry_id, description, value in audit_entries(context)[:MAX_ENTRIES]:
        group, label = _group_and_label(context, entry_id, description)
        # A loss is written without its sign ("I lose 40"), so compare magnitudes.
        in_text = round(abs(float(value)), 6) in written
        source = "changed" if entry_id in changed else "text" if in_text else "inferred"
        entries.append(ReadingEntry(id=entry_id, group=group, label=label, value=float(value), source=source))
    if not entries:
        return None
    return Reading(entries=entries, matrix=_payoff_matrix(context))
