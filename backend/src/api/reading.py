"""
"How we read your scenario": every number the AI took from the text, in plain words, so the
user can spot a misread value and correct it. Corrections are written back through the same
entry ids (see `apply_reading_values`) and the game is re-solved without another AI call.
"""

from __future__ import annotations

import re
from itertools import combinations
from typing import Collection, Dict, List, Optional, Set, Tuple

from backend.src.game_theory.definitions import GameType
from backend.src.llm.prompts.audit import audit_entries
from backend.src.models.game import GameContext
from backend.src.models.responses import Reading, ReadingCell, ReadingEntry, ReadingMatrix
from backend.src.solvers.auction import extract_valuations, outside_option_is_value
from backend.src.solvers.bargaining import BargainingSolver
from backend.src.solvers.cooperative import CharacteristicFunction
from backend.src.utils.player_names import possessive, subject

MAX_ENTRIES = 200
MAX_CELLS_TO_FILL = 36

_WALK_AWAY_TYPES = {
    GameType.NASH_BARGAINING, GameType.ULTIMATUM_GAME, GameType.ALTERNATING_OFFERS,
    GameType.DIVIDE_DOLLAR, GameType.KALAI_SMORODINSKY,
}
_AUCTION_TYPES = {
    GameType.FIRST_PRICE_AUCTION, GameType.SECOND_PRICE_AUCTION, GameType.ALL_PAY_AUCTION,
    GameType.COMMON_VALUE_AUCTION,
}
_GROUP_VALUE_TYPES = {GameType.COALITION_GAME, GameType.COST_SHARING_GAME}
# Payoffs of these do not depend on one choice of each player, so a table would ask for the wrong numbers
_NO_TABLE_TYPES = {
    GameType.VOTING_GAME, GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING, GameType.CHEAP_TALK,
    GameType.CENTIPEDE,
}


def _norm(text: str) -> str:
    return " ".join((text or "").lower().split())


def _labels(context: GameContext) -> Dict[str, str]:
    return {p.id: (p.label or p.id) for p in context.players}


def _payoff_matrix(context: GameContext, allow_missing: bool = False) -> Optional[ReadingMatrix]:
    """
    Two-player payoffs as a table, or None when they don't form one. A cell without a payoff also
    gives None, unless `allow_missing`: then the cell gets the id under which the number can be added.
    """
    if len(context.players) != 2 or not (context.payoffs or allow_missing):
        return None
    p1, p2 = context.players[0].id, context.players[1].id
    rows = list((context.actions or {}).get(p1) or [])
    cols = list((context.actions or {}).get(p2) or [])
    if not rows or not cols or (allow_missing and len(rows) * len(cols) > MAX_CELLS_TO_FILL):
        return None
    if allow_missing and any("," in a for a in rows + cols):
        return None  # the added outcome could not be read back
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
            if not allow_missing and (a is None or b is None):
                return None
            line.append(ReadingCell(p1=a or f"M0-{i}-{j}", p2=b or f"M1-{i}-{j}"))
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


def _payoff_label(player: str, outcome: str, labels: Dict[str, str]) -> str:
    """"Driver when: Pay, Check", or for a coalition "Maya alone" and "Maya with James and Sam"."""
    name = labels.get(player, player)
    members = [part.strip() for part in (outcome or "").split(",")]
    if not all(m in labels for m in members):
        return f"{name} when: {outcome}"
    others = [subject(labels[m]) for m in members if m != player]
    if not others:
        return f"{name} alone"
    listed = " and ".join(filter(None, [", ".join(others[:-1]), others[-1]]))
    return f"{name} with {listed}" if player in members else f"{name} when: {listed}"


def _with_role(name: str, role: str) -> str:
    """"Ana (buyer)"; a name that already says it, such as "Seller", stays as it is."""
    return subject(name) if role in name.lower() and subject(name) == name else f"{subject(name)} ({role})"


def _group_and_label(
    context: GameContext, entry_id: str, description: str, game_type: Optional[str] = None
) -> Tuple[str, str]:
    labels = _labels(context)
    if entry_id.startswith("P") and entry_id[1:].isdigit():
        pay = context.payoffs[int(entry_id[1:])]
        return "Payoffs", _payoff_label(pay.player, pay.outcome, labels)
    if entry_id.startswith("G"):
        rule = context.group_payoff_rule
        e = rule.payoffs[int(entry_id[1:])]
        others = e.total - 1 if _norm(e.action) == _norm(rule.counted_action) else e.total
        return ("Payoff by how many choose '" + rule.counted_action + "'",
                f"Choose '{e.action}' while {others} other(s) choose '{rule.counted_action}'")
    if entry_id.startswith("S"):
        sig = context.signaling
        e = sig.payoffs[int(entry_id[1:-1])]
        who = sig.sender if entry_id.endswith("s") else sig.receiver
        return ("Payoffs by private type",
                f"{possessive(labels.get(who, who), start=True)} payoff when type '{e.type}', "
                f"message '{e.message}', response '{e.response}'")
    if entry_id == "PB":
        buyer = context.price_negotiation.buyer
        return "Price limits", f"Most {_with_role(labels.get(buyer, buyer), 'buyer')} would pay"
    if entry_id == "PS":
        seller = context.price_negotiation.seller
        return "Price limits", f"Least {_with_role(labels.get(seller, seller), 'seller')} would accept"
    if entry_id.startswith("O:"):
        pid = entry_id[2:]
        is_value = outside_option_is_value(context, pid, game_type)
        return "What winning is worth" if is_value else "Fallback if there is no deal", labels.get(pid, pid)
    return "Other numbers", description


