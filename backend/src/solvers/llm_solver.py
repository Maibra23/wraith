"""
LLM-based solver for game types where deterministic solvers fail or produce
incomplete results.

Supports: Nash bargaining, Stackelberg, cooperative games (coalition, cost
sharing, voting), and auction games via game-type-specific prompts and
structured JSON output.
"""

from __future__ import annotations

import json
import logging
import math
import time
from typing import Any, Dict, List, Optional, Set

from backend.src.game_theory.definitions import GameType, SolutionConcept
from backend.src.models.game import (
    BargainingSolution,
    EquilibriumResult,
    GameContext,
)
from backend.src.solvers.auction import bidder_count
from backend.src.solvers.base import SolverResult

logger = logging.getLogger(__name__)

_BARGAINING_TYPES: Set[GameType] = {
    GameType.NASH_BARGAINING,
    GameType.ULTIMATUM_GAME,
    GameType.ALTERNATING_OFFERS,
    GameType.DIVIDE_DOLLAR,
    GameType.KALAI_SMORODINSKY,
}

_SEQUENTIAL_TYPES: Set[GameType] = {
    GameType.STACKELBERG,
    GameType.CENTIPEDE,
    GameType.TRUST_GAME,
    GameType.ENTRY_DETERRENCE,
}

# Signaling games: the deterministic tree solver needs payoffs for every message/response
# pair, which parses often lack (no sender types), so these can land here
_SIGNALING_TYPES: Set[GameType] = {
    GameType.BEER_QUICHE,
    GameType.JOB_MARKET_SIGNALING,
    GameType.CHEAP_TALK,
}

_COOPERATIVE_TYPES: Set[GameType] = {
    GameType.COALITION_GAME,
    GameType.COST_SHARING_GAME,
    GameType.VOTING_GAME,
}

# N-player simultaneous social dilemmas: non-cooperative, solved for Nash equilibrium
# (the matrix solver only handles 2 players, so 3+ player versions land here)
_MULTIPLAYER_TYPES: Set[GameType] = {
    GameType.PUBLIC_GOODS,
    GameType.TRAGEDY_OF_COMMONS,
    GameType.VOLUNTEER_DILEMMA,
    GameType.MINORITY_GAME,
}

# Two-player simultaneous games: the matrix solver refuses an incomplete payoff table (it never
# substitutes textbook payoffs), so an estimate from the scenario text answers instead
_MATRIX_TYPES: Set[GameType] = {
    GameType.PRISONERS_DILEMMA,
    GameType.COORDINATION,
    GameType.BATTLE_OF_SEXES,
    GameType.CHICKEN,
    GameType.STAG_HUNT,
    GameType.MATCHING_PENNIES,
    GameType.DEADLOCK,
    GameType.HARMONY,
    # Repeated games are solved from the same two-player stage game
    GameType.REPEATED_PRISONERS_DILEMMA,
    GameType.GRIM_TRIGGER,
    GameType.TIT_FOR_TAT,
    GameType.FORGIVING_TIT_FOR_TAT,
}

_AUCTION_TYPES: Set[GameType] = {
    GameType.FIRST_PRICE_AUCTION,
    GameType.SECOND_PRICE_AUCTION,
    GameType.ALL_PAY_AUCTION,
    GameType.COMMON_VALUE_AUCTION,
}

SUPPORTED_TYPES: Set[GameType] = (
    _BARGAINING_TYPES | _SEQUENTIAL_TYPES | _SIGNALING_TYPES | _COOPERATIVE_TYPES
    | _MULTIPLAYER_TYPES | _AUCTION_TYPES | _MATRIX_TYPES
)

_BARGAINING_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "player_1_share": {"type": "number"},
        "player_2_share": {"type": "number"},
        "total_surplus": {"type": "number"},
        "player_1_batna": {"type": "number"},
        "player_2_batna": {"type": "number"},
        "player_1_power": {"type": "number"},
        "deal_reached": {"type": "boolean"},
        "reasoning": {"type": "string"},
    },
    "required": [
        "player_1_share", "player_2_share", "total_surplus",
        "player_1_batna", "player_2_batna", "deal_reached",
    ],
}

