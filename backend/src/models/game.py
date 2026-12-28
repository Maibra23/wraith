"""
Game theory models for internal processing.

These models represent the structured game elements extracted
from natural language scenarios and the solutions computed.
"""

import logging
import re
from itertools import product
from typing import Any, Dict, List, Literal, Optional, Tuple

from pydantic import BaseModel, Field, field_validator, model_validator

from backend.src.utils.player_names import possessive, subject

logger = logging.getLogger(__name__)


class Player(BaseModel):
    """
    A player in the game.
    
    Represents a decision-maker with a distinct identity and role.
    
    Example:
        {
            "id": "player_1",
            "label": "Employee",
            "role": "Job candidate negotiating salary"
        }
    
    Attributes:
        id: Unique identifier for the player (e.g., "player_1", "player_2").
            Used as key in payoff and strategy dictionaries.
        label: Human-readable name for display (e.g., "Employee", "Employer").
        role: Optional additional context about the player's situation.
    """
    
    id: str = Field(
        ...,
        description="Unique player identifier (e.g., player_1)"
    )
    label: str = Field(
        ...,
        description="Human-readable player name"
    )
    role: Optional[str] = Field(
        default=None,
        description="Additional context about player's role"
    )


class Payoff(BaseModel):
    """
    A payoff for a specific outcome.
    
    Represents the value a player receives from a particular
    combination of actions (action profile).
    
    Example:
        {
            "player": "player_1",
            "outcome": "Accept offer",
            "value": 55000.0,
            "unit": "USD"
        }
    
    Attributes:
        player: ID of the player receiving this payoff.
        outcome: Description of the action profile or outcome.
        value: Numeric payoff value.
        unit: Optional unit for the value (e.g., "USD", "points").
    """
    
    player: str = Field(
        ...,
        description="Player ID receiving this payoff"
    )
    outcome: str = Field(
        ...,
        description="Action profile or outcome description"
    )
    value: float = Field(
        ...,
        description="Numeric payoff value"
    )
    unit: Optional[str] = Field(
        default=None,
        description="Unit for the value (e.g., USD, points)"
    )


class CountPayoff(BaseModel):
    """One entry of a group payoff rule: own action, how many players IN TOTAL chose the counted action, payoff."""

    action: str = Field(..., description="The player's own action")
    total: int = Field(
        ..., ge=0,
        description="How many players in total chose the counted action, including this player if they did",
    )
    value: float = Field(..., description="Payoff to this player")


# Large groups (a town, 100 bar regulars) are solved by head-count, not by listing every person
MAX_GROUP_SIZE = 10_000


class GroupRuleAmounts(BaseModel):
    """
    A group payoff rule given as amounts; code works out every case (the model only reads numbers,
    it doesn't add them up). A player's payoff, with `total` = how many players in all chose the
    counted action (themselves included if they did):
        own_amount (if they chose the counted action) + per_count_amount * total
        + threshold_amount (if threshold is set and total >= threshold)
        + crowd_amount (if they chose the counted action, crowd_limit is set and total > crowd_limit)
    """

    own_amount: float = Field(0.0, description="Added for choosing the counted action (a cost is negative)")
    per_count_amount: float = Field(0.0, description="Added to everyone for each player choosing the counted action")
    threshold: Optional[int] = Field(None, ge=0, description="At least this many must choose the counted action (0 = none)")
    threshold_amount: float = Field(0.0, description="Added to everyone once the threshold is reached")
    crowd_limit: Optional[int] = Field(
        None, ge=0, description="More than this many choosing the counted action makes it crowded (0 = no limit)"
    )
    crowd_amount: float = Field(
        0.0, description="Added to each player who chose the counted action when it is crowded (usually negative)"
    )


class GroupPayoffRule(BaseModel):
    """
    Payoffs of a symmetric group game (public goods, volunteer, commons) as a rule:
    a player's payoff depends only on their own action and how many players in total chose
    `counted_action` (counted the way scenarios say it: "with three contributors, ...").
    Complete with 2 x N entries, far shorter than listing every profile.
    """

    counted_action: str = Field(..., description="The action whose count matters (e.g. 'Contribute')")
    payoffs: List[CountPayoff] = Field(default_factory=list)
    group_size: Optional[int] = Field(
        default=None,
        description="Everyone in the group, when it is larger than the representative players listed",
    )

    @field_validator("group_size", mode="before")
    @classmethod
    def usable_group_size(cls, v: Any) -> Optional[int]:
        """A size that can't be a group (2, -5, 'many', beyond MAX_GROUP_SIZE) is ignored, not fatal."""
        size = _as_number(v)
        return int(size) if size is not None and 3 <= size <= MAX_GROUP_SIZE else None
    amounts: Optional[GroupRuleAmounts] = Field(
        default=None, description="The rule as amounts; turned into `payoffs` by code when the parse is read"
    )


