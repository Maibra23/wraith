"""
Signaling games solved exactly: perfect Bayesian equilibria (PBE) by enumeration.

The sender privately knows their type (drawn with known probabilities), sends a message,
and the receiver, seeing only the message, responds. A PBE is a sender plan (message per
type), a receiver plan (response per message) and beliefs such that:

- after a message some type sends, beliefs follow Bayes' rule and the response is a best
  reply to them;
- after a message no type sends, the response is a best reply to SOME belief;
- no sender type gains by sending a different message.

Small games (a few types, messages and responses) are enumerated completely, so every
pure-strategy PBE is found. Needs the payoff of every (type, message, response); when the
parse lacks them the solver defers to the extensive-form solver (and the LLM fallback).
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext, SignalingStructure
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.utils.formatting import format_share
from backend.src.utils.player_names import possessive

_TOL = 1e-9
MAX_PLANS = 20000


@dataclass
class SignalingGame:
    types: List[str]
    prior: Dict[str, float]
    messages: List[str]
    responses: List[str]
    sender_u: Dict[Tuple[str, str, str], float]
    receiver_u: Dict[Tuple[str, str, str], float]


@dataclass
class PBE:
    sender_plan: Dict[str, str]
    receiver_plan: Dict[str, str]
    beliefs: Dict[str, Dict[str, float]]
    off_path: List[str]
    kind: str
    sender_value: float
    receiver_value: float


def _ordered_unique(values: List[str]) -> List[str]:
    out: List[str] = []
    for v in values:
        if v not in out:
            out.append(v)
    return out


def build_game(structure: SignalingStructure, context: Optional[GameContext] = None) -> SignalingGame:
    """Validate the structure and index its payoffs; raises ValueError when incomplete."""
    types = _ordered_unique([t.name for t in structure.types])
    if len(types) < 2:
        raise ValueError("A signaling game needs at least two sender types.")
    total = sum(t.prior for t in structure.types)
    prior = (
        {t.name: t.prior / total for t in structure.types}
        if total > 0 else {t: 1 / len(types) for t in types}
    )
    acts = (context.actions if context else {}) or {}
    messages = _ordered_unique(
        [m for m in acts.get(structure.sender, []) if any(p.message == m for p in structure.payoffs)]
        + [p.message for p in structure.payoffs]
    )
    responses = _ordered_unique(
        [r for r in acts.get(structure.receiver, []) if any(p.response == r for p in structure.payoffs)]
        + [p.response for p in structure.payoffs]
    )
    if len(messages) < 2 or len(responses) < 1:
        raise ValueError("A signaling game needs at least two messages and one response.")
    sender_u: Dict[Tuple[str, str, str], float] = {}
    receiver_u: Dict[Tuple[str, str, str], float] = {}
    for p in structure.payoffs:
        if p.type in prior:
            sender_u[(p.type, p.message, p.response)] = float(p.sender)
            receiver_u[(p.type, p.message, p.response)] = float(p.receiver)
    missing = [
        (t, m, r) for t in types for m in messages for r in responses if (t, m, r) not in sender_u
    ]
    if missing:
        t, m, r = missing[0]
        raise ValueError(
            f"Payoffs are missing for {len(missing)} of {len(types) * len(messages) * len(responses)} "
            f"cases, such as '{t}' sending '{m}' and the answer '{r}'. Add them for an exact answer."
        )
    if len(messages) ** len(types) * len(responses) ** len(messages) > MAX_PLANS:
        raise ValueError("Signaling game too large to enumerate.")
    return SignalingGame(types, prior, messages, responses, sender_u, receiver_u)


def _expected_receiver(g: SignalingGame, m: str, r: str, belief: Dict[str, float]) -> float:
    return sum(belief[t] * g.receiver_u[(t, m, r)] for t in g.types)


def _is_best_reply(g: SignalingGame, m: str, r: str, belief: Dict[str, float]) -> bool:
    value = _expected_receiver(g, m, r, belief)
    return all(value >= _expected_receiver(g, m, alt, belief) - _TOL for alt in g.responses)


def _candidate_beliefs(g: SignalingGame) -> List[Dict[str, float]]:
    """Beliefs tried off the equilibrium path: a fine grid for two types, else vertices + uniform + prior."""
    if len(g.types) == 2:
        a, b = g.types
        return [{a: i / 100, b: 1 - i / 100} for i in range(101)]
    vertices = [{t: 1.0 if t == s else 0.0 for t in g.types} for s in g.types]
    return vertices + [{t: 1 / len(g.types) for t in g.types}, dict(g.prior)]


def _supporting_belief(g: SignalingGame, m: str, r: str) -> Optional[Dict[str, float]]:
    for belief in _candidate_beliefs(g):
        if _is_best_reply(g, m, r, belief):
            return belief
    return None


def check_pbe(
    g: SignalingGame, sender_plan: Dict[str, str], receiver_plan: Dict[str, str]
) -> Tuple[bool, str, Dict[str, Dict[str, float]], List[str]]:
    """
    Check the PBE conditions for a pure profile.
    Returns (ok, reason, beliefs per message, off-path messages).
    """
    beliefs: Dict[str, Dict[str, float]] = {}
    off_path: List[str] = []
    for m in g.messages:
        if m not in receiver_plan:
            return False, f"No response given after message '{m}'", beliefs, off_path
        senders = [t for t in g.types if sender_plan.get(t) == m]
        mass = sum(g.prior[t] for t in senders)
        if mass > 0:
            belief = {t: (g.prior[t] / mass if t in senders else 0.0) for t in g.types}
            if not _is_best_reply(g, m, receiver_plan[m], belief):
                return False, f"After '{m}', '{receiver_plan[m]}' is not the receiver's best reply", beliefs, off_path
        else:
            belief = _supporting_belief(g, m, receiver_plan[m])
            if belief is None:
                return False, f"After unused message '{m}', no belief makes '{receiver_plan[m]}' a best reply", beliefs, off_path
            off_path.append(m)
        beliefs[m] = belief
    for t in g.types:
        sent = sender_plan[t]
        value = g.sender_u[(t, sent, receiver_plan[sent])]
        for alt in g.messages:
            if g.sender_u[(t, alt, receiver_plan[alt])] > value + _TOL:
                return False, f"Type '{t}' gains by sending '{alt}' instead of '{sent}'", beliefs, off_path
    return True, "All perfect Bayesian equilibrium conditions hold.", beliefs, off_path


def find_pbe(g: SignalingGame) -> List[PBE]:
    found: List[PBE] = []
    for msgs in itertools.product(g.messages, repeat=len(g.types)):
        sender_plan = dict(zip(g.types, msgs))
        for resps in itertools.product(g.responses, repeat=len(g.messages)):
            receiver_plan = dict(zip(g.messages, resps))
            ok, _, beliefs, off_path = check_pbe(g, sender_plan, receiver_plan)
            if not ok:
                continue
            distinct = len(set(msgs))
            kind = (
                "separating" if distinct == len(g.types)
                else "pooling" if distinct == 1 else "partially pooling"
            )
            sv = sum(g.prior[t] * g.sender_u[(t, sender_plan[t], receiver_plan[sender_plan[t]])] for t in g.types)
            rv = sum(g.prior[t] * g.receiver_u[(t, sender_plan[t], receiver_plan[sender_plan[t]])] for t in g.types)
            found.append(PBE(sender_plan, receiver_plan, beliefs, off_path, kind, sv, rv))
    return found


_KIND_ORDER = {"separating": 0, "partially pooling": 1, "pooling": 2}


def _fmt(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 1e-9 else f"{x:,.2f}"


class SignalingSolver(SolverBase):
    """
    Exact perfect Bayesian equilibria when the parse describes the sender's types;
    otherwise defers to the extensive-form solver (which needs a complete message/response grid).
    """

    _SUPPORTED = [GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING, GameType.CHEAP_TALK]

    @property
    def name(self) -> str:
        return "Signaling Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        # Perfect Bayesian equilibrium refines Bayesian Nash for sequential play
        return SolutionConcept.BAYESIAN_NASH

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        return game_type in self._SUPPORTED and len(context.players) >= 2

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        from backend.src.solvers.extensive import ExtensiveFormSolver

        t0 = time.perf_counter()
        if context.signaling is None:
            return ExtensiveFormSolver().solve(context, game_type)
        try:
            g = build_game(context.signaling, context)
        except ValueError as e:
            fallback = ExtensiveFormSolver().solve(context, game_type)
            if fallback.success:
                return fallback
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=str(e),
            )
        equilibria = find_pbe(g)
        if not equilibria:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="No pure-strategy perfect Bayesian equilibrium exists (players would randomize).",
            )
        # Most informative first; then the better outcome for the sender
        equilibria.sort(key=lambda e: (_KIND_ORDER[e.kind], -e.sender_value, -e.receiver_value))
        labels = {p.id: (p.label or p.id) for p in context.players}
        S, R = context.signaling.sender, context.signaling.receiver
        results = [self._to_result(e, g, S, R, labels, len(equilibria)) for e in equilibria]
        return SolverResult(
            success=True,
            equilibrium=results[0],
            all_equilibria=results,
            solver_name=self.name,
            computation_time_ms=(time.perf_counter() - t0) * 1000.0,
        )

    @staticmethod
    def _to_result(
        e: PBE, g: SignalingGame, S: str, R: str, labels: Dict[str, str], total: int
    ) -> EquilibriumResult:
        sender_text = "; ".join(f"if {t}: {m}" for t, m in e.sender_plan.items())
        receiver_text = "; ".join(f"after '{m}': {r}" for m, r in e.receiver_plan.items())
        beliefs_text = "; ".join(
            f"after '{m}' ({'unused, ' if m in e.off_path else ''}"
            + ", ".join(f"{t} {format_share(p)}" for t, p in b.items()) + ")"
            for m, b in e.beliefs.items()
        )
        what = {
            "separating": "each type sends a different message, so the message reveals the type",
            "pooling": "every type sends the same message, so the message reveals nothing",
            "partially pooling": "some types share a message, so the message reveals the type only partly",
        }[e.kind]
        return EquilibriumResult(
            equilibrium_type="perfect_bayesian",
            strategies={S: sender_text, R: receiver_text},
            payoffs={S: e.sender_value, R: e.receiver_value},
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=(
                f"{e.kind.capitalize()} perfect Bayesian equilibrium: {what}. "
                f"{possessive(labels.get(R, R), start=True)} beliefs: {beliefs_text}. "
                f"None of {possessive(labels.get(S, S))} types gains by "
                f"sending another message, and each response is the best reply to those beliefs. "
                f"Expected payoffs: {labels.get(S, S)} {_fmt(e.sender_value)}, {labels.get(R, R)} "
                f"{_fmt(e.receiver_value)}. The game has {total} pure-strategy equilibri"
                f"{'um' if total == 1 else 'a'}."
            ),
            sender_strategy_by_type=dict(e.sender_plan),
            receiver_strategy_by_signal=dict(e.receiver_plan),
            beliefs_by_signal={m: dict(b) for m, b in e.beliefs.items()},
        )
