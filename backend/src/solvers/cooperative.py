"""
Cooperative game solver (Shapley value and core).

Provides CharacteristicFunction, shapley_value, is_in_core, and CooperativeSolver
for coalition games.
"""

from __future__ import annotations

import itertools
import math
import re
import time
from typing import Dict, List

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import EquilibriumResult, GameContext
from backend.src.solvers.base import SolverBase, SolverResult
from backend.src.utils.player_names import verb_for


class CharacteristicFunction:
    """
    Characteristic function v(S) for cooperative games.

    values: coalition (frozenset of player ids) -> value (float).
    """

    def __init__(self, values: Dict[frozenset, float] | None = None) -> None:
        self.values: Dict[frozenset, float] = dict(values or {})
        self.values.setdefault(frozenset(), 0.0)

    def __getitem__(self, coalition: frozenset) -> float:
        return self.values.get(coalition, 0.0)

    @classmethod
    def from_context(cls, context: GameContext) -> "CharacteristicFunction":
        """
        Build characteristic function from context payoffs.

        Expects context.payoffs with outcome describing coalition:
        - outcome "player_1" or "player_1,player_2" (comma-separated player ids).
        - outcome may also use player labels (e.g., "Maya", "Maya,James").
        Value is the coalition value v(S). Multiple payoffs for same coalition
        (e.g. one per player) are collapsed to one value (first seen).
        """
        player_ids = [p.id for p in context.players]
        values: Dict[frozenset, float] = {frozenset(): 0.0}

        # Build label-to-id mapping for flexible matching
        label_to_id: Dict[str, str] = {}
        for p in context.players:
            label_to_id[p.id.lower()] = p.id
            if p.label:
                label_to_id[p.label.lower()] = p.id

        def member(part: str) -> str | None:
            part = part.strip().lower()
            if part in label_to_id:
                return label_to_id[part]
            # "Maya alone", "TechCorp (solo)": a single known name inside the fragment
            hits = {pid for name, pid in label_to_id.items() if re.search(rf"\b{re.escape(name)}\b", part)}
            return hits.pop() if len(hits) == 1 else None

        # coalition -> {reporting player: value}; several entries per coalition are common
        entries: Dict[frozenset, Dict[str, float]] = {}
        for pay in context.payoffs:
            outcome = (pay.outcome or "").strip()
            if not outcome:
                continue
            # Formats: "Maya,James", "Maya+James", "Maya, James and Sam", "v(Maya,James)"
            if outcome.lower().startswith("v(") and ")" in outcome:
                outcome = outcome[2:outcome.rindex(")")]
            parts = [s for s in re.split(r",|\+|&|\band\b|/", outcome) if s.strip()]
            ids = [member(part) for part in parts]
            if not ids or any(i is None for i in ids):
                continue
            coalition = frozenset(ids)
            entries.setdefault(coalition, {}).setdefault(pay.player, float(pay.value))

        for coalition, by_player in entries.items():
            vals = list(by_player.values())
            if len(set(vals)) == 1:
                values[coalition] = vals[0]  # the same v(S) repeated per player
            elif set(by_player) == set(coalition):
                values[coalition] = sum(vals)  # one share per member -> v(S) is their total
            else:
                values[coalition] = vals[0]

        return cls(values=values)


def shapley_value(
    char_func: CharacteristicFunction,
    players: List[str],
) -> Dict[str, float]:
    """
    Compute Shapley value for each player.

    φᵢ(v) = Σ_{S⊆N\\{i}} [|S|!(n-|S|-1)!/n!] × [v(S∪{i}) - v(S)]

    Uses itertools.combinations for subsets of N\\{i}.
    """
    n = len(players)
    if n == 0:
        return {}
    shapley: Dict[str, float] = {p: 0.0 for p in players}
    for player in players:
        others = [p for p in players if p != player]
        for size in range(n):
            for subset in itertools.combinations(others, size):
                S = frozenset(subset)
                S_with_i = S | {player}
                v_with = char_func[S_with_i]
                v_without = char_func[S]
                marginal = v_with - v_without
                weight = (
                    math.factorial(size)
                    * math.factorial(n - size - 1)
                    / math.factorial(n)
                )
                shapley[player] += weight * marginal
    return shapley


def is_in_core(
    allocation: Dict[str, float],
    char_func: CharacteristicFunction,
    players: List[str],
    tolerance: float = 1e-10,
) -> bool:
    """
    Check if allocation is in the core.

    Allocation is in the core iff no blocking coalition exists:
    for all S, sum_{i in S} x_i >= v(S).
    """
    for size in range(1, len(players) + 1):
        for subset in itertools.combinations(players, size):
            S = frozenset(subset)
            coalition_value = char_func[S]
            allocation_sum = sum(allocation.get(p, 0.0) for p in subset)
            if allocation_sum < coalition_value - tolerance:
                return False
    return True