class PayoffComponent(BaseModel):
    """
    One amount from the scenario ("checking costs the city $10"), with the choices it depends on.
    Code adds the amounts up for every combination of choices, so the model never does arithmetic.
    """

    player: str = Field(..., description="Player id who receives (or pays, if negative) the amount")
    amount: float = Field(..., description="The amount; costs and fines are negative")
    when: Dict[str, str] = Field(
        default_factory=dict,
        description="Player id -> action under which the amount applies; empty means always",
    )
    label: Optional[str] = Field(default=None, description="What the amount is, in the scenario's words")


class PriceNegotiation(BaseModel):
    """Price negotiation limits: the most the buyer will pay and the least the seller will take."""

    buyer: str = Field(..., description="Player id of the buyer")
    seller: str = Field(..., description="Player id of the seller")
    buyer_max: float = Field(..., description="Highest price the buyer would pay (e.g. their alternative's price)")
    seller_min: float = Field(..., description="Lowest price the seller would accept (e.g. their cost)")


class SignalType(BaseModel):
    name: str = Field(..., description="Private type of the sender (e.g. 'High ability', 'Good mood')")
    prior: float = Field(..., ge=0.0, le=1.0, description="Probability of this type")


class SignalPayoff(BaseModel):
    type: str
    message: Optional[str] = Field(
        default=None,
        description="Message sent; None = the same payoff for every message (cheap talk)",
    )
    response: str
    sender: float = Field(..., description="Sender's payoff")
    receiver: float = Field(..., description="Receiver's payoff")


class SignalCost(BaseModel):
    type: str
    message: str
    cost: float


class SignalAmounts(BaseModel):
    """
    A signal sent before a payment (a certificate before a wage offer): what each type is really
    worth, what each response pays, and what each message costs each type. Payoffs follow from
    these: the sender gets the pay minus their message cost; the receiver, who wants to pay each
    person what they're worth, loses the gap between pay and worth.
    """

    worth: Dict[str, float] = Field(default_factory=dict, description="type -> what that type is worth")
    response_pay: Dict[str, float] = Field(default_factory=dict, description="response -> amount paid")
    message_cost: List[SignalCost] = Field(default_factory=list, description="cost of a message to a type")
    by_type_response: List["TypeResponsePayoff"] = Field(
        default_factory=list,
        description="Cheap talk: payoffs per type x response, the same for every message",
    )


class TypeResponsePayoff(BaseModel):
    type: str
    response: str
    sender: float
    receiver: float


SignalAmounts.model_rebuild()


class SignalingStructure(BaseModel):
    """
    Signaling game: the sender privately knows their type, sends a message, the receiver
    sees only the message and responds. Payoffs are listed per (type, message, response).
    """

    sender: str = Field(..., description="Player id of the sender (informed player)")
    receiver: str = Field(..., description="Player id of the receiver")
    types: List[SignalType] = Field(default_factory=list)
    payoffs: List[SignalPayoff] = Field(default_factory=list)
    amounts: Optional[SignalAmounts] = None


_TEXT_NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|m|million)?\b", re.I)
_TEXT_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}


def _numbers_in_text(text: str) -> set:
    """Every number the text states ("$25,000", "25k", "2 million"), as floats."""
    found = set()
    for number, suffix in _TEXT_NUMBER.findall(text or ""):
        try:
            value = float(number.replace(",", ""))
        except ValueError:
            continue
        found.add(value)
        if suffix:
            found.add(value * _TEXT_SCALE[suffix.lower()])
    return found