def changed_entries(before: Optional[GameContext], after: Optional[GameContext]) -> Set[str]:
    """Ids of the numbers that differ between two versions of the same game, or were added to it."""
    if before is None or after is None:
        return set()
    old = {entry_id: value for entry_id, _, value in audit_entries(before)}
    return {entry_id for entry_id, _, value in audit_entries(after) if old.get(entry_id) != value}


def missing_entries(context: GameContext, game_type: Optional[str]) -> Tuple[List[ReadingEntry], Optional[ReadingMatrix]]:
    """
    The numbers this kind of game needs and the text left out, for the user to fill in, with the
    payoff table when the gaps are in one. The ids are read by _set_audited_value in llm/service.py.
    """
    try:
        gt = GameType(game_type)
    except ValueError:
        return [], None
    labels = _labels(context)

    def missing(entry_id: str, group: str, label: str) -> ReadingEntry:
        return ReadingEntry(id=entry_id, group=group, label=label, value=None, source="missing")

    if gt in _WALK_AWAY_TYPES:
        if context.price_negotiation:
            return [], None
        total, half = BargainingSolver._infer_total_value(context)
        index = {pay.outcome: k for k, pay in enumerate(context.payoffs)}
        deals = [] if total is not None else [
            missing(f"H{index[outcome]}", "Payoffs", _payoff_label(pid, outcome, labels)) for outcome, pid in half
        ]
        known = context.outside_options or {}
        return deals + [
            missing(f"O:{p.id}", "Fallback if there is no deal", labels[p.id])
            for p in context.players if p.id not in known
        ], None
    if gt in _GROUP_VALUE_TYPES:
        values = CharacteristicFunction.from_context(context).values
        ids = [p.id for p in context.players]
        groups = [g for size in range(1, len(ids) + 1) for g in combinations(range(len(ids)), size)]
        return [
            missing("C" + "-".join(map(str, g)), "Payoffs",
                    _payoff_label(ids[g[0]], ", ".join(ids[k] for k in g), labels))
            for g in groups if frozenset(ids[k] for k in g) not in values
        ], None
    if gt in _AUCTION_TYPES:
        worth = extract_valuations(context)
        return [
            missing(f"O:{p.id}", "What winning is worth", labels[p.id])
            for p in context.players if p.id not in worth and p.id not in (context.outside_options or {})
        ], None
    if gt in _NO_TABLE_TYPES or context.group_payoff_rule or context.signaling:
        return [], None
    matrix = _payoff_matrix(context, allow_missing=True)
    if matrix is None:
        return [], None
    entries = []
    for row, line in zip(matrix.rows, matrix.cells):
        for col, cell in zip(matrix.cols, line):
            for p, entry_id in zip(context.players, (cell.p1, cell.p2)):
                if entry_id.startswith("M"):
                    entries.append(missing(entry_id, "Payoffs", _payoff_label(p.id, f"{row}, {col}", labels)))
    return entries, matrix


def build_reading(
    context: Optional[GameContext],
    changed: Collection[str] = (),
    game_type: Optional[str] = None,
    solved_exactly: bool = True,
) -> Optional[Reading]:
    """
    Every number the parse extracted, grouped and labeled for the user, or None if there are none.
    `changed` holds the ids of the numbers the user set. `game_type` separates what an item is
    worth to a bidder from what a negotiator falls back on. When the game was not `solved_exactly`,
    the numbers it still needs are listed without a value.
    """
    if context is None:
        return None
    written = _numbers_in(getattr(context, "raw_scenario", "") or "")
    entries = []
    for entry_id, description, value in audit_entries(context)[:MAX_ENTRIES]:
        group, label = _group_and_label(context, entry_id, description, game_type)
        # A loss is written without its sign ("I lose 40"), so compare magnitudes.
        in_text = round(abs(float(value)), 6) in written
        source = "changed" if entry_id in changed else "text" if in_text else "inferred"
        entries.append(ReadingEntry(id=entry_id, group=group, label=label, value=float(value), source=source))
    missing, matrix = ([], None) if solved_exactly else missing_entries(context, game_type)
    entries += missing
    if not entries:
        return None
    return Reading(entries=entries, matrix=matrix or _payoff_matrix(context))
