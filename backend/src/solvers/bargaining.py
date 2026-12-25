"""
Bargaining solver for Nash bargaining solution (surplus division).
"""

import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import BargainingSolution, GameContext
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.utils.player_names import is_you, possessive, subject, verb_for


@dataclass
class BargainingSetup:
    total_value: float
    player_1_batna: float
    player_2_batna: float
    player_1_power: float = 0.5

    @property
    def surplus(self) -> float:
        return self.total_value - self.player_1_batna - self.player_2_batna

    @property
    def deal_possible(self) -> bool:
        return self.surplus > 0


def compute_nash_bargaining(
    setup: BargainingSetup,
    player_1_id: str = "player_1",
    player_2_id: str = "player_2",
) -> BargainingSolution:
    """
    Compute Nash bargaining solution: u1 = d1 + power * surplus, u2 = d2 + (1-power) * surplus.

    If surplus <= 0, returns no-deal result (each gets BATNA).
    """
    d1 = setup.player_1_batna
    d2 = setup.player_2_batna
    power = max(0.0, min(1.0, setup.player_1_power))
    reservation_values = {player_1_id: d1, player_2_id: d2}
    bargaining_power = {player_1_id: power, player_2_id: 1.0 - power}

    if not setup.deal_possible:
        return BargainingSolution(
            equilibrium_split=reservation_values.copy(),
            bargaining_power=bargaining_power,
            reservation_values=reservation_values,
            total_surplus=max(0.0, setup.surplus),
            deal_reached=False,
        )

    surplus = setup.surplus
    u1 = d1 + power * surplus
    u2 = d2 + (1.0 - power) * surplus
    return BargainingSolution(
        equilibrium_split={player_1_id: u1, player_2_id: u2},
        bargaining_power=bargaining_power,
        reservation_values=reservation_values,
        total_surplus=surplus,
        deal_reached=True,
    )


_LEVERAGE_CUES = re.compile(
    r"\b(leverage|advantage|upper hand|stronger|more patient|can afford to wait|no rush)\b"
)
_PRESSURE_CUES = re.compile(
    r"\b(urgen\w*|deadline|pressure\w*|needs? to close|desperate\w*|impatient|weaker|"
    r"time[- ]sensitive|quarterly targets?|must close)\b"
)
_GENERIC_LABEL_WORDS = {"inc", "inc.", "corp", "corp.", "company", "the", "llc", "ltd", "player"}
MAX_POWER_SHIFT = 0.1


def _label_tokens(label: str) -> List[str]:
    tokens = re.findall(r"[a-z][a-z'&.-]{3,}", (label or "").lower())
    return [t.strip(".") for t in tokens if t.strip(".") not in _GENERIC_LABEL_WORDS]


def estimate_bargaining_power(context: GameContext) -> float:
    """
    Player 1's weight in the generalized Nash product (0.5 = symmetric Nash solution).

    Outside options are deliberately NOT used: they already enter the solution as the
    disagreement point, so also weighting power by BATNA would count the same leverage
    twice (and pushed splits outside the feasible range). The power_dynamics text moves
    the weight only when a clause names exactly one player together with a leverage or
    pressure cue, by 0.05 per cue and at most MAX_POWER_SHIFT in total.
    """
    if len(context.players) < 2:
        return 0.5
    text = (context.power_dynamics or "").lower()
    if not text:
        return 0.5
    p1, p2 = context.players[0], context.players[1]
    tokens = {p1.id: _label_tokens(p1.label), p2.id: _label_tokens(p2.label)}
    shift = 0.0
    for clause in re.split(r"[;.]|\bbut\b|\bwhile\b|\bwhereas\b|\bhowever\b", text):
        named = [
            pid for pid, toks in tokens.items()
            if any(re.search(r"\b" + re.escape(t) + r"\b", clause) for t in toks)
        ]
        if len(named) != 1:
            continue
        cue = 0.05 * (len(_LEVERAGE_CUES.findall(clause)) - len(_PRESSURE_CUES.findall(clause)))
        shift += cue if named[0] == p1.id else -cue
    shift = max(-MAX_POWER_SHIFT, min(MAX_POWER_SHIFT, shift))
    return 0.5 + shift