COST_SHARE_STRATEGY = "Pay your Shapley cost share"

_COST_PATTERN = re.compile(
    r"\bcosts?\s+(?:us\s+|them\s+)?\$\s?(\d[\d,]*(?:\.\d+)?)", re.I
)


def _shared_cost(context: GameContext) -> float | None:
    """The single price of a shared good ("a plan that costs $40"), if the text states exactly one."""
    amounts = {float(m.replace(",", "")) for m in _COST_PATTERN.findall(context.raw_scenario or "")}
    return amounts.pop() if len(amounts) == 1 else None


_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_QUOTA = re.compile(
    r"(more than|over|above|at least|a majority of|majority of)\s+(\d+(?:\.\d+)?)\s*%"
    r"|(\d+(?:\.\d+)?)\s*%\s*(or more|to pass|needed|required|majority)",
    re.I,
)


def _weighted_voting_game(context: GameContext):
    """
    Weighted voting game from vote shares in the text: "shareholders with 50%, 30% and 20%;
    a motion needs more than 50%". v(S) = 1 when S's votes meet the quota, else 0.
    Shares come from each player's label ("A (50%)") or, failing that, the percentages in the
    text in player order. Returns (CharacteristicFunction, note) or None.
    """
    players = [p.id for p in context.players]
    text = context.raw_scenario or ""
    weights: Dict[str, float] = {}
    for p in context.players:
        m = _PERCENT.search(p.label or "")
        if m:
            weights[p.id] = float(m.group(1))
    quota_match = _QUOTA.search(text)
    quota_spans = []
    if quota_match:
        quota_spans.append(quota_match.span())
    if len(weights) != len(players):
        shares = [
            float(m.group(1)) for m in _PERCENT.finditer(text)
            if not any(a <= m.start() < b for a, b in quota_spans)
        ]
        if len(shares) != len(players):
            return None
        weights = dict(zip(players, shares))
    total = sum(weights.values())
    if total <= 0:
        return None
    if quota_match:
        phrase = (quota_match.group(1) or "").lower()
        level = float(quota_match.group(2) or quota_match.group(3))
        strict = phrase in ("more than", "over", "above") or phrase.startswith(("a majority", "majority"))
    else:
        level, strict = 50.0, True
    threshold = level / 100 * total if level <= 100 and total > 100.5 else level

    def wins(S) -> bool:
        votes = sum(weights[p] for p in S)
        return votes > threshold + 1e-9 if strict else votes >= threshold - 1e-9

    values = {frozenset(): 0.0}
    for size in range(1, len(players) + 1):
        for S in itertools.combinations(players, size):
            values[frozenset(S)] = 1.0 if wins(S) else 0.0
    note = (
        f"Voting power computed from vote shares {', '.join(f'{w:g}' for w in weights.values())} "
        f"with a quota of {'more than' if strict else 'at least'} {level:g}% "
        "(Shapley-Shubik index: how often each voter turns a losing group into a winning one)."
    )
    return CharacteristicFunction(values), note


def _is_additive(char_func: CharacteristicFunction, players: List[str], tol: float = 1e-6) -> bool:
    """True when every listed group's value is the sum of its members' own values."""
    singles = {p: char_func.values.get(frozenset([p])) for p in players}
    if any(v is None for v in singles.values()):
        return False
    return all(
        abs(v - sum(singles[p] for p in S)) <= tol * max(1.0, abs(v))
        for S, v in char_func.values.items() if S
    )


def _core_note(
    allocation: Dict[str, float],
    char_func: CharacteristicFunction,
    players: List[str],
    labels: Dict[str, str],
) -> str:
    """One sentence on core stability: can some smaller group do better on its own?"""
    if is_in_core(allocation, char_func, players, tolerance=1e-6):
        return "The split is in the core: no smaller group could get more by breaking away."
    worst, gap = None, 0.0
    for size in range(1, len(players)):
        for S in itertools.combinations(players, size):
            short = char_func[frozenset(S)] - sum(allocation[p] for p in S)
            if short > gap:
                worst, gap = S, short
    names = " + ".join(labels[p] for p in worst)
    return (
        f"The split is not in the core: {names} would get {gap:,.2f} more by breaking away, "
        f"so this division may not hold without side agreements."
    )


