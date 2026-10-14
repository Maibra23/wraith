"""
N-player normal-form solver (public goods, commons, volunteer's dilemma, minority game).

Builds the full payoff table from action-profile outcomes such as
"Volunteer, Wait, Wait" (one action per player, in player order). When the game is
symmetric (everyone has the same actions) a player's payoff depends only on their own
action and how many others pick each action, so profiles listed once (e.g. only
"Contribute, Contribute, Contribute, Skip") cover all of their permutations.

Finds every pure Nash equilibrium by checking unilateral deviations and, for symmetric
two-action games, the symmetric mixed equilibria (each player picks the first action with
the same probability p, solved from the indifference condition).
"""

from __future__ import annotations

import itertools
import math
import time
from collections import Counter
from typing import Dict, List, Optional, Tuple

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult

MAX_PROFILES = 4096
_TOL = 1e-9

Profile = Tuple[int, ...]


def _match_action(part: str, actions: List[str]) -> Optional[int]:
    p = " ".join(part.lower().split())
    lowered = [a.lower() for a in actions]
    if p in lowered:
        return lowered.index(p)
    hits = [i for i, a in enumerate(lowered) if a in p or p in a]
    return hits[0] if len(hits) == 1 else None


def _parse_profile(outcome: str, actions: List[List[str]]) -> Optional[Profile]:
    parts = [s for s in (outcome or "").split(",") if s.strip()]
    if len(parts) != len(actions):
        return None
    idx = [_match_action(part, acts) for part, acts in zip(parts, actions)]
    return None if any(i is None for i in idx) else tuple(idx)


def build_payoff_table(
    context: GameContext,
) -> Tuple[List[str], List[List[str]], Dict[Profile, List[float]], List[str]]:
    """
    Return (player ids, action lists, profile -> payoff per player, warnings).
    Raises ValueError when the table cannot be completed from the scenario.
    """
    pids = [p.id for p in context.players]
    actions = [list(context.actions.get(pid) or []) for pid in pids]
    if any(len(a) < 2 for a in actions):
        raise ValueError("Every player needs at least two actions.")
    n_profiles = math.prod(len(a) for a in actions)
    if n_profiles > MAX_PROFILES:
        raise ValueError(f"Game too large to enumerate ({n_profiles} action profiles).")

    known: Dict[Profile, Dict[int, float]] = {}
    for pay in context.payoffs:
        if pay.player not in pids:
            continue
        prof = _parse_profile(pay.outcome, actions)
        if prof is not None:
            known.setdefault(prof, {})[pids.index(pay.player)] = float(pay.value)

    n = len(pids)
    all_profiles = list(itertools.product(*[range(len(a)) for a in actions]))
    if all(len(known.get(prof, {})) == n for prof in all_profiles):
        table = {prof: [known[prof][i] for i in range(n)] for prof in all_profiles}
        return pids, actions, table, []

    labels0 = [a.lower() for a in actions[0]]
    if not all([a.lower() for a in acts] == labels0 for acts in actions):
        raise ValueError(
            f"Payoffs given for {len(known)} of {n_profiles} action profiles and the "
            "game is not symmetric, so the rest cannot be inferred."
        )

    # Symmetric game: payoff = f(own action, counts of the others' actions)
    def key(prof: Profile, i: int) -> Tuple[int, Tuple[int, ...]]:
        others = Counter(prof[:i] + prof[i + 1:])
        return prof[i], tuple(others.get(a, 0) for a in range(len(labels0)))

    needed = {key(prof, i) for prof in all_profiles for i in range(n)}
    rule = _rule_payoffs(context, actions[0], n)
    rule_complete = bool(rule) and needed <= set(rule)
    f: Dict[Tuple[int, Tuple[int, ...]], float] = {}
    for prof, vals in known.items():
        for i, v in vals.items():
            k = key(prof, i)
            if k in f and abs(f[k] - v) > 1e-6 and not rule_complete:
                raise ValueError(
                    "The listed payoffs are not symmetric: the same situation pays "
                    "different amounts to different players."
                )
            f[k] = v
    warnings: List[str] = []
    if rule:
        if rule_complete:
            # A complete rule is the parser's direct statement of the game; profile lists
            # are long and error-prone, so the rule wins where they disagree
            f = dict(rule)  # (no user-facing note: "Check our reading" shows the rule itself)
        else:
            for k, v in rule.items():
                f.setdefault(k, v)
    missing = needed - set(f)
    if missing:
        own, counts = sorted(missing)[0]
        raise ValueError(
            f"Missing payoff for choosing '{actions[0][own]}' when the others choose "
            + ", ".join(f"{c}x '{actions[0][a]}'" for a, c in enumerate(counts) if c)
            + f" ({len(missing)} situation(s) undescribed)."
        )
    table = {prof: [f[key(prof, i)] for i in range(n)] for prof in all_profiles}
    if rule_complete:
        return pids, actions, table, []  # nothing was filled in: the rule gives every situation
    return pids, actions, table, warnings or [
        "Symmetric game: payoffs for unlisted orderings of the same choices were filled "
        "in from the listed ones."
    ]