_EQUILIBRIUM_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "strategies": {
            "type": "object",
            "description": "Map of player_id -> chosen strategy name",
        },
        "payoffs": {
            "type": "object",
            "description": "Map of player_id -> numeric payoff at equilibrium",
        },
        "equilibrium_type": {"type": "string"},
        "is_pure_strategy": {"type": "boolean"},
        "reasoning": {"type": "string"},
    },
    "required": ["strategies", "payoffs", "equilibrium_type", "is_pure_strategy"],
}

# The model writes its fields in this order: checking the switches first keeps the answer from
# contradicting them. `working` is not shown; `reasoning` is.
_MULTIPLAYER_SCHEMA: Dict[str, Any] = {
    **_EQUILIBRIUM_SCHEMA,
    "properties": {
        "working": {"type": "string", "description": "The check of every switch, before the answer"},
        **_EQUILIBRIUM_SCHEMA["properties"],
    },
    "required": ["working", *_EQUILIBRIUM_SCHEMA["required"]],
}

_COOPERATIVE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "allocations": {
            "type": "object",
            "description": "Map of player_id -> Shapley value allocation",
        },
        "grand_coalition_value": {"type": "number"},
        "reasoning": {"type": "string"},
    },
    "required": ["allocations", "grand_coalition_value"],
}

_AUCTION_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "strategies": {
            "type": "object",
            "description": "Map of player_id -> optimal bid string",
        },
        "payoffs": {
            "type": "object",
            "description": "Map of player_id -> expected surplus",
        },
        "winner": {"type": "string"},
        "equilibrium_type": {"type": "string"},
        "reasoning": {"type": "string"},
    },
    "required": ["strategies", "payoffs", "equilibrium_type"],
}


def _number(value: Any) -> Optional[float]:
    """A finite number from the model's answer, or None for a missing, null or worded value."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _numbers(values: Any) -> Dict[str, float]:
    """The entries of the model's answer that hold a number. A missing one is left out, never set to 0."""
    items = values.items() if isinstance(values, dict) else ()
    return {str(k): n for k, v in items if (n := _number(v)) is not None}


def _failed(solver_name: str, message: str, t0: float) -> SolverResult:
    return SolverResult(
        success=False,
        solver_name=solver_name,
        error_message=message,
        computation_time_ms=(time.perf_counter() - t0) * 1000,
    )


def _format_context(context: GameContext) -> str:
    """Serialize GameContext to a compact text block for the LLM prompt."""
    lines = [f"Scenario: {context.raw_scenario or '(none)'}"]
    lines.append(f"Players: {', '.join(p.label or p.id for p in context.players)}")
    if context.actions:
        lines.append(f"Actions: {json.dumps(context.actions)}")
    if context.payoffs:
        payoff_strs = [
            f"  {p.player}: outcome='{p.outcome}' value={p.value}"
            for p in context.payoffs
        ]
        lines.append("Payoffs:\n" + "\n".join(payoff_strs))
    if context.outside_options:
        lines.append(f"Outside options (BATNAs): {json.dumps(context.outside_options)}")
    if context.timing:
        lines.append(f"Timing: {context.timing}")
    if context.information:
        lines.append(f"Information: {context.information}")
    if context.power_dynamics:
        lines.append(f"Power dynamics: {context.power_dynamics}")
    return "\n".join(lines)


def _build_bargaining_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    p1 = context.players[0] if context.players else None
    p2 = context.players[1] if len(context.players) > 1 else None
    p1_label = (p1.label or p1.id) if p1 else "Player 1"
    p2_label = (p2.label or p2.id) if p2 else "Player 2"

    return f"""You are a game theory expert. Solve this {game_type.value} problem.

{ctx_text}

INSTRUCTIONS:
1. Identify the disagreement point (BATNA) for each player.
   - If "walks away with nothing", BATNA = 0. If the text mentions no alternative, use 0 and say so in the reasoning.
   - If "current job pays $X" or "can get $X elsewhere", BATNA = X.
2. Compute the total surplus available for division.
3. Apply the Nash Bargaining Solution: each player gets BATNA + share of surplus
   weighted by bargaining power (default 50/50 unless power dynamics indicated).
4. If {game_type.value} is ultimatum_game, the proposer keeps almost all surplus.
5. If {game_type.value} is alternating_offers, use Rubinstein's result with discount factors.

Return JSON with:
- player_1_share: {p1_label}'s final payoff (number)
- player_2_share: {p2_label}'s final payoff (number)
- total_surplus: total surplus above BATNAs (number)
- player_1_batna: {p1_label}'s BATNA (number)
- player_2_batna: {p2_label}'s BATNA (number)
- player_1_power: {p1_label}'s bargaining power 0-1 (number, default 0.5)
- deal_reached: whether a deal is rational (boolean)
- reasoning: brief explanation (string)"""