def _apply_signal_amounts(
    sig: "SignalingStructure", actions: Dict[str, List[str]], text: str = ""
) -> Optional[str]:
    """
    "LLM for language, code for math" for signals before a payment: when the parse gives the
    amounts (worth per type, pay per response, message costs), every type x message x response
    payoff is computed here. Hand-written tables mixed up signs and costs. Amounts that don't
    cover every type and response are ignored, and the listed payoffs stay. Returns a warning when
    a message cost is missing.
    """
    amounts = sig.amounts
    if amounts is None:
        return None
    type_names = [t.name for t in sig.types]
    messages = list(actions.get(sig.sender) or [])
    responses = list(actions.get(sig.receiver) or [])
    if amounts.by_type_response:
        # Cheap talk: the message can't change any payoff, so one table per type x response
        # is copied to every message
        table = {(e.type, e.response): e for e in amounts.by_type_response}
        if messages and all((t, r) in table for t in type_names for r in responses):
            sig.payoffs = [
                SignalPayoff(type=t, message=m, response=r,
                             sender=table[(t, r)].sender, receiver=table[(t, r)].receiver)
                for t in type_names for m in messages for r in responses
            ]
        return None
    if (
        not type_names or not messages or not responses
        or any(t not in amounts.worth for t in type_names)
        or any(r not in amounts.response_pay for r in responses)
    ):
        return None
    # Worth, pay and costs must be amounts the scenario states: a number found nowhere in the text
    # (a cost the user never gave) would be an invented payoff, so the amounts are not used
    stated = _numbers_in_text(text)
    used = list(amounts.worth.values()) + list(amounts.response_pay.values())
    used += [abs(c.cost) for c in amounts.message_cost]
    if any(v != 0 and abs(v) not in stated for v in used):
        return None
    cost = {(c.type, c.message): c.cost for c in amounts.message_cost}
    # A message without any cost is free. One that has a cost for some types only has a gap.
    for m in messages:
        missing = [t for t in type_names if (t, m) not in cost]
        if missing and len(missing) < len(type_names):
            return f"The cost of '{m}' for '{missing[0]}' is missing. Add it for an exact answer."
    sig.payoffs = [
        SignalPayoff(
            type=t,
            message=m,
            response=r,
            sender=amounts.response_pay[r] - abs(cost.get((t, m), 0.0)),
            receiver=-abs(amounts.response_pay[r] - amounts.worth[t]),
        )
        for t in type_names for m in messages for r in responses
    ]
    if not any(c.cost for c in amounts.message_cost):
        return "The text gives no cost for any message, so the calculation treats all of them as free."
    return None


def _receiver_ignores_message(sig: "SignalingStructure") -> bool:
    """True when every (type, response) gives the receiver one payoff, whichever message was sent."""
    seen: Dict[Tuple[str, str], float] = {}
    for p in sig.payoffs:
        key = (p.type, p.response)
        if key in seen and abs(seen[key] - p.receiver) > 1e-9:
            return False
        seen.setdefault(key, p.receiver)
    return True


def _player_actions(data: Dict[str, Any]) -> Tuple[List[str], Dict[str, Dict[str, str]]]:
    """Player ids in order, and per player a lower-case -> canonical action-name map."""
    ids = [p.get("id") if isinstance(p, dict) else getattr(p, "id", None) for p in data.get("players") or []]
    ids = [i for i in ids if i]
    actions = data.get("actions") or {}
    canon = {
        pid: {" ".join(str(a).lower().split()): str(a) for a in (actions.get(pid) or [])}
        for pid in ids
    }
    return ids, canon


def _names(data: Dict[str, Any]) -> Dict[str, str]:
    """Player id -> name, as read by the parse."""
    names = {}
    for p in data.get("players") or []:
        pid, name = (p.get("id"), p.get("label")) if isinstance(p, dict) else (p.id, p.label)
        names[pid] = name or pid
    return names


def _warn(data: Dict[str, Any], message: str) -> None:
    data["coercion_warnings"] = list(data.get("coercion_warnings") or []) + [message]


def _as_number(value: Any) -> Optional[float]:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


def _apply_payoff_components(data: Dict[str, Any]) -> None:
    components = data.get("payoff_components")
    data["payoff_components"] = None  # consumed here; `payoffs` holds the result
    if not isinstance(components, list) or not components:
        return
    # One choice each, made at the same time: in turn-based games amounts depend on the path
    # (what was sent, which round), which a flat list of amounts can't express
    if str(data.get("timing", "")).lower() != "simultaneous":
        return
    ids, canon = _player_actions(data)
    if len(ids) not in (2, 3) or any(not canon[pid] for pid in ids):
        return
    valid, unusable = [], []
    for c in components:
        unusable.append(c)
        if not isinstance(c, dict) or c.get("player") not in canon:
            continue
        amount = _as_number(c.get("amount"))
        when = c.get("when") or {}
        if amount is None or not isinstance(when, dict):
            continue
        conditions = {}
        for pid, action in when.items():
            key = " ".join(str(action).lower().split())
            if pid not in canon or key not in canon[pid]:
                conditions = None
                break
            conditions[pid] = canon[pid][key]
        if conditions is not None:
            valid.append((c["player"], amount, conditions))
            unusable.pop()
    # Every player needs at least one amount, or the list is partial and the table would be wrong
    if {pid for pid, _, _ in valid} != set(ids):
        return
    unit = next((p.get("unit") for p in data.get("payoffs") or [] if isinstance(p, dict) and p.get("unit")), None)
    payoffs, without_amount = [], []
    for profile in product(*[list(canon[pid].values()) for pid in ids]):
        chosen = dict(zip(ids, profile))
        outcome = ", ".join(profile)
        for pid in ids:
            matching = [a for who, a, cond in valid if who == pid and all(chosen[k] == v for k, v in cond.items())]
            if not matching:
                without_amount.append((pid, outcome))
            payoffs.append({"player": pid, "outcome": outcome, "value": sum(matching), "unit": unit})
    data["payoffs"] = payoffs
    data["payoffs_computed"] = True
    if unusable:
        label = next((c["label"] for c in unusable if isinstance(c, dict) and c.get("label")), None)
        example = f", such as '{label}'" if label else ""
        _warn(data, f"{len(unusable)} of the {len(components)} amounts could not be used{example}. "
                    "Check the payoffs in the reading.")
    if without_amount:
        pid, outcome = without_amount[0]
        rest = len(without_amount) - 1
        more = f" The same goes for {rest} more payoff{'s' if rest > 1 else ''}." if rest else ""
        _warn(data, f"{PAYOFF_NOT_GIVEN} {subject(_names(data)[pid])} in the case '{outcome}', "
                    f"so the calculation uses nothing (0).{more}")


