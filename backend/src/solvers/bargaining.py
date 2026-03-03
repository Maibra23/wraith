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


def estimate_bargaining_power(context: GameContext) -> float:
    """
    Estimate player_1's bargaining power (0-1) from context.

    Default 0.5. Adjust based on BATNA ratio (higher BATNA -> more power for that player).
    Adjust based on power_dynamics text (keywords for player_1 or player_2 advantage).
    """
    power = 0.5
    outside = context.outside_options or {}
    if len(context.players) >= 2:
        pid1 = context.players[0].id
        pid2 = context.players[1].id
        d1 = outside.get(pid1)
        d2 = outside.get(pid2)
        if d1 is not None and d2 is not None and (d1 + d2) > 0:
            total_batna = d1 + d2
            power = d1 / total_batna
            power = max(0.1, min(0.9, power))
    text = (context.power_dynamics or "").lower()
    if not text:
        return power
    player_1_advantage = re.search(
        r"\b(player_1|first\s+party|employer|buyer|incumbent|row\s+player)\b|\b(stronger|more\s+leverage|advantage|upper\s+hand)\b.*\b(player_1|first|employer)\b",
        text,
        re.I,
    )
    player_2_advantage = re.search(
        r"\b(player_2|second\s+party|employee|seller|entrant|column\s+player)\b|\b(stronger|more\s+leverage|advantage|upper\s+hand)\b.*\b(player_2|second|employee)\b",
        text,
        re.I,
    )
    labels = {p.id: (p.label or "").lower() for p in context.players}
    for pid, label in labels.items():
        if label and label in text:
            if "leverage" in text or "advantage" in text or "stronger" in text:
                snippet = text[max(0, text.find(label) - 50) : text.find(label) + len(label) + 50]
                if "more" in snippet or "greater" in snippet or "advantage" in snippet:
                    if pid == context.players[0].id:
                        power = min(0.9, power + 0.15)
                    else:
                        power = max(0.1, power - 0.15)
    if player_1_advantage and not player_2_advantage:
        power = min(0.9, power + 0.1)
    elif player_2_advantage and not player_1_advantage:
        power = max(0.1, power - 0.1)
    return max(0.0, min(1.0, power))


class BargainingSolver(SolverBase):
    """
    Solver for Nash bargaining (surplus division with BATNAs).
    """

    _SUPPORTED = [
        GameType.NASH_BARGAINING,
        GameType.ALTERNATING_OFFERS,
        GameType.DIVIDE_DOLLAR,
        GameType.KALAI_SMORODINSKY,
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
        outside = context.outside_options or {}
        pid1 = context.players[0].id
        pid2 = context.players[1].id
        if len(outside) < 2:
            inferred = self._infer_batnas_from_payoffs(context)
            if inferred is None:
                # Divide-the-dollar / Kalai-Smorodinsky: assume BATNA 0 for both if missing
                if game_type in (GameType.DIVIDE_DOLLAR, GameType.KALAI_SMORODINSKY):
                    outside = {pid1: 0.0, pid2: 0.0}
                    warnings.append(
                        "BATNAs were not specified; assuming 0 for both players (equal split)."
                    )
                else:
                    return SolverResult(
                        success=False,
                        solver_name=self.name,
                        error_message="Bargaining requires outside_options (BATNA) for both players.",
                    )
            else:
                outside = inferred
        d1 = outside.get(pid1, 0.0)
        d2 = outside.get(pid2, 0.0)

        # Warn if BATNAs appear to be costs (negative or scenario mentions "pay" or "cost")
        scenario_lower = (context.raw_scenario or "").lower()
        if d1 < 0 or d2 < 0:
            warnings.append(
                "One or more BATNAs are negative. Ensure BATNA represents the value "
                "of the outside option, not a cost to be paid."
            )
        elif ("repair" in scenario_lower or "pay" in scenario_lower) and (d1 > 0 or d2 > 0):
            # Check for potential cost-as-BATNA confusion
            if "batna" in scenario_lower and ("$" in scenario_lower or "cost" in scenario_lower):
                warnings.append(
                    "BATNA should be the value of the outside option to the player. "
                    "If the alternative involves a cost (e.g., 'pay $100 to repair'), "
                    "the BATNA value might be negative or zero, not the cost amount."
                )

        total_value = self._infer_total_value(context, d1, d2)
        power = estimate_bargaining_power(context)
        setup = BargainingSetup(
            total_value=total_value,
            player_1_batna=float(d1),
            player_2_batna=float(d2),
            player_1_power=power,
        )
        solution = compute_nash_bargaining(setup, player_1_id=pid1, player_2_id=pid2)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SolverResult(
            success=True,
            bargaining_solution=solution,
            solver_name=self.name,
            computation_time_ms=elapsed_ms,
            warnings=warnings,
        )

    def _infer_total_value(self, context: GameContext, d1: float, d2: float) -> float:
        """Infer total value to divide from payoffs (sum per outcome) or use BATNAs + default surplus."""
        if context.players and context.payoffs:
            pids = {context.players[0].id, context.players[1].id}
            by_outcome: Dict[str, float] = {}
            for p in context.payoffs:
                if p.player not in pids:
                    continue
                by_outcome[p.outcome] = by_outcome.get(p.outcome, 0.0) + p.value
            if by_outcome:
                return max(by_outcome.values())
        return d1 + d2 + 50.0