def _build_sequential_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    return f"""You are a game theory expert. Solve this {game_type.value} (sequential game) using backward induction.

{ctx_text}

INSTRUCTIONS:
1. Identify the game tree: who moves first (leader), who responds (follower).
2. Apply backward induction: start from terminal nodes, determine follower's best response
   to each leader action, then determine leader's optimal action given follower responses.
3. For Stackelberg: leader commits to action, follower best-responds.
4. For Entry Deterrence: entrant decides to enter or not; incumbent fights or accommodates.
5. Report the subgame-perfect equilibrium strategies and resulting payoffs.

Return JSON with:
- strategies: map of player_id to chosen action (e.g. {{"player_1": "High", "player_2": "Match"}})
- payoffs: map of player_id to numeric equilibrium payoff
- equilibrium_type: "subgame_perfect" or "backward_induction"
- is_pure_strategy: true (backward induction yields pure strategies)
- reasoning: brief explanation of the backward induction steps"""


def _build_signaling_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    sender = context.players[0] if context.players else None
    receiver = context.players[1] if len(context.players) > 1 else None
    s_label = (sender.label or sender.id) if sender else "player_1"
    r_label = (receiver.label or receiver.id) if receiver else "player_2"
    return f"""You are a game theory expert. Solve this {game_type.value} signaling game for a perfect Bayesian equilibrium.

{ctx_text}

INSTRUCTIONS:
1. The sender ({s_label}) has private information (a type, e.g. high/low ability or good/bad mood)
   that the receiver ({r_label}) cannot observe. Infer the types and their payoffs from the scenario.
2. The sender chooses a message/signal; the receiver observes it, updates beliefs with Bayes' rule,
   and best-responds.
3. Check whether the equilibrium is separating (types send different signals), pooling (same signal),
   or babbling (for cheap talk: messages ignored). For cheap talk, informative messages are credible
   only if sender and receiver interests are aligned enough. A babbling equilibrium always exists, so
   report the most informative equilibrium that is stable: when both players want the receiver's
   action to match the sender's private information, that is the truthful (separating) one.
4. For job market signaling, the signal must be cheaper for the high type than the low type to separate.
5. Use only numbers stated in the scenario; do not invent payoffs.

Return JSON with:
- strategies: map of player_id to a short strategy description (the sender's plan by type, the
  receiver's response to each signal)
- payoffs: map of player_id to numeric expected payoff at the equilibrium (use the scenario's numbers)
- equilibrium_type: "perfect_bayesian"
- is_pure_strategy: true unless players randomize
- reasoning: brief explanation (separating/pooling/babbling and why it is stable)"""


def _build_cooperative_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    player_ids = [p.id for p in context.players]
    return f"""You are a game theory expert. Solve this {game_type.value} (cooperative game).

{ctx_text}

Players: {json.dumps(player_ids)}

INSTRUCTIONS:
1. Extract the characteristic function v(S) for all coalitions from the scenario/payoffs.
2. Compute the Shapley value for each player:
   φᵢ = Σ over all coalitions S not containing i:
         [|S|!(n-|S|-1)!/n!] × [v(S∪{{i}}) - v(S)]
3. For voting games: v(S) = 1 if S is winning coalition, 0 otherwise.
   The Shapley value becomes the Shapley-Shubik power index.
4. For cost sharing: allocate total cost proportional to Shapley values.
5. Verify: sum of Shapley values = v(N) (grand coalition value).

Return JSON with:
- allocations: map of player_id to Shapley value (number)
- grand_coalition_value: v(N) total (number)
- reasoning: brief explanation"""