def _drop_entries_without_numbers(data: Dict[str, Any]) -> None:
    """
    One unknown number in a group rule or a signaling table leaves out that entry only. The solver
    then says how many cases have no payoff, instead of losing the whole table.
    """
    for field_name, needed in (("group_payoff_rule", ("value", "total")), ("signaling", ("sender", "receiver"))):
        structure = data.get(field_name)
        entries = structure.get("payoffs") if isinstance(structure, dict) else None
        if isinstance(entries, list):
            structure["payoffs"] = [
                e for e in entries
                if not isinstance(e, dict) or all(_as_number(e.get(k)) is not None for k in needed)
            ]
    rule = data.get("group_payoff_rule")
    if isinstance(rule, dict) and isinstance(rule.get("amounts"), dict):
        # null means "not part of this rule", for example no threshold
        rule["amounts"] = {k: v for k, v in rule["amounts"].items() if v is not None}


def _structure_gap(field_name: str, value: Any) -> Optional[str]:
    """What is missing in a half-filled structure, or None when it held nothing worth mentioning."""
    if not isinstance(value, dict):
        return None
    if field_name == "price_negotiation":
        limits = {
            "The highest price the buyer would pay": value.get("buyer_max"),
            "The lowest price the seller would accept": value.get("seller_min"),
        }
        missing = [text for text, number in limits.items() if _as_number(number) is None]
        return f"{missing[0]} is missing. Add it for an exact answer." if len(missing) == 1 else None
    if field_name == "signaling":
        for t in value.get("types") or []:
            if isinstance(t, dict) and t.get("name") and _as_number(t.get("prior")) is None:
                return f"The chance of '{t['name']}' is missing. Add it for an exact answer."
    if value.get("payoffs") or value.get("amounts"):
        return "Some of the payoffs could not be read. Check the numbers in the reading."
    return None


def _group_size(rule: Dict[str, Any], listed: int) -> int:
    """Players the rule covers: the stated group size when it exceeds the representatives listed."""
    size = _as_number(rule.get("group_size"))
    if size is None or size <= listed or size > MAX_GROUP_SIZE:
        rule["group_size"] = None  # a size no bigger than the listed players adds nothing
        return listed
    rule["group_size"] = int(size)
    return int(size)


def _apply_group_rule_amounts(data: Dict[str, Any]) -> None:
    rule = data.get("group_payoff_rule")
    if isinstance(rule, dict) and "group_size" in rule:
        _group_size(rule, len(_player_actions(data)[0]))  # an unusable size is cleared, not fatal
    if not isinstance(rule, dict) or not isinstance(rule.get("amounts"), dict):
        return
    amounts = rule.get("amounts") or {}
    rule["amounts"] = None  # consumed here; `payoffs` holds the result
    ids, canon = _player_actions(data)
    n = _group_size(rule, len(ids))
    counted_key = " ".join(str(rule.get("counted_action", "")).lower().split())
    first = canon.get(ids[0], {}) if ids else {}
    if len(ids) < 3 or n < 3 or len(first) != 2 or counted_key not in first:
        return
    counted = first[counted_key]
    other = next(a for k, a in first.items() if k != counted_key)
    given = {
        key: _as_number(amounts.get(key))
        for key in ("own_amount", "per_count_amount", "threshold_amount", "crowd_amount")
    }
    own, per, bonus, crowd_amount = (v or 0.0 for v in given.values())
    threshold = amounts.get("threshold")
    threshold = int(threshold) if _as_number(threshold) is not None else None
    if threshold is not None and threshold <= 0:
        threshold = None  # models write 0 for "no threshold"
    crowd = amounts.get("crowd_limit")
    crowd = int(crowd) if _as_number(crowd) is not None and _as_number(crowd) > 0 else None
    # A limit without its amount, or a rule without any amount, has a number missing
    gap = None
    if threshold is not None and given["threshold_amount"] is None:
        gap = f"what everybody gets once {threshold} choose '{counted}'"
    elif crowd is not None and given["crowd_amount"] is None:
        gap = f"what changes when more than {crowd} choose '{counted}'"
    elif not any(given.values()):
        gap = f"what '{counted}' changes for each person"
    if gap:
        _warn(data, f"The text does not say {gap}. Add this number for an exact answer.")
        return
    if given["own_amount"] is None:
        _warn(data, f"The text gives no cost or gain for choosing '{counted}' itself, "
                    "so the calculation uses nothing (0).")

    def value(chose_counted: bool, total: int) -> float:
        v = (own if chose_counted else 0.0) + per * total
        if threshold is not None and total >= threshold:
            v += bonus
        if chose_counted and crowd is not None and total > crowd:
            v += crowd_amount
        return v

    entries = [{"action": counted, "total": k, "value": value(True, k)} for k in range(1, n + 1)]
    entries += [{"action": other, "total": k, "value": value(False, k)} for k in range(0, n)]
    rule["counted_action"] = counted
    rule["payoffs"] = entries