def _rule_payoffs(
    context: GameContext, actions: List[str], n: int
) -> Dict[Tuple[int, Tuple[int, ...]], float]:
    """
    Convert context.group_payoff_rule (own action, TOTAL number of players choosing the
    counted action) into the symmetric key used above: (own action index, others' count per
    action). A player who chose the counted action is one of the total, so the others number
    total - 1; otherwise total. Only for two-action games, where one count fixes the other.
    """
    rule = context.group_payoff_rule
    if rule is None or len(actions) != 2:
        return {}
    counted = _match_action(rule.counted_action, actions)
    if counted is None:
        return {}
    out: Dict[Tuple[int, Tuple[int, ...]], float] = {}
    for entry in rule.payoffs:
        own = _match_action(entry.action, actions)
        if own is None:
            continue
        others = entry.total - 1 if own == counted else entry.total
        if not 0 <= others <= n - 1:
            continue
        counts = [0, 0]
        counts[counted] = others
        counts[1 - counted] = n - 1 - others
        out[(own, tuple(counts))] = float(entry.value)
    return out


def pure_nash_equilibria(
    actions: List[List[str]], table: Dict[Profile, List[float]]
) -> List[Profile]:
    eqs = []
    for prof, vals in table.items():
        stable = True
        for i, acts in enumerate(actions):
            for alt in range(len(acts)):
                if alt == prof[i]:
                    continue
                dev = prof[:i] + (alt,) + prof[i + 1:]
                if table[dev][i] > vals[i] + _TOL:
                    stable = False
                    break
            if not stable:
                break
        if stable:
            eqs.append(prof)
    return eqs


def _expected_payoff(own: int, p: float, n: int, table: Dict[Profile, List[float]]) -> float:
    """Player 0's expected payoff from `own` when each of the n-1 others plays action 0 w.p. p."""
    total = 0.0
    for k in range(n):  # k others play action 0
        prob = math.comb(n - 1, k) * p ** k * (1 - p) ** (n - 1 - k)
        prof = (own,) + (0,) * k + (1,) * (n - 1 - k)
        total += prob * table[prof][0]
    return total


def symmetric_mixed_equilibria(
    n: int, table: Dict[Profile, List[float]]
) -> List[float]:
    """Probabilities p in (0, 1) at which a player is indifferent between the two actions."""
    def gap(p: float) -> float:
        return _expected_payoff(0, p, n, table) - _expected_payoff(1, p, n, table)

    roots: List[float] = []
    grid = [i / 400 for i in range(1, 400)]
    for a, b in zip(grid, grid[1:]):
        ga, gb = gap(a), gap(b)
        if abs(ga) < 1e-12:
            roots.append(a)
            continue
        if ga * gb < 0:
            lo, hi = a, b
            for _ in range(60):
                mid = (lo + hi) / 2
                if gap(lo) * gap(mid) <= 0:
                    hi = mid
                else:
                    lo = mid
            roots.append((lo + hi) / 2)
    deduped: List[float] = []
    for r in roots:
        if all(abs(r - d) > 1e-4 for d in deduped):
            deduped.append(r)
    return deduped