def _build_multiplayer_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    player_ids = [p.id for p in context.players]
    if len(player_ids) == 2:
        return f"""You are a game theory expert. Solve this {game_type.value} (two-player simultaneous game).

{ctx_text}

Players: {json.dumps(player_ids)}

INSTRUCTIONS:
1. Some payoffs are missing from the extracted data. Use ONLY what the scenario text states or
   clearly implies; do not substitute textbook values. Say in the reasoning which outcomes you had
   to judge from the text.
2. Find a Nash equilibrium: no player gains by switching alone. If there is no pure one, give the
   mixed one and describe it in the action names (e.g. "Pay 75% of the time").
3. If several equilibria exist, report the payoff-dominant one and mention the others.

Return JSON with, in this order:
- working: for each candidate outcome, what each player gets now and after switching alone
- strategies: map of player_id to chosen action in an outcome that passed the check
- payoffs: map of player_id to numeric equilibrium payoff
- equilibrium_type: "nash_equilibrium"
- is_pure_strategy: true if pure, false if mixed
- reasoning: one or two short sentences for the reader on why no player gains by switching alone from
  the strategies above"""
    return f"""You are a game theory expert. Solve this {game_type.value} (N-player simultaneous, non-cooperative game).

{ctx_text}

Players: {json.dumps(player_ids)}

INSTRUCTIONS:
1. Each player picks an action at the same time; payoffs usually depend on own action and
   how many others contribute/volunteer/use the resource.
2. Find a pure-strategy Nash equilibrium: a profile where no single player can gain by
   unilaterally switching. Check both contributors (would they gain by skipping?) and
   non-contributors (would they gain by joining?).
3. If several equilibria exist, report the payoff-dominant one and mention the others.
4. For volunteer_dilemma: in pure equilibria exactly one player volunteers; mention the
   symmetric mixed equilibrium if relevant.
5. Contrast the equilibrium with the socially optimal outcome (free-riding vs. efficiency).

Return JSON with, in this order:
- working: for each possible number of players choosing the first action, what a player gets now and
  after switching alone
- strategies: map of player_id to chosen action in an outcome that passed the check
  (e.g. {{"player_1": "Contribute", "player_2": "Skip"}})
- payoffs: map of player_id to numeric equilibrium payoff
- equilibrium_type: "nash_equilibrium"
- is_pure_strategy: true if pure, false if mixed
- reasoning: one or two short sentences for the reader on why no player gains by switching alone from
  the strategies above"""


def _build_auction_prompt(context: GameContext, game_type: GameType) -> str:
    ctx_text = _format_context(context)
    n = bidder_count(context)
    return f"""You are a game theory expert. Solve this {game_type.value} auction.

{ctx_text}

Number of bidders: {n}

INSTRUCTIONS:
1. For first_price_auction: optimal bid = value × (n-1)/n where n = number of bidders.
   Expected surplus for winner = value / n.
2. For second_price_auction (Vickrey): dominant strategy is bid = value (truthful bidding).
   Winner pays second-highest bid.
3. For all_pay_auction: all bidders pay their bids. Use mixed strategy equilibrium.
4. For common_value_auction: optimal bid = estimate × (n-1)(n+2)/(2n²) (winner's curse; the value is
   the average of all estimates).
5. Identify each bidder's valuation from payoffs or outside_options.
6. Compute optimal bids and expected payoffs.

Return JSON with:
- strategies: map of player_id to bid description (e.g. "Bid 75.0")
- payoffs: map of player_id to expected surplus (number)
- winner: player_id of likely winner (or "mixed" if uncertain)
- equilibrium_type: "bayesian_nash" or "dominant_strategy"
- reasoning: brief explanation"""