# Starts the note about payoffs that were counted as 0; an auction or a price deal never uses those
PAYOFF_NOT_GIVEN = "The text gives no amount for"


class GameContext(BaseModel):
    """
    Structured game elements extracted from scenario.
    
    This is what the LLM outputs when parsing the natural language
    scenario into formal game theory elements.
    
    Example:
        {
            "raw_scenario": "I'm negotiating my salary with a new employer...",
            "players": [
                {"id": "player_1", "label": "Employee"},
                {"id": "player_2", "label": "Employer"}
            ],
            "actions": {
                "player_1": ["Accept", "Counter", "Walk away"],
                "player_2": ["Increase offer", "Hold firm", "Withdraw"]
            },
            "payoffs": [...],
            "timing": "sequential",
            "information": "complete",
            "outside_options": {"player_1": 50000.0, "player_2": 0.0},
            "power_dynamics": "Employer has more leverage due to other candidates",
            "constraints": ["Must decide within 48 hours"],
            "confidence": 0.85,
            "ambiguities": ["Exact BATNA value unclear"]
        }
    
    Attributes:
        raw_scenario: Original natural language scenario text. Used for
                      keyword-based classification and context preservation.
        players: List of players in the game (2-5 players).
        actions: Mapping of player ID to their available actions.
        payoffs: List of payoff values for different outcomes.
        timing: Game timing - "simultaneous", "sequential", or "repeated".
        information: Information structure - "complete", "incomplete", 
                     or "asymmetric".
        outside_options: BATNA (best alternative to negotiated agreement)
                         values per player. Used for bargaining game detection.
        power_dynamics: Description of power asymmetries between players.
        constraints: List of constraints mentioned in the scenario.
        confidence: Confidence in the extraction (0.0-1.0).
        ambiguities: List of unclear elements that may affect analysis.
    """
    
    raw_scenario: str = Field(
        default="",
        description="Original natural language scenario text for classification"
    )
    players: List[Player] = Field(
        ...,
        description="Players in the game (2-5 required)"
    )
    actions: Dict[str, List[str]] = Field(
        ...,
        description="Player ID to list of available actions"
    )
    payoffs: List[Payoff] = Field(
        default_factory=list,
        description="Payoff values for outcomes"
    )
    payoffs_computed: bool = Field(
        default=False,
        description="True when the payoffs were added up here from the amounts in payoff_components"
    )
    timing: str = Field(
        ...,
        description="Game timing: simultaneous, sequential, or repeated"
    )
    information: str = Field(
        ...,
        description="Information structure: complete, incomplete, or asymmetric"
    )
    outside_options: Optional[Dict[str, float]] = Field(
        default=None,
        description="BATNA (best alternative) values per player ID"
    )
    power_dynamics: Optional[str] = Field(
        default=None,
        description="Description of power asymmetries between players"
    )
    constraints: List[str] = Field(
        default_factory=list,
        description="Any constraints mentioned in the scenario"
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Extraction confidence (0.0-1.0)"
    )
    ambiguities: List[str] = Field(
        default_factory=list,
        description="Unclear elements that may affect analysis"
    )
    coercion_warnings: List[str] = Field(
        default_factory=list,
        description="Warnings about data coercion during parsing (e.g., invalid BATNA values)"
    )
    group_payoff_rule: Optional[GroupPayoffRule] = Field(
        default=None,
        description="Symmetric group games: payoff by own action and total number of players choosing the counted action"
    )
    payoff_components: Optional[List[PayoffComponent]] = Field(
        default=None,
        description="Separate amounts and the choices they depend on; code sums them into `payoffs`",
    )
    price_negotiation: Optional[PriceNegotiation] = Field(
        default=None,
        description="Price negotiations: buyer's maximum and seller's minimum price"
    )
    signaling: Optional[SignalingStructure] = Field(
        default=None,
        description="Signaling games: sender types, priors and payoffs per (type, message, response)"
    )
    parse_corrections: List[str] = Field(
        default_factory=list,
        description="Payoffs corrected by the post-parse check against the scenario text"
    )

    @field_validator("outside_options", mode="before")
    @classmethod
    def normalize_outside_options(cls, v: Any) -> Any:
        """
        Accept LLM output where BATNA (best alternative to negotiated agreement) values
        may be null or text. Such a value is unknown, so it is left out and never set to 0;
        detect_coercion_warnings tells the user about it.
        """
        if v is None:
            return None
        if not isinstance(v, dict):
            return v
        cleaned = {k: _as_number(x) for k, x in v.items()}
        return {k: x for k, x in cleaned.items() if x is not None}

    @field_validator('players')
    @classmethod
    def must_have_valid_player_count(cls, v: List[Player]) -> List[Player]:
        """
        Validate player count is within bounds.
        
        Games must have 2-5 players. Single-player scenarios are
        decision problems, not games. More than 5 players becomes
        computationally intractable.
        
        Args:
            v: List of players
            
        Returns:
            Validated player list
            
        Raises:
            ValueError: If player count is outside 2-5 range
        """
        if len(v) < 2:
            raise ValueError('Game must have at least 2 players')
        if len(v) > 5:
            raise ValueError('Maximum 5 players supported')
        return v
    
    @field_validator('timing')
    @classmethod
    def validate_timing(cls, v: str) -> str:
        """
        Validate timing is a recognized value.
        
        Args:
            v: Timing string
            
        Returns:
            Validated timing string
            
        Raises:
            ValueError: If timing is not recognized
        """
        valid_timings = ['simultaneous', 'sequential', 'repeated']
        if v not in valid_timings:
            raise ValueError(f'Timing must be one of: {valid_timings}')
        return v
    
    @field_validator('information')
    @classmethod
    def validate_information(cls, v: str) -> str:
        """
        Validate information structure is a recognized value.

        Args:
            v: Information structure string

        Returns:
            Validated information string

        Raises:
            ValueError: If information structure is not recognized
        """
        valid_info = ['complete', 'incomplete', 'asymmetric']
        if v not in valid_info:
            raise ValueError(f'Information must be one of: {valid_info}')
        return v

    @model_validator(mode='before')
    @classmethod
    def detect_coercion_warnings(cls, data: Any) -> Any:
        """
        Tell the user about a BATNA (best alternative to negotiated agreement) given in words.
        A null needs no warning here: the solvers name a missing value when they need it.
        """
        if not isinstance(data, dict):
            return data
        outside_options = data.get('outside_options')
        if isinstance(outside_options, dict):
            names = _names(data)
            for player_id, value in outside_options.items():
                if value is not None and _as_number(value) is None:
                    who = possessive(names.get(player_id, player_id), start=True)
                    _warn(data, f"{who} alternative to an agreement ('{value}') is not a number, "
                                "so it was left out.")
        return data

    @model_validator(mode='before')
    @classmethod
    def build_payoffs_from_amounts(cls, data: Any) -> Any:
        """
        "LLM for language, code for math": when the parse lists the scenario's amounts
        (payoff_components, or a group rule's amounts), the payoff table is computed here.
        Hand-added totals were where misreadings happened (a cost applied to one outcome but
        not another). A partial list is ignored rather than trusted.
        """
        if not isinstance(data, dict):
            return data
        _apply_payoff_components(data)
        _apply_group_rule_amounts(data)
        return data

    @model_validator(mode='after')
    def expand_message_free_signal_payoffs(self) -> "GameContext":
        """
        Cheap talk: the parse may give one payoff per type x response with no message, since the
        message can't change it. Copying that entry to every message the sender can send is done
        here, so the parse can't tie a payoff to the message by mistake. An entry that does name a
        message is kept as given.
        """
        sig = self.signaling
        if sig is None:
            return self
        note = _apply_signal_amounts(sig, self.actions or {}, self.raw_scenario)
        if note:
            self.coercion_warnings = list(self.coercion_warnings) + [note]
        if not _receiver_ignores_message(sig):
            # The message can't change who the sender really is, so the receiver's payoff for a
            # (type, response) must be the same whatever was said. A table that breaks this was
            # misread: drop it, so no answer is built (and labelled verified) on it.
            self.signaling = None
            self.coercion_warnings = list(self.coercion_warnings) + [
                "The signaling payoffs read from the scenario contradicted each other and were ignored."
            ]
            return self
        if all(p.message is not None for p in sig.payoffs):
            return self
        messages = list((self.actions or {}).get(sig.sender) or [])
        messages += [p.message for p in sig.payoffs if p.message is not None and p.message not in messages]
        stated = {(p.type, p.message, p.response) for p in sig.payoffs if p.message is not None}
        expanded = [p for p in sig.payoffs if p.message is not None]
        for p in sig.payoffs:
            if p.message is not None:
                continue
            for m in messages:
                if (p.type, m, p.response) not in stated:
                    expanded.append(p.model_copy(update={"message": m}))
        sig.payoffs = expanded
        return self

    @model_validator(mode='before')
    @classmethod
    def drop_symbolic_payoffs(cls, data: Any) -> Any:
        """
        When the scenario gives no number for an outcome (an unknown offer "x"), some models write
        a symbol or formula ("x", "1000 - x") or null as the value. Such a payoff is dropped with a
        warning, so one unknown amount neither fails the whole parse nor turns into an invented number.
        """
        if not isinstance(data, dict) or not isinstance(data.get('payoffs'), list):
            return data
        kept, dropped = [], []
        for p in data['payoffs']:
            if isinstance(p, dict) and 'value' in p and _as_number(p['value']) is None:
                dropped.append(p)
            else:
                kept.append(p)
        if dropped:
            examples = ", ".join(f"'{p['value']}'" for p in dropped[:3] if p['value'] is not None)
            what = "1 payoff that was not a number" if len(dropped) == 1 else (
                f"{len(dropped)} payoffs that were not numbers")
            msg = f"Left out {what}{f' ({examples})' if examples else ''}. State amounts as numbers for a full analysis."
            logger.info(msg)
            data['payoffs'] = kept
            _warn(data, msg)
        return data

    @model_validator(mode='before')
    @classmethod
    def drop_incomplete_structures(cls, data: Any) -> Any:
        """
        The optional structures (group payoff rule, price limits, signaling types) are extras
        on top of the core parse; the LLM sometimes fills them halfway (e.g. a buyer of null).
        An incomplete one is dropped so it can never make the whole parse fail. When it held
        numbers, the user is told what is missing.
        """
        if not isinstance(data, dict):
            return data
        _drop_entries_without_numbers(data)
        for field_name, model in (
            ("group_payoff_rule", GroupPayoffRule),
            ("price_negotiation", PriceNegotiation),
            ("signaling", SignalingStructure),
        ):
            value = data.get(field_name)
            if value is None or isinstance(value, model):
                continue
            try:
                model.model_validate(value)
            except Exception as e:
                logger.info("Dropping incomplete %s from parse: %s", field_name, str(e).splitlines()[0])
                gap = _structure_gap(field_name, value)
                if gap:
                    _warn(data, gap)
                data[field_name] = None
        return data


