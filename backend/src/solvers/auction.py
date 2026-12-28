"""
Auction solver (first-price, second-price, all-pay).

Provides AuctionSetup, first_price_equilibrium, second_price_equilibrium,
and AuctionSolver for sealed-bid auctions.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Union

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext, _numbers_in_text
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.utils.formatting import format_share


@dataclass
class AuctionSetup:
    """Setup for an auction: valuations, type, and number of bidders."""

    valuations: Dict[str, float]
    auction_type: str  # "first_price", "second_price", "ascending", "descending", "all_pay"
    num_bidders: int


def first_price_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in first-price sealed-bid auction (uniform private values).

    b*(v) = v × (n-1)/n. Returns optimal bid per bidder.
    """
    n = max(1, setup.num_bidders)
    return {
        bidder: value * (n - 1) / n
        for bidder, value in setup.valuations.items()
    }


def all_pay_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in all-pay auction (independent private values, uniform on [0, v_max]).

    b*(v) = (n-1)/n × v^n / v_max^(n-1), with v_max the highest stated value.
    """
    n = max(2, setup.num_bidders)
    v_max = max(setup.valuations.values()) if setup.valuations else 1.0
    if v_max <= 0:
        v_max = 1.0
    return {
        bidder: (n - 1) / n * value ** n / v_max ** (n - 1)
        for bidder, value in setup.valuations.items()
    }


def complete_info_first_price(valuations: Dict[str, float]) -> Tuple[Dict[str, float], Dict[str, str], str]:
    """
    First-price auction when every bidder's value is common knowledge: the highest-value
    bidder bids the second-highest value and wins; nobody else can profitably outbid.

    Returns (bids, strategy labels, explanation).
    """
    order = sorted(valuations, key=lambda b: -valuations[b])
    top, second = order[0], order[1]
    v1, v2 = valuations[top], valuations[second]
    bids = {b: min(valuations[b], v2) for b in order}
    labels = {b: f"bid {bids[b]:.2f}" for b in order}
    labels[top] = f"bid {v2:.2f} (just above the next-highest value) and win"
    explanation = (
        f"Values are known to everyone, so the highest-value bidder only needs to match the "
        f"second-highest value ({v2:,.2f}); it wins and keeps {v1 - v2:,.2f}. Bidding higher "
        f"wastes money, and no rival will bid above its own value."
    )
    return bids, labels, explanation


def complete_info_all_pay(valuations: Dict[str, float]) -> Tuple[Dict[str, float], Dict[str, str], Dict[str, float], str]:
    """
    All-pay auction with commonly known values (Baye, Kovenock & de Vries 1996).

    With v1 > v2 >= others: bidder 1 bids uniformly on [0, v2] (expected bid v2/2, expected
    payoff v1 - v2); bidder 2 bids 0 with probability 1 - v2/v1 and otherwise uniformly on
    [0, v2] (expected payoff 0); everyone else bids 0. If the top two values tie, both bid
    uniformly on [0, v] and earn 0.

    Returns (expected bids, strategy labels, expected payoffs, explanation).
    """
    order = sorted(valuations, key=lambda b: -valuations[b])
    top, second = order[0], order[1]
    v1, v2 = valuations[top], valuations[second]
    bids = {b: 0.0 for b in order}
    labels = {b: "bid 0 (stay out)" for b in order}
    payoffs = {b: 0.0 for b in order}
    tied = [b for b in order if abs(valuations[b] - v1) < 1e-9]
    if len(tied) >= 3:
        # k identical top bidders: symmetric equilibrium, each bid b <= v drawn with
        # P(bid <= b) = (b/v)^(1/(k-1)); expected bid v/k, expected payoff 0
        k = len(tied)
        for b in tied:
            bids[b] = v1 / k
            labels[b] = (
                f"randomize between 0 and {v1:,.2f}, favoring low bids "
                f"(average {v1 / k:,.2f})"
            )
        explanation = (
            f"{k} bidders value the prize equally, so in the symmetric equilibrium each bids at "
            f"random up to {v1:,.2f} (average {v1 / k:,.2f}) and expects to earn nothing: the "
            f"competition dissipates the prize's whole value. Bidders who value it less stay out."
        )
        return bids, labels, payoffs, explanation
    bids[top] = v2 / 2
    labels[top] = f"randomize: bid uniformly between 0 and {v2:,.2f}"
    if v1 > v2:
        stay_out = 1 - v2 / v1
        bids[second] = (v2 / v1) * v2 / 2
        labels[second] = (
            f"bid 0 with probability {format_share(stay_out)}, otherwise uniformly between 0 and {v2:,.2f}"
        )
        payoffs[top] = v1 - v2
    else:
        bids[second] = v2 / 2
        labels[second] = labels[top]
    explanation = (
        f"Any predictable bid can be beaten, so there is no pure-strategy equilibrium: the "
        f"top two bidders randomize. The highest-value bidder expects to keep {v1 - v2:,.2f} "
        f"(the gap between the top two values); everyone else expects to earn nothing, and "
        f"bidders below the second-highest value should not compete."
    )
    return bids, labels, payoffs, explanation


_GENERIC_BIDDER_WORDS = {
    "bidder", "bidders", "player", "firm", "company", "corp", "inc", "the", "team",
    "group", "party", "labs", "other",
}
_SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "mm": 1e6, "bn": 1e9, "billion": 1e9}
_AMOUNT = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)\s?(k|thousand|mm|m|million|bn|billion)?\b", re.I)


_NARRATOR_LABEL = re.compile(r"^\s*(you|me|i|myself|my|our|we|us)\b", re.I)


def _narrator_id(context: GameContext) -> str:
    """The player telling the story ("I", "me"): the one labelled You/Me, else the first player."""
    for p in context.players:
        if _NARRATOR_LABEL.search(p.label or ""):
            return p.id
    return context.players[0].id


def _valuations_from_text(context: GameContext) -> Dict[str, float]:
    """
    Read stated valuations ("Omega values it at $90,000", "and Delta at $80,000",
    "We value the grant at $100,000", "worth $5M to each of them", "my estimate is $40M")
    from the scenario text.

    Only sentences mentioning value, worth or an estimate are read; a clause counts when it has exactly one
    dollar amount and names exactly one player (first person means player 1).
    """
    text = context.raw_scenario or ""
    tokens: Dict[str, List[str]] = {}
    for p in context.players:
        words = re.findall(r"[a-z][a-z'&-]{2,}", (p.label or "").lower())
        tokens[p.id] = [w for w in words if w not in _GENERIC_BIDDER_WORDS]
    found: Dict[str, float] = {}
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not re.search(r"\b(valu|worth|estimat)", sentence, re.I):
            continue
        for clause in re.split(r",\s+(?=\D)|;|\band\b|\bwhile\b|\bwhereas\b", sentence, flags=re.I):
            amounts = _AMOUNT.findall(clause)
            if len(amounts) != 1:
                continue
            number, suffix = amounts[0]
            value = float(number.replace(",", "")) * _SCALE.get((suffix or "").lower(), 1.0)
            low = clause.lower()
            named = [pid for pid, ws in tokens.items() if any(re.search(rf"\b{re.escape(w)}\b", low) for w in ws)]
            if len(named) != 1 and re.search(r"\b(to each|for each|(each|both) of (them|us)|us both|to all|to everyone|every bidder)\b", low):
                # "worth $5M to each of them": the same value for every bidder not yet valued
                for p in context.players:
                    found.setdefault(p.id, value)
                continue
            if not named and context.players and re.search(r"\b(i|my|we|our|me|us)\b", low):
                named = [_narrator_id(context)]
            if len(named) == 1 and named[0] not in found:
                found[named[0]] = value
    return found


def extract_valuations(context: GameContext) -> Dict[str, float]:
    """
    Each bidder's value for the item: the largest positive payoff listed for them, else a
    positive outside option, else a value stated in the scenario text. Negative entries are
    costs or losses (the parser sometimes lists a rival's value as a loss), never values.
    """
    player_ids = {p.id for p in context.players}
    vals: Dict[str, float] = {}
    for pay in context.payoffs:
        if pay.player in player_ids and pay.value > 0:
            vals[pay.player] = max(vals.get(pay.player, 0.0), float(pay.value))
    for pid, v in (context.outside_options or {}).items():
        if pid in player_ids and pid not in vals and v > 0:
            vals[pid] = float(v)
    for pid, v in _valuations_from_text(context).items():
        vals.setdefault(pid, v)
    return vals


AUCTION_TYPES = (
    GameType.FIRST_PRICE_AUCTION,
    GameType.SECOND_PRICE_AUCTION,
    GameType.ALL_PAY_AUCTION,
    GameType.COMMON_VALUE_AUCTION,
)


def keep_only_valuations(context: GameContext) -> None:
    """
    Replace the payoffs of an auction by what winning is worth to each bidder. Those values are all
    an auction is solved from. A parse sometimes adds payoffs for made-up bids ("High", "Low"), and
    the text states none of them. The value left after such a bid (a prize of 100,000 read as
    90,000) then gives way to the value in the text.
    """
    values = extract_valuations(context)
    written = _numbers_in_text(context.raw_scenario or "")
    for pid, stated in _valuations_from_text(context).items():
        if values.get(pid) not in written:
            values[pid] = stated
    if values:
        context.outside_options = values
        context.payoffs = []


def outside_option_is_value(
    context: GameContext, player_id: str, game_type: Union[GameType, str, None]
) -> bool:
    """
    True when a player's outside option is what winning an auction is worth to them (the parser
    puts it there) and not a fallback. A positive payoff takes its place in `extract_valuations`.
    """
    is_auction = getattr(game_type, "value", game_type) in {t.value for t in AUCTION_TYPES}
    return is_auction and not any(p.player == player_id and p.value > 0 for p in context.payoffs)


_NUMBER_WORDS = {
    word: n for n, word in enumerate(
        "two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
        "sixteen seventeen eighteen nineteen twenty".split(), start=2)
}
_BIDDER_COUNT = re.compile(
    rf"(?<![$\d.,])\b(\d{{1,3}}|{'|'.join(_NUMBER_WORDS)})\s+((?:(?!of\b)[a-z-]+\s+){{0,2}}?)"
    r"(bidders|buyers|participants|contestants|competitors|rivals|others)\b"
    rf"|\b(\d{{1,3}}|{'|'.join(_NUMBER_WORDS)})\s+of\s+us\b",
    re.I,
)
_BESIDES_YOU = re.compile(r"\b(other|others|rival|rivals|competing|competitors|more|additional)\b", re.I)


def bidder_count(context: GameContext) -> int:
    """
    How many people bid: the number in the text ("10 bidders", "4 other buyers") when it is larger
    than the number of listed players, because the reading often lists only a few of them.
    """
    counts = [len(context.players)]
    for m in _BIDDER_COUNT.finditer(context.raw_scenario or ""):
        word = (m.group(1) or m.group(4)).lower()
        n = _NUMBER_WORDS.get(word) or int(word)
        besides_you = bool(m.group(3)) and _BESIDES_YOU.search(f"{m.group(2)}{m.group(3)}")
        counts.append(n + 1 if besides_you else n)
    return max(counts)


def uses_complete_information(context: GameContext, valuations: Dict[str, float]) -> bool:
    """True when every bidder's value is known and the scenario is complete-information."""
    return (
        (context.information or "").lower() == "complete"
        and len(context.players) >= 2
        and bidder_count(context) == len(context.players)
        and all(p.id in valuations for p in context.players)
    )