def _fmt_money(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 1e-6 else f"{x:,.2f}"


class BargainingSolver(SolverBase):
    """
    Solver for two-player bargaining over a known pie.

    Nash bargaining / alternating offers / divide-the-dollar / Kalai-Smorodinsky:
    u_i = d_i + w_i * (V - d_1 - d_2), with V the most valuable agreement in the payoffs.
    Ultimatum: subgame perfect outcome, the proposer (player 1) keeps everything above
    the responder's BATNA.

    When the scenario lists no agreement payoffs but both sides have a positive
    reservation figure (a price negotiation: one side's alternative price, the other's
    cost), the deal zone between the two figures is the pie and the agreement price is
    reported in BargainingSolution.terms.
    """

    _SUPPORTED = [
        GameType.NASH_BARGAINING,
        GameType.ALTERNATING_OFFERS,
        GameType.DIVIDE_DOLLAR,
        GameType.KALAI_SMORODINSKY,
        GameType.ULTIMATUM_GAME,
    ]

    @property
    def name(self) -> str:
        return "Bargaining Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.NASH_BARGAINING_SOLUTION

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        if game_type not in self._SUPPORTED:
            return False
        if len(context.players) < 2:
            return False
        if context.price_negotiation is not None:
            return True
        outside = context.outside_options or {}
        if len(outside) < 2:
            return False
        return True

    def _infer_batnas_from_payoffs(self, context: GameContext) -> Optional[Dict[str, float]]:
        """When outside_options is missing, infer BATNAs as min payoff per player (worst-case no-deal proxy)."""
        if len(context.players) < 2 or not context.payoffs:
            return None
        pids = [context.players[0].id, context.players[1].id]
        min_per_player: Dict[str, float] = {pid: float("inf") for pid in pids}
        for p in context.payoffs:
            if p.player in min_per_player and p.value is not None:
                min_per_player[p.player] = min(min_per_player[p.player], float(p.value))
        if any(v == float("inf") for v in min_per_player.values()):
            return None
        return min_per_player

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        warnings: List[str] = []
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(success=False, solver_name=self.name, error_message=err)
        outside = dict(context.outside_options or {})
        pid1 = context.players[0].id
        pid2 = context.players[1].id
        labels = {p.id: (p.label or p.id) for p in context.players}
        if context.price_negotiation is not None:
            priced = self._solve_price_negotiation(context, game_type, labels, t0)
            if priced is not None:
                return priced
        if pid1 not in outside or pid2 not in outside:
            inferred = self._infer_batnas_from_payoffs(context)
            if inferred is not None:
                outside = {**inferred, **{k: v for k, v in outside.items() if k in (pid1, pid2)}}
                warnings.append(
                    "Walk-away values were not stated; each side's worst listed outcome "
                    "was used as its fallback."
                )
            elif game_type in (GameType.DIVIDE_DOLLAR, GameType.KALAI_SMORODINSKY):
                outside = {pid1: 0.0, pid2: 0.0}
                warnings.append(
                    "The scenario doesn't say what each side gets if there is no deal; "
                    "assuming nothing for both (equal split)."
                )
            else:
                return SolverResult(
                    success=False,
                    solver_name=self.name,
                    error_message="Bargaining requires outside_options (BATNA) for both players.",
                )
        d1 = float(outside.get(pid1, 0.0))
        d2 = float(outside.get(pid2, 0.0))
        for pid, d in ((pid1, d1), (pid2, d2)):
            if d < 0:
                warnings.append(
                    f"{possessive(labels[pid], start=True)} fallback is a net loss ({_fmt_money(d)}), so any "
                    f"deal that beats it is acceptable to {'you' if is_you(labels[pid]) else 'them'}."
                )

        terms: Optional[str] = None
        total_value = self._infer_total_value(context)
        if total_value is None and game_type in (GameType.DIVIDE_DOLLAR, GameType.ULTIMATUM_GAME):
            # "split a $1,000 bonus": the pie is the one amount the scenario states
            amounts = {
                float(m.replace(",", ""))
                for m in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", context.raw_scenario or "")
            }
            if len(amounts) == 1:
                total_value = amounts.pop()
                warnings.append(f"The amount to divide ({_fmt_money(total_value)}) was taken from the scenario text.")
                if game_type == GameType.DIVIDE_DOLLAR:
                    warnings.append(
                        "Any pair of claims that adds up exactly to the total is stable; the equal "
                        "split is the one both sides can expect the other to choose."
                    )
        if total_value is None:
            if d1 > 0 and d2 > 0 and abs(d1 - d2) > 1e-9:
                # Price negotiation: the two figures bound the zone of possible agreement
                lo, hi = sorted((d1, d2))
                total_value, d1, d2 = hi - lo, 0.0, 0.0
                terms = f"zone of possible agreement {_fmt_money(lo)} to {_fmt_money(hi)}"
                warnings.append(
                    f"No agreement payoffs were listed, so the two reservation figures "
                    f"({_fmt_money(lo)} and {_fmt_money(hi)}) were treated as the limits "
                    f"of the deal zone; the split shows each side's gain over its limit."
                )
            else:
                return SolverResult(
                    success=False,
                    solver_name=self.name,
                    error_message=(
                        "Could not determine the total value at stake: no agreement "
                        "payoffs were listed."
                    ),
                )

        if game_type == GameType.ULTIMATUM_GAME:
            power = 1.0
            warnings.append(
                f"Ultimatum logic: {subject(labels[pid1])} {verb_for(labels[pid1], 'makes')} a single "
                f"take-it-or-leave-it offer, so {subject(labels[pid2])} {verb_for(labels[pid2], 'accepts')} "
                f"anything at least as good as {'your' if is_you(labels[pid2]) else 'their'} fallback."
            )
        else:
            power = estimate_bargaining_power(context)
        setup = BargainingSetup(
            total_value=total_value,
            player_1_batna=d1,
            player_2_batna=d2,
            player_1_power=power,
        )
        solution = compute_nash_bargaining(setup, player_1_id=pid1, player_2_id=pid2)
        if terms is not None and solution.deal_reached:
            lo = min(float(outside[pid1]), float(outside[pid2]))
            price = lo + solution.equilibrium_split[
                pid1 if float(outside[pid1]) < float(outside[pid2]) else pid2
            ]
            terms = f"Agreement at about {_fmt_money(price)} ({terms})."
        solution.terms = terms
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            bargaining_solution=solution,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )

    def _solve_price_negotiation(
        self, context: GameContext, game_type: GameType, labels: Dict[str, str], t0: float
    ) -> Optional[SolverResult]:
        """
        Buyer and seller split the gap between the buyer's maximum and the seller's minimum
        price. Each side's payoff is its gain over its own limit; the agreement price goes in
        `terms`. Returns None when the limits don't name the two players.
        """
        pn = context.price_negotiation
        ids = {p.id for p in context.players}
        if pn.buyer not in ids or pn.seller not in ids or pn.buyer == pn.seller:
            return None
        gap = pn.buyer_max - pn.seller_min
        p1 = context.players[0].id
        if game_type == GameType.ULTIMATUM_GAME:
            weight_p1 = 1.0
        else:
            weight_p1 = estimate_bargaining_power(context)
        buyer_weight = weight_p1 if pn.buyer == p1 else 1.0 - weight_p1
        power = {pn.buyer: buyer_weight, pn.seller: 1.0 - buyer_weight}
        buyer, seller = subject(labels[pn.buyer]), subject(labels[pn.seller])
        zero = {pn.buyer: 0.0, pn.seller: 0.0}
        if gap <= 0:
            solution = BargainingSolution(
                equilibrium_split=dict(zero), bargaining_power=power,
                reservation_values=dict(zero), total_surplus=0.0, deal_reached=False,
                terms=(
                    f"No deal: {buyer} will pay at most {_fmt_money(pn.buyer_max)}, "
                    f"but {seller} {verb_for(seller, 'needs')} at least {_fmt_money(pn.seller_min)}."
                ),
            )
        else:
            price = pn.buyer_max - buyer_weight * gap
            solution = BargainingSolution(
                equilibrium_split={pn.buyer: buyer_weight * gap, pn.seller: (1 - buyer_weight) * gap},
                bargaining_power=power,
                reservation_values=dict(zero),
                total_surplus=gap,
                deal_reached=True,
                terms=(
                    f"Agreement at about {_fmt_money(price)}: {buyer} would pay at most "
                    f"{_fmt_money(pn.buyer_max)} and {seller} would accept at least "
                    f"{_fmt_money(pn.seller_min)}, so the {_fmt_money(gap)} gap is split."
                ),
            )
        return SolverResult(
            success=True,
            bargaining_solution=solution,
            solver_name=self.name,
            computation_time_ms=(time.perf_counter() - t0) * 1000.0,
            warnings=["Payoffs show each side's gain over its price limit."],
        )

    def _infer_total_value(self, context: GameContext) -> Optional[float]:
        """
        Value of the best agreement: the largest joint payoff over outcomes where both
        players' payoffs are listed. None when no such outcome exists.
        """
        if len(context.players) < 2 or not context.payoffs:
            return None
        pids = (context.players[0].id, context.players[1].id)
        by_outcome: Dict[str, Dict[str, float]] = {}
        for p in context.payoffs:
            if p.player in pids:
                by_outcome.setdefault(p.outcome, {})[p.player] = float(p.value)
        joint = [sum(v.values()) for v in by_outcome.values() if len(v) == 2]
        return max(joint) if joint else None