def _fmt(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 1e-9 else f"{x:,.2f}"


class NPlayerGameSolver(SolverBase):
    """Pure (and symmetric mixed) Nash equilibria of N-player simultaneous games."""

    _SUPPORTED = [
        GameType.PUBLIC_GOODS,
        GameType.TRAGEDY_OF_COMMONS,
        GameType.VOLUNTEER_DILEMMA,
        GameType.MINORITY_GAME,
    ]

    @property
    def name(self) -> str:
        return "N-Player Game Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.NASH_EQUILIBRIUM

    def can_solve(self, context: GameContext, game_type: GameType) -> bool:
        return game_type in self._SUPPORTED and len(context.players) >= 2

    def solve(self, context: GameContext, game_type: GameType) -> SolverResult:
        t0 = time.perf_counter()
        valid, err = self.validate_context(context)
        if not valid:
            return SolverResult(success=False, solver_name=self.name, error_message=err)
        try:
            pids, actions, table, warnings = build_payoff_table(context)
        except ValueError as e:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=str(e),
            )
        labels = {p.id: (p.label or p.id) for p in context.players}
        n = len(pids)
        pure = pure_nash_equilibria(actions, table)
        symmetric = all([a.lower() for a in acts] == [b.lower() for b in actions[0]] for acts in actions)
        mixed = (
            symmetric_mixed_equilibria(n, table)
            if symmetric and len(actions[0]) == 2
            else []
        )

        equilibria: List[EquilibriumResult] = []
        for prof in sorted(pure, key=lambda pr: -sum(table[pr])):
            counts = Counter(actions[i][a] for i, a in enumerate(prof))
            equilibria.append(EquilibriumResult(
                equilibrium_type="nash",
                strategies={pid: actions[i][prof[i]] for i, pid in enumerate(pids)},
                payoffs={pid: table[prof][i] for i, pid in enumerate(pids)},
                is_pure_strategy=True,
                is_pareto_optimal=None,
                stability_explanation=(
                    "No player gains by switching alone ("
                    + ", ".join(f"{c} choose '{a}'" for a, c in counts.items()) + ")."
                ),
            ))
        for p in mixed:
            value = _expected_payoff(0, p, n, table)
            first, second = actions[0][0], actions[0][1]
            equilibria.append(EquilibriumResult(
                equilibrium_type="nash",
                strategies={pid: f"{first} with probability {p:.0%}, otherwise {second}" for pid in pids},
                payoffs={pid: value for pid in pids},
                is_pure_strategy=False,
                mixed_strategy={pid: {first: p, second: 1 - p} for pid in pids},
                is_pareto_optimal=None,
                stability_explanation=(
                    f"Symmetric mixed equilibrium: when everyone else picks '{first}' with "
                    f"probability {p:.1%}, '{first}' and '{second}' pay the same on average "
                    f"({_fmt(value)}), so no one gains by changing."
                ),
            ))
        if not equilibria:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="No equilibrium found.",
            )

        # Primary: the best symmetric pure equilibrium (everyone does the same thing), else the
        # best pure one that needs the group to agree who does what ("exactly 3 of 5 go"): that
        # is advice people can act on, unlike "go with probability 79%", which stays listed as
        # an alternative for groups that can't coordinate.
        sym_pure = [e for e in equilibria if e.is_pure_strategy and len(set(e.strategies.values())) == 1]
        pure_eqs = [e for e in equilibria if e.is_pure_strategy]  # best total payoff first
        sym_mixed = [e for e in equilibria if not e.is_pure_strategy]
        primary = (sym_pure or pure_eqs or sym_mixed or equilibria)[0]
        # ...unless everyone doing the same is worse for the group than a coordinated outcome
        # (streetlights: all staying home pays 0, three going pays the group 440)
        if sym_pure and pure_eqs and sum(pure_eqs[0].payoffs.values()) > sum(sym_pure[0].payoffs.values()) + 1e-9:
            primary = pure_eqs[0]
        if primary.is_pure_strategy and len(set(primary.strategies.values())) > 1:
            counts = Counter(primary.strategies.values())
            primary = primary.model_copy(update={"stability_explanation": (
                "Stable once the group agrees in advance who does what ("
                + ", ".join(f"{c} of {n} choose '{a}'" for a, c in counts.most_common())
                + "): no one gains by switching alone."
            )})
        others = [e for e in equilibria if e.strategies != primary.strategies or e.payoffs != primary.payoffs]
        summary = f"{len(pure)} pure-strategy equilibri{'um' if len(pure) == 1 else 'a'}"
        if mixed:
            summary += f" and {len(mixed)} symmetric mixed equilibri{'um' if len(mixed) == 1 else 'a'}"
        if pure and not sym_pure:
            example = equilibria[0]  # best pure equilibrium
            summary += (
                "; each pure one needs the group to agree in advance on who does what (e.g. "
                + ", ".join(f"{labels[pid]}: {a}" for pid, a in example.strategies.items())
                + ")"
            )
        primary = primary.model_copy(update={
            "stability_explanation": f"{primary.stability_explanation} The game has {summary}."
        })
        return SolverResult(
            success=True,
            equilibrium=primary,
            all_equilibria=[primary] + others,
            solver_name=self.name,
            computation_time_ms=(time.perf_counter() - t0) * 1000.0,
            warnings=warnings,
        )