def common_value_bid_factor(num_bidders: int) -> float:
    """
    Equilibrium bid as a share of the bidder's own estimate: (n-1)(n+2) / (2n^2).

    Model: a first-price sealed-bid auction with n risk-neutral bidders. The item is worth the
    same to everyone, V = (t_1 + ... + t_n) / n, and bidder i sees only its own estimate t_i,
    drawn independently and uniformly from [0, T]. T cancels out, so it need not be known.

    Source: P. Klemperer, "Auctions: Theory and Practice" (Princeton, 2004), Appendix 1.D.
    For values a*t_i + b*(sum of the other estimates) the first-price bid there is
    (n-1)/n * (a + n*b/2) * t_i; a = b = 1/n makes the value the average of all estimates.

    test_auction_solver.py simulates the auction and checks that no other bid earns more.
    """
    n = max(2, num_bidders)
    return (n - 1) * (n + 2) / (2 * n * n)


def common_value_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Optimal bids in a common-value auction, for the model in `common_value_bid_factor`.

    Winning means having had the highest estimate, which is bad news about the item's value
    (the winner's curse), so everyone bids below their own estimate. The stated valuation is
    read as that estimate.
    """
    factor = common_value_bid_factor(setup.num_bidders)
    return {bidder: estimate * factor for bidder, estimate in setup.valuations.items()}


def second_price_equilibrium(setup: AuctionSetup) -> Dict[str, float]:
    """
    Dominant strategy in second-price (Vickrey) auction: bid true value.

    Truthful bidding is weakly dominant regardless of others' strategies.
    """
    return dict(setup.valuations)


class AuctionSolver(SolverBase):
    """
    Solver for auction games (first-price, second-price, all-pay).

    Uses BAYESIAN_NASH for first-price/all-pay; dominant strategy for second-price.
    """

    _SUPPORTED = list(AUCTION_TYPES)

    _TYPE_MAP = {
        GameType.FIRST_PRICE_AUCTION: "first_price",
        GameType.SECOND_PRICE_AUCTION: "second_price",
        GameType.ALL_PAY_AUCTION: "all_pay",
        GameType.COMMON_VALUE_AUCTION: "common_value",
    }

    @property
    def name(self) -> str:
        return "Auction Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.BAYESIAN_NASH

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) < 2:
            return False
        return True

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=err,
            )
        if not self.can_solve(context, game_type):
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message="Game type not supported or too few bidders.",
            )
        setup = self._setup_from_context(context, game_type)
        if not setup.valuations:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=(
                    "No bidder's value was found. Say how much the item is worth to you or to the others "
                    "for an exact answer."
                ),
            )
        warnings: List[str] = []
        complete = uses_complete_information(context, setup.valuations)
        if game_type == GameType.ALL_PAY_AUCTION and not complete and len(setup.valuations) < 2:
            # The bid falls quickly as the possible values of the others rise; assuming that
            # nobody can value the prize more would invent the number that decides the answer
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=(
                    "When everybody pays their bid, the best bid depends on what the prize is worth to "
                    "the others. Add that value for an exact answer."
                ),
            )
        if setup.num_bidders > len(context.players) and game_type != GameType.SECOND_PRICE_AUCTION:
            warnings.append(
                f"The text mentions {setup.num_bidders} bidders, so the bids are calculated for "
                f"{setup.num_bidders}, although only {len(context.players)} are listed."
            )
        strategies: Dict[str, str] = {}
        stability = ""
        gains: Optional[Dict[str, float]] = None
        if game_type == GameType.SECOND_PRICE_AUCTION:
            bids = second_price_equilibrium(setup)
            stability = "Truthful bidding is the weakly dominant strategy (Vickrey auction)."
        elif game_type == GameType.ALL_PAY_AUCTION and complete:
            bids, strategies, gains, stability = complete_info_all_pay(setup.valuations)
            warnings.append(
                "Bids shown for the randomizing bidders are expected (average) bids."
            )
        elif game_type == GameType.ALL_PAY_AUCTION:
            bids = all_pay_equilibrium(setup)
            stability = (
                "All-pay equilibrium with private values: bid (n-1)/n × v^n / v_max^(n-1), "
                "so low-value bidders bid very little."
            )
        elif game_type == GameType.COMMON_VALUE_AUCTION:
            bids = common_value_equilibrium(setup)
            stability = (
                f"Winner's curse: whoever wins had the highest estimate, so everyone bids below "
                f"their own. With {setup.num_bidders} bidders the bid is "
                f"{common_value_bid_factor(setup.num_bidders):.1%} of the estimate: "
                f"estimate × (n-1)(n+2)/(2n²). Source: Klemperer, Auctions: Theory and Practice, "
                f"Appendix 1.D."
            )
        elif complete:
            bids, strategies, stability = complete_info_first_price(setup.valuations)
        else:
            bids = first_price_equilibrium(setup)
            stability = (
                "First-price equilibrium: bid (n-1)/n of your own value, where n is the number of bidders. "
                "When everyone bids this way, the bidder with the highest value wins. Only the winner pays."
            )
        if complete and gains is None and game_type != GameType.COMMON_VALUE_AUCTION:
            # The highest value wins at the second highest one; the others pay and gain nothing
            top, second = sorted(setup.valuations.values(), reverse=True)[:2]
            gains = {bidder: top - second if v == top else 0.0 for bidder, v in setup.valuations.items()}
        if not strategies:
            strategies = {bidder: f"bid {bids[bidder]:.2f}" for bidder in bids}
        equilibrium = EquilibriumResult(
            equilibrium_type="bayesian_nash",
            strategies=strategies,
            payoffs=bids,
            payoffs_meaning="bids",
            expected_gains=gains,
            is_pure_strategy=not (game_type == GameType.ALL_PAY_AUCTION and complete),
            is_pareto_optimal=None,
            stability_explanation=stability,
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        # Add warnings about assumptions
        if game_type == GameType.FIRST_PRICE_AUCTION and not complete:
            warnings.append(
                "This analysis assumes risk-neutral bidders. Risk-averse bidders "
                "typically bid higher (closer to their value) in first-price auctions."
            )
            warnings.append(
                "Optimal bid formula b*(v) = v×(n-1)/n assumes rivals' values are spread "
                "uniformly. With different value distributions, the optimal shading factor may vary."
            )
        if game_type == GameType.ALL_PAY_AUCTION and not complete:
            warnings.append(
                "All-pay bids assume risk-neutral bidders whose values are spread uniformly "
                "up to the highest stated value."
            )
        if game_type == GameType.COMMON_VALUE_AUCTION:
            warnings.append(
                "The model behind this bid: a first-price sealed-bid auction where the item is worth "
                "the same to everyone, namely the average of all estimates, and each estimate is "
                "equally likely to be anywhere from zero up to a common maximum."
            )
            warnings.append(
                "Winner's curse analysis assumes bidders are rational and aware of "
                "selection bias. Inexperienced bidders often overbid in common-value auctions."
            )

        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )

    def _setup_from_context(self, context: GameContext, game_type: GameType) -> AuctionSetup:
        """Bidder valuations (see extract_valuations) and the number of bidders."""
        return AuctionSetup(
            valuations=extract_valuations(context),
            auction_type=self._TYPE_MAP.get(game_type, "first_price"),
            num_bidders=bidder_count(context),
        )