class GameClassification(BaseModel):
    """
    Game type classification result.
    
    Output of the classification step, identifying which game theory
    model best fits the scenario.
    
    Example:
        {
            "primary_classification": "nash_bargaining",
            "confidence": 0.85,
            "reasoning": "Two-party negotiation with clear reservation values",
            "alternative_classifications": [
                {"type": "ultimatum_game", "confidence": 0.6}
            ],
            "key_features": ["bilateral", "divisible_surplus", "known_batna"]
        }
    
    Attributes:
        primary_classification: Name of the primary game type.
        confidence: Confidence in primary classification (0.0-1.0).
        reasoning: Explanation of why this classification fits.
        alternative_classifications: Other possible classifications
                                     with their confidence scores.
        key_features: Features of the scenario that drove classification.
    """
    
    primary_classification: str = Field(
        ...,
        description="Primary game type name"
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Classification confidence (0.0-1.0)"
    )
    reasoning: str = Field(
        ...,
        description="Why this classification was chosen"
    )
    alternative_classifications: List[Dict] = Field(
        default_factory=list,
        description="Alternative classifications with confidence"
    )
    key_features: List[str] = Field(
        default_factory=list,
        description="Key features that drove classification"
    )


class EquilibriumResult(BaseModel):
    """
    Game theory equilibrium solution.
    
    Output of the solver, describing the stable outcome where
    no player has incentive to unilaterally deviate.
    
    Example:
        {
            "equilibrium_type": "nash",
            "strategies": {"player_1": "counter_offer", "player_2": "accept"},
            "payoffs": {"player_1": 58000.0, "player_2": -58000.0},
            "is_pure_strategy": true,
            "is_pareto_optimal": true,
            "stability_explanation": "Neither party can improve by deviating"
        }
    
    Attributes:
        equilibrium_type: Type of equilibrium - "nash", "subgame_perfect", 
                          "bayesian", etc.
        strategies: Mapping of player ID to their equilibrium action.
        payoffs: Mapping of player ID to their equilibrium payoff.
        is_pure_strategy: True if equilibrium uses pure (deterministic)
                          strategies, False if mixed (probabilistic).
        is_pareto_optimal: True if no outcome makes everyone better off.
                           None if not determined.
        stability_explanation: Human-readable explanation of why this
                               equilibrium is stable.
    """
    
    equilibrium_type: str = Field(
        ...,
        description="Type of equilibrium (nash, subgame_perfect, bayesian)"
    )
    strategies: Dict[str, str] = Field(
        ...,
        description="Player ID to equilibrium action mapping"
    )
    payoffs: Dict[str, float] = Field(
        ...,
        description="Player ID to equilibrium payoff mapping"
    )
    payoffs_meaning: Optional[Literal["bids", "cost_shares"]] = Field(
        default=None,
        description="Set when `payoffs` holds bids or what each person pays, not what they gain"
    )
    expected_gains: Optional[Dict[str, float]] = Field(
        default=None,
        description="Average gain per player, when `payoffs` holds something else and it is known"
    )
    is_pure_strategy: bool = Field(
        ...,
        description="True if pure strategy, False if mixed"
    )
    is_pareto_optimal: Optional[bool] = Field(
        default=None,
        description="True if Pareto optimal, None if not determined"
    )
    stability_explanation: str = Field(
        ...,
        description="Why this equilibrium is stable"
    )
    edge_beliefs: Optional[Dict[str, float]] = Field(
        default=None,
        description="For signaling games: posterior belief per sender action (signal -> probability in [0,1]). Used by game tree visualization."
    )
    receiver_strategy_by_signal: Optional[Dict[str, str]] = Field(
        default=None,
        description="For signaling games: receiver's equilibrium action per observed signal (sender_action -> receiver_action). Used by game tree to highlight contingent strategy."
    )
    sender_strategy_by_type: Optional[Dict[str, str]] = Field(
        default=None,
        description="For signaling games: the message each sender type sends (type -> message)."
    )
    beliefs_by_signal: Optional[Dict[str, Dict[str, float]]] = Field(
        default=None,
        description="For signaling games: receiver's belief over sender types after each message (message -> type -> probability)."
    )
    mixed_strategy: Optional[Dict[str, Dict[str, float]]] = Field(
        default=None,
        description="For mixed equilibria: exact probability per action for each player (the strategy strings are rounded for display)."
    )
    group_counts: Optional[Dict[str, int]] = Field(
        default=None,
        description="Large-group games: how many of the whole group choose each action (strategies then name groups, not players)."
    )
    group_plan: Optional[str] = Field(
        default=None,
        description="Large-group games: the advice as a plan for the group (e.g. 'Agree in advance: 60 of 100 go')."
    )