class LLMSolver:
    """
    LLM-based solver that uses structured prompts to solve game types
    where deterministic solvers may fail or produce incomplete results.
    """

    def __init__(self, provider: Any) -> None:
        self._provider = provider

    async def solve(
        self, context: GameContext, game_type: GameType
    ) -> SolverResult:
        t0 = time.perf_counter()
        try:
            if game_type in _BARGAINING_TYPES:
                return await self._solve_bargaining(context, game_type, t0)
            elif game_type in _SEQUENTIAL_TYPES or game_type in _SIGNALING_TYPES:
                return await self._solve_sequential(context, game_type, t0)
            elif game_type in _COOPERATIVE_TYPES:
                return await self._solve_cooperative(context, game_type, t0)
            elif game_type in _MULTIPLAYER_TYPES or game_type in _MATRIX_TYPES:
                return await self._solve_multiplayer(context, game_type, t0)
            elif game_type in _AUCTION_TYPES:
                return await self._solve_auction(context, game_type, t0)
            else:
                return SolverResult(
                    success=False,
                    solver_name="LLM Solver",
                    error_message=f"LLM solver does not support {game_type.value}",
                    computation_time_ms=(time.perf_counter() - t0) * 1000,
                )
        except Exception as e:
            elapsed = (time.perf_counter() - t0) * 1000
            logger.error("LLM solver failed for %s: %s", game_type.value, e, exc_info=True)
            return SolverResult(
                success=False,
                solver_name="LLM Solver",
                error_message=f"LLM solver error: {e}",
                computation_time_ms=elapsed,
            )

    async def _solve_bargaining(
        self, context: GameContext, game_type: GameType, t0: float
    ) -> SolverResult:
        prompt = _build_bargaining_prompt(context, game_type)
        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_BARGAINING_SCHEMA,
            system_prompt="You are a game theory solver. Return only valid JSON.",
            temperature=0.2,
        )
        p1_id = context.players[0].id if context.players else "player_1"
        p2_id = context.players[1].id if len(context.players) > 1 else "player_2"

        p1_share, p2_share, p1_batna, p2_batna = (
            _number(raw.get(key))
            for key in ("player_1_share", "player_2_share", "player_1_batna", "player_2_batna")
        )
        if None in (p1_share, p2_share, p1_batna, p2_batna):
            return _failed(
                "LLM Solver (Bargaining)",
                "The estimate left out what a side gets with or without a deal.", t0,
            )
        gain = p1_share + p2_share - p1_batna - p2_batna
        total_surplus = _number(raw.get("total_surplus"))
        if total_surplus is None:
            total_surplus = gain
        p1_power = _number(raw.get("player_1_power"))
        if p1_power is None:
            p1_power = min(1.0, max(0.0, (p1_share - p1_batna) / gain)) if gain > 0 else 0.5
        deal_reached = bool(raw.get("deal_reached", True))

        bargaining = BargainingSolution(
            equilibrium_split={p1_id: p1_share, p2_id: p2_share},
            bargaining_power={p1_id: p1_power, p2_id: 1.0 - p1_power},
            reservation_values={p1_id: p1_batna, p2_id: p2_batna},
            total_surplus=max(0, total_surplus),
            deal_reached=deal_reached,
        )
        elapsed = (time.perf_counter() - t0) * 1000
        reasoning = raw.get("reasoning", "")
        warnings = [f"LLM solver used: {reasoning}"] if reasoning else ["LLM solver used"]
        logger.info("[LLM_SOLVE] bargaining completed in %.1fms", elapsed)
        return SolverResult(
            success=True,
            bargaining_solution=bargaining,
            solver_name="LLM Solver (Bargaining)",
            computation_time_ms=elapsed,
            warnings=warnings,
        )

    async def _solve_sequential(
        self, context: GameContext, game_type: GameType, t0: float
    ) -> SolverResult:
        signaling = game_type in _SIGNALING_TYPES
        prompt = (
            _build_signaling_prompt(context, game_type)
            if signaling
            else _build_sequential_prompt(context, game_type)
        )
        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_EQUILIBRIUM_SCHEMA,
            system_prompt="You are a game theory solver. Return only valid JSON.",
            temperature=0.2,
        )
        solver_name = "LLM Solver (Signaling)" if signaling else "LLM Solver (Sequential)"
        strategies = raw.get("strategies") or {}
        payoffs = _numbers(raw.get("payoffs"))
        if not strategies:
            return _failed(solver_name, "LLM produced no equilibrium strategies.", t0)
        eq_type = raw.get("equilibrium_type", "perfect_bayesian" if signaling else "subgame_perfect")
        is_pure = raw.get("is_pure_strategy", True)

        equilibrium = EquilibriumResult(
            equilibrium_type=eq_type,
            strategies=strategies,
            payoffs=payoffs,
            is_pure_strategy=is_pure,
            is_pareto_optimal=None,
            stability_explanation=raw.get("reasoning", "Solved via backward induction (LLM)."),
        )
        elapsed = (time.perf_counter() - t0) * 1000
        reasoning = raw.get("reasoning", "")
        warnings = [f"LLM solver used: {reasoning}"] if reasoning else ["LLM solver used"]
        logger.info("[LLM_SOLVE] sequential completed in %.1fms", elapsed)
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name=solver_name,
            computation_time_ms=elapsed,
            warnings=warnings,
        )

    async def _solve_multiplayer(
        self, context: GameContext, game_type: GameType, t0: float
    ) -> SolverResult:
        prompt = _build_multiplayer_prompt(context, game_type)
        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_MULTIPLAYER_SCHEMA,
            system_prompt="You are a game theory solver. Return only valid JSON.",
            temperature=0.2,
        )
        strategies = raw.get("strategies") or {}
        payoffs = _numbers(raw.get("payoffs"))
        if not strategies:
            return _failed("LLM Solver (N-player)", "LLM produced no equilibrium strategies.", t0)

        equilibrium = EquilibriumResult(
            equilibrium_type=raw.get("equilibrium_type", "nash_equilibrium"),
            strategies=strategies,
            payoffs=payoffs,
            is_pure_strategy=raw.get("is_pure_strategy", True),
            is_pareto_optimal=None,
            stability_explanation=raw.get("reasoning", "Nash equilibrium computed via LLM."),
        )
        elapsed = (time.perf_counter() - t0) * 1000
        reasoning = raw.get("reasoning", "")
        warnings = [f"LLM solver used: {reasoning}"] if reasoning else ["LLM solver used"]
        logger.info("[LLM_SOLVE] multiplayer completed in %.1fms", elapsed)
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name="LLM Solver (N-player)",
            computation_time_ms=elapsed,
            warnings=warnings,
        )

    async def _solve_cooperative(
        self, context: GameContext, game_type: GameType, t0: float
    ) -> SolverResult:
        prompt = _build_cooperative_prompt(context, game_type)
        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_COOPERATIVE_SCHEMA,
            system_prompt="You are a game theory solver. Return only valid JSON.",
            temperature=0.2,
        )
        allocations = _numbers(raw.get("allocations"))
        player_ids = [p.id for p in context.players]
        if not allocations:
            return _failed("LLM Solver (Cooperative)", "LLM produced empty Shapley allocations.", t0)

        strategies = {p: "Shapley allocation" for p in player_ids}
        equilibrium = EquilibriumResult(
            equilibrium_type="shapley_value",
            strategies=strategies,
            payoffs=allocations,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=raw.get("reasoning", "Shapley value computed via LLM."),
        )
        elapsed = (time.perf_counter() - t0) * 1000
        warnings = ["LLM solver used for Shapley value computation"]
        logger.info("[LLM_SOLVE] cooperative completed in %.1fms", elapsed)
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name="LLM Solver (Cooperative)",
            computation_time_ms=elapsed,
            warnings=warnings,
        )

    async def _solve_auction(
        self, context: GameContext, game_type: GameType, t0: float
    ) -> SolverResult:
        prompt = _build_auction_prompt(context, game_type)
        raw = await self._provider.complete_json(
            prompt=prompt,
            schema=_AUCTION_SCHEMA,
            system_prompt="You are a game theory solver. Return only valid JSON.",
            temperature=0.2,
        )
        strategies = raw.get("strategies") or {}
        payoffs = _numbers(raw.get("payoffs"))
        if not strategies:
            return _failed("LLM Solver (Auction)", "LLM produced no bids.", t0)
        eq_type = raw.get("equilibrium_type", "bayesian_nash")

        equilibrium = EquilibriumResult(
            equilibrium_type=eq_type,
            strategies=strategies,
            payoffs=payoffs,
            is_pure_strategy=True,
            is_pareto_optimal=None,
            stability_explanation=raw.get("reasoning", "Auction equilibrium solved via LLM."),
        )
        elapsed = (time.perf_counter() - t0) * 1000
        warnings = ["LLM solver used for auction equilibrium"]
        logger.info("[LLM_SOLVE] auction completed in %.1fms", elapsed)
        return SolverResult(
            success=True,
            equilibrium=equilibrium,
            solver_name="LLM Solver (Auction)",
            computation_time_ms=elapsed,
            warnings=warnings,
        )
