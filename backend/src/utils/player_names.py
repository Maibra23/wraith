"""
Grammar for player names in sentences. Players are often called "You" (or "You (buyer)"),
which takes different grammar from a name. The frontend twin is frontend/src/lib/player-names.ts.
"""

from __future__ import annotations

import re

_YOU = re.compile(r"you(\s*\(.*\))?", re.IGNORECASE)
_IRREGULAR = {"is": "are", "has": "have", "does": "do"}


def is_you(name: str) -> bool:
    return bool(_YOU.fullmatch(name.strip()))


def subject(name: str) -> str:
    """The name inside a sentence: "you" for "You", otherwise the name itself."""
    return "you" if is_you(name) else name


def possessive(name: str, start: bool = False) -> str:
    """"Sam's", or "your" for "You" ("Your" when `start` is set)."""
    if not is_you(name):
        return f"{name}'s"
    return "Your" if start else "your"


def verb_for(name: str, verb: str) -> str:
    """Agree a third-person verb with the player: "Sam pays", "You pay"."""
    if not is_you(name):
        return verb
    return _IRREGULAR.get(verb, verb[:-1])