class CooperativeSolver(SolverBase):
    """
    Solver for coalition games using Shapley value.
    """

    _SUPPORTED = [
        GameType.COALITION_GAME,
        GameType.COST_SHARING_GAME,
        GameType.VOTING_GAME,
    ]

    @property
    def name(self) -> str:
        return "Cooperative Solver"

    @property
    def supported_game_types(self) -> List[GameType]:
        return list(self._SUPPORTED)

    @property
    def solution_concept(self) -> SolutionConcept:
        return SolutionConcept.SHAPLEY_VALUE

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
                error_message="Game type not supported or too few players.",
            )
        try:
            char_func = CharacteristicFunction.from_context(context)
        except Exception as e:
            return SolverResult(
                success=False,
                solver_name=self.name,
                error_message=f"Failed to build characteristic function: {e}",
            )
        weighted_note = None
        if len(char_func.values) <= 1 and game_type == GameType.VOTING_GAME:
            built = _weighted_voting_game(context)
            if built is not None:
                char_func, weighted_note = built
        if len(char_func.values) <= 1:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message=(
                    "Coalition values not extracted. For cooperative / cost-sharing / voting games, "
                    "provide payoffs with outcome as coalition identifier (e.g. 'player_1', 'player_1,player_2') "
                    "and value as the coalition value v(S)."
                ),
            )
        players = [p.id for p in context.players]
        labels = {p.id: (p.label or p.id) for p in context.players}
        grand = frozenset(players)
        if grand not in char_func.values:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="The value of the full group (all players together) was not given.",
            )
        warnings: List[str] = [weighted_note] if weighted_note else []
        missing = [
            S for size in range(1, len(players))
            for S in map(frozenset, itertools.combinations(players, size))
            if S not in char_func.values
        ]
        if missing:
            warnings.append(
                f"{len(missing)} smaller group value(s) were not given and were taken as 0: "
                + ", ".join("+".join(labels[p] for p in sorted(S)) for S in missing[:6])
            )

        cost = _shared_cost(context) if game_type == GameType.COST_SHARING_GAME else None
        if cost is not None and _is_additive(char_func, players) and char_func[grand] > cost:
            return self._solve_cost_sharing(char_func, players, labels, cost, warnings, t0)

        allocation = shapley_value(char_func, players)
        if not allocation:
            return SolverResult(
                success=False,
                solver_name=self.name,
                computation_time_ms=(time.perf_counter() - t0) * 1000.0,
                error_message="Shapley value produced empty allocation.",
            )
        core_note = _core_note(allocation, char_func, players, labels)
        if char_func[grand] < 0 and all(v <= 0 for S, v in char_func.values.items() if S):
            # Every group value is a cost (a fare, a plan's price, given as a minus amount):
            # show what each person pays, as the fixed-price cost split does
            payments = {p: -allocation[p] for p in players}
            shares = "; ".join(f"{labels[p]} {verb_for(labels[p], 'pays')} {payments[p]:,.2f}" for p in players)
            equilibrium = EquilibriumResult(
                equilibrium_type="shapley_value",
                strategies={p: COST_SHARE_STRATEGY for p in players},
                payoffs=payments,
                is_pure_strategy=True,
                is_pareto_optimal=None,
                stability_explanation=(
                    "Shapley cost shares: each person pays the average extra cost they add to "
                    f"every group they could join, and the payments add up to the full "
                    f"{-char_func[grand]:,.2f}. {shares}. " + core_note
                ),
            )
        else:
            equilibrium = EquilibriumResult(
                equilibrium_type="shapley_value",
                strategies={p: "Shapley allocation" for p in players},
                payoffs=allocation,
                is_pure_strategy=True,
                is_pareto_optimal=None,
                stability_explanation=(
                    "Shapley value: each player receives their average marginal contribution "
                    "to every group they could join. " + core_note
                ),
            )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )

    def _solve_cost_sharing(
        self,
        gross: CharacteristicFunction,
        players: List[str],
        labels: Dict[str, str],
        cost: float,
        warnings: List[str],
        t0: float,
    ) -> SolverResult:
        """
        Shared good with one fixed price: a group's surplus is max(0, its total value - cost).
        The Shapley value of that surplus game is each member's fair gain; their fair payment
        is their own value minus that gain (payments sum to the cost).
        """
        surplus = CharacteristicFunction({
            S: max(0.0, v - cost) for S, v in gross.values.items() if S
        })
        gains = shapley_value(surplus, players)
        payments = {p: gross[frozenset([p])] - gains[p] for p in players}
        # One shared label: the results card shows a single strategy for Shapley results,
        # with each player's amount (payoffs) beside it
        strategies = {p: COST_SHARE_STRATEGY for p in players}
        shares = "; ".join(
            f"{labels[p]} {verb_for(labels[p], 'pays')} {payments[p]:,.2f} (net gain {gains[p]:,.2f})" for p in players
        )
        warnings.append(
            f"Values were converted to a cost-sharing game: any group pays the {cost:,.2f} "
            f"cost, so its surplus is its total value minus the cost. Payoffs show each "
            f"person's fair payment."
        )
        equilibrium = EquilibriumResult(
            equilibrium_type="shapley_value",
            strategies=strategies,
            payoffs=payments,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=(
                f"Shapley value of the surplus game (value minus the {cost:,.2f} cost): each "
                f"person pays their own value minus their average marginal contribution to "
                f"the surplus; payments add up to the cost. {shares}. "
                + _core_note(gains, surplus, players, labels)
            ),
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )
