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

Large groups (a town, 100 bar regulars) are parsed as a few representative players plus a
group payoff rule with `group_size`. Listing every profile of 100 people is impossible, so
those are solved by head-count instead: "k of N choose the counted action" is stable when no
one in either group gains by switching (see PopulationGame).
"""

from __future__ import annotations

import functools
import itertools
import math
import time
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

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


@functools.lru_cache(maxsize=8)
def _log_binomial_coefficients(m: int) -> np.ndarray:
    """log C(m, j) for j = 0..m; reused by every probability the mixed-equilibrium search tries."""
    j = np.arange(m + 1)
    return np.array([math.lgamma(m + 1) - math.lgamma(x + 1) - math.lgamma(m - x + 1) for x in j])


@dataclass(frozen=True)
class PopulationGame:
    """
    Symmetric two-action game of `size` people, by head-count. With j = how many OTHER people
    choose `counted`: with_counted[j] is a person's payoff for choosing it, without[j] for
    choosing `other` (j = 0 .. size-1).
    """

    size: int
    counted: str
    other: str
    with_counted: Tuple[float, ...]
    without: Tuple[float, ...]

    def stable(self, k: int) -> bool:
        """k of size choose `counted`: no one in either group gains by switching alone."""
        n = self.size
        counted_stay = k == 0 or self.with_counted[k - 1] >= self.without[k - 1] - _TOL
        other_stay = k == n or self.without[k] >= self.with_counted[k] - _TOL
        return counted_stay and other_stay

    def group_total(self, k: int) -> float:
        n = self.size
        return (k * self.with_counted[k - 1] if k else 0.0) + ((n - k) * self.without[k] if k < n else 0.0)

    def _others_distribution(self, p: float) -> np.ndarray:
        """P(j of the other size-1 people choose `counted`) when each does with probability p."""
        m = self.size - 1
        j = np.arange(m + 1)
        return np.exp(_log_binomial_coefficients(m) + j * math.log(p) + (m - j) * math.log1p(-p))

    def expected(self, p: float) -> Tuple[float, float]:
        """Expected payoff of choosing `counted` and `other` when everyone else mixes with p."""
        w = self._others_distribution(p)
        return float(w @ np.array(self.with_counted)), float(w @ np.array(self.without))

    def mixed_equilibria(self) -> List[float]:
        """Probabilities p in (0, 1) at which choosing either action pays the same on average."""
        def gap(q: float) -> float:
            a, b = self.expected(q)
            return a - b

        scale = max(1.0, max(abs(v) for v in self.with_counted + self.without))
        roots: List[float] = []
        grid = [i / 400 for i in range(1, 400)]
        gaps = [gap(q) for q in grid]
        for i in range(len(grid) - 1):
            a, b, ga, gb = grid[i], grid[i + 1], gaps[i], gaps[i + 1]
            if abs(ga) < 1e-12 * scale:
                roots.append(a)
            elif ga * gb < 0:
                lo, hi, glo = a, b, ga
                for _ in range(60):
                    mid = (lo + hi) / 2
                    gm = gap(mid)
                    if glo * gm <= 0:
                        hi = mid
                    else:
                        lo, glo = mid, gm
                roots.append((lo + hi) / 2)
        return [r for i, r in enumerate(roots) if all(abs(r - d) > 1e-4 for d in roots[:i])]


def population_game(context: GameContext) -> Optional[PopulationGame]:
    """
    The head-count view of a large-group game, or None when the parse lists every player
    (no group_size). Raises ValueError when the rule leaves some head-counts without a payoff.
    """
    rule = context.group_payoff_rule
    if rule is None or not rule.group_size or rule.group_size <= len(context.players):
        return None
    first = context.players[0].id if context.players else None
    actions = list(context.actions.get(first, [])) if first else []
    if len(actions) != 2:
        raise ValueError("A large-group game needs exactly two choices for everyone")
    c = _match_action(rule.counted_action, actions)
    if c is None:
        raise ValueError(f"Counted action '{rule.counted_action}' is not one of the choices {actions}")
    counted, other = actions[c], actions[1 - c]
    n = rule.group_size
    with_counted: Dict[int, float] = {}
    without: Dict[int, float] = {}
    for entry in rule.payoffs:
        own = _match_action(entry.action, actions)
        if own is None:
            continue
        if own == c and 1 <= entry.total <= n:
            with_counted[entry.total - 1] = float(entry.value)
        elif own != c and 0 <= entry.total <= n - 1:
            without[entry.total] = float(entry.value)
    if len(with_counted) < n or len(without) < n:
        raise ValueError(
            f"The group rule gives payoffs for {len(with_counted) + len(without)} of the "
            f"{2 * n} head-counts in a group of {n}"
        )
    return PopulationGame(
        size=n, counted=counted, other=other,
        with_counted=tuple(with_counted[j] for j in range(n)),
        without=tuple(without[j] for j in range(n)),
    )


MAX_LISTED_GROUP_EQUILIBRIA = 20


def _group_name(size: int, n: int) -> str:
    return f"All {n}" if size == n else f"{size} of {n}"


def population_equilibria(g: PopulationGame) -> Tuple[List[EquilibriumResult], int]:
    """Stable head-counts (best for the group first, at most 20) and symmetric mixed equilibria."""
    n = g.size
    stable = [k for k in range(n + 1) if g.stable(k)]
    stable.sort(key=lambda k: -g.group_total(k))
    out: List[EquilibriumResult] = []
    for k in stable[:MAX_LISTED_GROUP_EQUILIBRIA]:
        groups = [(k, g.counted, g.with_counted[k - 1] if k else 0.0),
                  (n - k, g.other, g.without[k] if k < n else 0.0)]
        groups = [(size, act, pay) for size, act, pay in groups if size > 0]
        if len(groups) == 1:
            plan = f"Everyone chooses '{groups[0][1]}'."
        else:
            plan = ("Agree in advance who does what: "
                    + ", ".join(f"{size} of {n} choose '{act}'" for size, act, _ in groups) + ".")
        checks = []
        if k > 0:
            checks.append(f"someone choosing '{g.counted}' gets {_fmt(g.with_counted[k - 1])}, "
                          f"and {_fmt(g.without[k - 1])} by switching")
        if k < n:
            checks.append(f"someone choosing '{g.other}' gets {_fmt(g.without[k])}, "
                          f"and {_fmt(g.with_counted[k])} by switching")
        out.append(EquilibriumResult(
            equilibrium_type="nash",
            strategies={_group_name(size, n): act for size, act, _ in groups},
            payoffs={_group_name(size, n): pay for size, _, pay in groups},
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=f"No one gains by switching alone: {'; '.join(checks)}.",
            group_counts={g.counted: k, g.other: n - k},
            group_plan=plan,
        ))
    for p in g.mixed_equilibria():
        value, _ = g.expected(p)
        key = f"Each of the {n}"
        out.append(EquilibriumResult(
            equilibrium_type="nash",
            strategies={key: f"{g.counted} with probability {p:.0%}, otherwise {g.other}"},
            payoffs={key: value},
            is_pure_strategy=False,
            mixed_strategy={key: {g.counted: p, g.other: 1 - p}},
            is_pareto_optimal=None,
            stability_explanation=(
                f"Symmetric mixed equilibrium: when everyone else picks '{g.counted}' with "
                f"probability {p:.1%}, '{g.counted}' and '{g.other}' pay the same on average "
                f"({_fmt(value)}), so no one gains by changing."
            ),
            group_plan=(f"Without agreeing who does what, each person chooses '{g.counted}' "
                        f"{p:.0%} of the time."),
        ))
    return out, len(stable)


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
            population = population_game(context)
        except ValueError as e:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=str(e),
            )
        if population is not None:
            return self._solve_population(population, t0)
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

    def _solve_population(self, g: PopulationGame, t0: float) -> SolverResult:
        """Large group, by head-count; the headline answer is chosen as for listed players."""
        equilibria, n_stable = population_equilibria(g)
        if not equilibria:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="No equilibrium found.",
            )
        n = g.size
        pure = [e for e in equilibria if e.is_pure_strategy]  # best group total first
        everyone_same = [e for e in pure if 0 in e.group_counts.values()]
        mixed = [e for e in equilibria if not e.is_pure_strategy]
        primary = (everyone_same or pure or mixed)[0]

        def group_total(e: EquilibriumResult) -> float:
            return g.group_total(e.group_counts[g.counted])

        # ...unless a coordinated head-count is better for the group than everyone doing the same
        if everyone_same and group_total(pure[0]) > group_total(everyone_same[0]) + 1e-9:
            primary = pure[0]
        summary = f"{n_stable} stable head-count{'' if n_stable == 1 else 's'}"
        if n_stable > len(pure):
            summary += f" (the {len(pure)} best for the group are listed)"
        if mixed:
            summary += f" and {len(mixed)} symmetric mixed equilibri{'um' if len(mixed) == 1 else 'a'}"
        primary = primary.model_copy(update={
            "stability_explanation": f"{primary.stability_explanation} In a group of {n}, the game has {summary}."
        })
        others = [e for e in equilibria if e.strategies != primary.strategies or e.payoffs != primary.payoffs]
        return SolverResult(
            success=True,
            equilibrium=primary,
            all_equilibria=[primary] + others,
            solver_name=self.name,
            computation_time_ms=(time.perf_counter() - t0) * 1000.0,
            warnings=[f"Solved for the whole group of {n} by head-count; the players listed stand in for its members."],
        )