class BargainingSolution(BaseModel):
    """
    Nash bargaining solution.
    
    Specific to bargaining games, describes the fair division
    of surplus between parties.
    
    Example:
        {
            "equilibrium_split": {"player_1": 58000.0, "player_2": 42000.0},
            "bargaining_power": {"player_1": 0.6, "player_2": 0.4},
            "reservation_values": {"player_1": 50000.0, "player_2": 0.0},
            "total_surplus": 100000.0,
            "deal_reached": true
        }
    
    Attributes:
        equilibrium_split: Mapping of player ID to their share of value.
        bargaining_power: Mapping of player ID to their bargaining power
                          (weights in Nash product, should sum to 1.0).
        reservation_values: Mapping of player ID to their BATNA
                            (best alternative to negotiated agreement).
        total_surplus: Total value to be divided.
        deal_reached: True if a mutually beneficial deal exists.
    """
    
    equilibrium_split: Dict[str, float] = Field(
        ...,
        description="Player ID to their share of value"
    )
    bargaining_power: Dict[str, float] = Field(
        ...,
        description="Player ID to bargaining power (0-1)"
    )
    reservation_values: Dict[str, float] = Field(
        ...,
        description="Player ID to BATNA value"
    )
    total_surplus: float = Field(
        ...,
        description="Total value to be divided"
    )
    deal_reached: bool = Field(
        ...,
        description="Whether a mutually beneficial deal exists"
    )
    terms: Optional[str] = Field(
        default=None,
        description="Plain-language agreement terms (e.g. the agreement price in a price negotiation)"
    )
    
    @field_validator('bargaining_power')
    @classmethod
    def validate_bargaining_power(cls, v: Dict[str, float]) -> Dict[str, float]:
        """
        Validate bargaining power values are valid probabilities.
        
        Each power must be between 0 and 1.
        
        Args:
            v: Bargaining power dictionary
            
        Returns:
            Validated bargaining power dictionary
            
        Raises:
            ValueError: If any power is outside 0-1 range
        """
        for player_id, power in v.items():
            if not 0.0 <= power <= 1.0:
                raise ValueError(
                    f'Bargaining power for {player_id} must be 0-1, got {power}'
                )
        return v

        