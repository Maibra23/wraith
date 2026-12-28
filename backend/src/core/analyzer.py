"""
Analyzer engine: orchestrates the full game theory analysis pipeline.

Pipeline: Parse -> Classify -> Solve -> Verify -> Explain.
"""

from __future__ import annotations

import asyncio
import os
import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier, ultimatum_cue
from backend.src.models.game import (
    BargainingSolution,
    EquilibriumResult,
    GameClassification,
    GameContext,
    Payoff,
)
from backend.src.solvers.auction import AUCTION_TYPES, keep_only_valuations, outside_option_is_value
from backend.src.solvers.base import SolverResult
from backend.src.solvers.nplayer import payoff_source
from backend.src.verifiers.equilibrium import VerificationResult
from backend.src.verifiers.status import VerificationStatus
from backend.src.utils.player_names import subject, verb_for
from backend.src.utils.warning_collector import (
    WarningCollector,
    warning_collector_var,
    emit_warning,
)
from backend.src.core.pipeline_context import PipelineContext


class AnalysisStep(Enum):
    PARSING = "parsing"
    CLASSIFICATION = "classification"
    SOLVING = "solving"
    VERIFICATION = "verification"
    EXPLANATION = "explanation"


@dataclass
class AnalysisResult:
    """Complete result of game theory analysis."""

    session_id: str
    success: bool
    game_context: Optional[GameContext] = None
    classification: Optional[GameClassification] = None
    solution: Optional[SolverResult] = None
    verification: Optional[VerificationResult] = None
    explanation: Optional[str] = None
    current_step: AnalysisStep = AnalysisStep.PARSING
    error_message: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    total_time_ms: float = 0.0
    assumptions: List[Any] = field(default_factory=list)
    adjustable_parameters: List[Dict[str, Any]] = field(default_factory=list)
    original_game_context: Optional[GameContext] = None
    reading_edited: bool = False  # the user corrected the numbers read from the scenario
    corrected_entries: Set[str] = field(default_factory=set)  # ids of the numbers the user corrected
    explanation_stale: bool = False  # explanation describes the numbers before that correction


DISAMBIGUATION_THRESHOLD = 0.6
TIE_BREAKER_MAX_CONFIDENCE = 0.7  # shown as "Moderate match" at most
NOT_ENOUGH_DETAIL = "Not enough detail to analyze"
CORRECTION_NOT_SOLVABLE = "The exact solver could not use the corrected numbers"


def _has_quantitative_detail(context: GameContext) -> bool:
    """True when the parse holds any number a solver could use (payoffs, fallbacks, rules, types)."""
    return bool(
        context.payoffs
        or context.outside_options
        or context.group_payoff_rule
        or context.price_negotiation
        or context.signaling
    )


class Analyzer:
    """
    Orchestrates the full game theory analysis pipeline.

    Pipeline:
    1. Parse scenario -> GameContext
    2. Classify game -> GameType
    3. Solve game -> Equilibrium
    4. Verify solution -> Confirmation
    5. Explain result -> Human-readable text
    """

    def __init__(
        self,
        llm_service: Any,
        solver_factory: Any,
        verifier: Any,
        session_store: Optional[Any] = None,
    ) -> None:
        self.llm = llm_service
        self.solvers = solver_factory
        self.verifier = verifier
        self.session_store = session_store
        self._classifier = GameClassifier()

    async def analyze(self, scenario: str) -> AnalysisResult:
        """
        Run complete analysis pipeline.

        Args:
            scenario: Natural language description.

        Returns:
            AnalysisResult with all components.
        """
        from backend.src.api.reading import drop_invented_zeros

        start_time = time.perf_counter()
        session_id = str(uuid.uuid4())
        result = AnalysisResult(session_id=session_id, success=False)
        step_start = start_time

        # Install per-request warning collector
        collector = WarningCollector()
        token = warning_collector_var.set(collector)

        # Pipeline context carries upstream results to downstream stages
        pipe_ctx = PipelineContext()

        try:
            result.current_step = AnalysisStep.PARSING
            context = await self.llm.parse_scenario(scenario)
            context = await self._audit_payoffs(context)
            drop_invented_zeros(context)
            result.game_context = context
            result.original_game_context = context.model_copy(deep=True)
            elapsed = (time.perf_counter() - step_start) * 1000
            logger.info("[PARSE] completed in %.1fms (players=%d, payoffs=%d)",
                       elapsed, len(context.players), len(context.payoffs))
            pipe_ctx.record_stage("parse", {
                "num_players": len(context.players),
                "num_payoffs": len(context.payoffs),
            }, duration_ms=elapsed)

            result.current_step = AnalysisStep.CLASSIFICATION
            step_start = time.perf_counter()
            cr = self._classify(context)
            game_type = cr.game_type
            confidence = cr.confidence
            reasoning = cr.reasoning

            if confidence < DISAMBIGUATION_THRESHOLD and not _has_quantitative_detail(context):
                # Rules found no known structure and the parse holds no numbers at all:
                # any game type (and answer) would be invented, so ask for detail instead
                result.error_message = (
                    f"{NOT_ENOUGH_DETAIL}: the scenario doesn't say what each choice is worth to "
                    "each side."
                )
                result.total_time_ms = (time.perf_counter() - start_time) * 1000
                warning_collector_var.reset(token)
                return result

            if confidence < DISAMBIGUATION_THRESHOLD:
                alternatives = self._classifier.get_alternative_classifications(
                    context.model_dump() if hasattr(context, "model_dump") else {},
                    top_n=3,
                )
                candidates = [(r.game_type, r.confidence) for r in alternatives]
                # Keyword-only alternatives can omit the rule-based pick; always offer it
                if all(gt != cr.game_type for gt, _ in candidates):
                    candidates.insert(0, (cr.game_type, cr.confidence))
                if ultimatum_cue(context.raw_scenario) is None and len(candidates) > 1:
                    # Without words for a final offer, "ultimatum" would only be a guess
                    candidates = [
                        c for c in candidates if c[0] != GameType.ULTIMATUM_GAME or c[0] == cr.game_type
                    ]
                disamb_start = time.perf_counter()
                game_type, confidence, reasoning = await self.llm.disambiguate_classification(
                    context, candidates
                )
                # The tie-breaker picks between close candidates; its self-rated confidence must
                # not turn that guess into a "High match" on the page
                confidence = min(confidence, TIE_BREAKER_MAX_CONFIDENCE)
                elapsed = (time.perf_counter() - disamb_start) * 1000
                logger.info("[DISAMBIGUATE] completed in %.1fms", elapsed)

            class_elapsed = (time.perf_counter() - step_start) * 1000
            logger.info("[CLASSIFY] completed in %.1fms (type=%s, confidence=%.2f)",
                       class_elapsed, game_type.value, confidence)

            result.classification = GameClassification(
                primary_classification=game_type.value,
                confidence=confidence,
                reasoning=reasoning,
                alternative_classifications=[],
                key_features=getattr(cr, "matched_features", []),
            )
            pipe_ctx.record_stage("classify", {
                "game_type": game_type.value,
                "confidence": confidence,
                "reasoning": reasoning,
            }, duration_ms=class_elapsed)

            if game_type in AUCTION_TYPES:
                keep_only_valuations(context)
                result.original_game_context = context.model_copy(deep=True)

            result.current_step = AnalysisStep.SOLVING
            step_start = time.perf_counter()
            _solve = self.solvers.solve(context, game_type)
            solver_result = (await _solve) if asyncio.iscoroutine(_solve) else _solve
            elapsed = (time.perf_counter() - step_start) * 1000
            solver_name = getattr(solver_result, "solver_name", "unknown")
            logger.info("[SOLVE] completed in %.1fms (solver=%s)", elapsed, solver_name)
            if not solver_result.success:
                result.error_message = solver_result.error_message
                result.total_time_ms = (time.perf_counter() - start_time) * 1000
                return result
            result.solution = solver_result
            if getattr(solver_result, "warnings", None):
                result.warnings = list(result.warnings) + list(solver_result.warnings)
            pipe_ctx.record_stage("solve", {
                "solver_name": getattr(solver_result, "solver_name", "unknown"),
            }, duration_ms=elapsed)

            result.current_step = AnalysisStep.VERIFICATION
            step_start = time.perf_counter()
            verification = self._verify(solver_result, context)
            result.verification = verification
            elapsed = (time.perf_counter() - step_start) * 1000
            vstat = getattr(verification, "status", None)
            vstat_str = vstat.value if hasattr(vstat, "value") else "unknown"
            logger.info("[VERIFY] completed in %.1fms (status=%s)", elapsed, vstat_str)
            pipe_ctx.record_stage("verify", {
                "status": getattr(verification, "status", None).value if hasattr(getattr(verification, "status", None), "value") else "unknown",
                "scope": getattr(verification, "scope", ""),
            }, duration_ms=elapsed)
            if not verification.is_valid:
                result.warnings = list(result.warnings)
                result.warnings.append(f"Verification warning: {verification.reason}")

            result.current_step = AnalysisStep.EXPLANATION
            step_start = time.perf_counter()
            assumptions_data = await self.llm.surface_assumptions(context, solver_result)
            assumptions_list = self._extract_assumptions(context, game_type) + self._format_surfaced_assumptions(assumptions_data)
            explanation = await self.llm.explain_solution(
                context,
                game_type,
                solver_result,
                assumptions_list,
                pipeline_summary=pipe_ctx.summary_for_explanation(),
                visuals=self._visual_titles(game_type, context, solver_result),
            )
            result.explanation = explanation
            result.assumptions = assumptions_data.get("critical_assumptions", [])
            result.adjustable_parameters = assumptions_data.get("adjustable_parameters", [])

            # Fallback: generate deterministic params from game context if LLM returned none
            if not result.adjustable_parameters:
                result.adjustable_parameters = self._generate_fallback_parameters(
                    context, game_type, solver_result
                )

            elapsed = (time.perf_counter() - step_start) * 1000
            logger.info("[EXPLAIN] completed in %.1fms (assumptions=%d, params=%d)",
                       elapsed, len(result.assumptions), len(result.adjustable_parameters))

            result.success = True

        except Exception as e:
            result.error_message = str(e)
            logger.error(
                "Pipeline failed at step %s: %s",
                result.current_step.value,
                e,
                exc_info=True,
            )

        # Drain collected warnings into result
        warning_collector_var.reset(token)
        collected = collector.get_messages()
        if collected:
            result.warnings = list(result.warnings) + collected

        result.total_time_ms = (time.perf_counter() - start_time) * 1000
        logger.info("[TOTAL] analysis pipeline completed in %.1fms (success=%s)",
                   result.total_time_ms, result.success)
        return result

    async def refine(
        self,
        session_id: str,
        parameter_updates: Dict[str, Any],
    ) -> AnalysisResult:
        """
        Re-run analysis with updated parameters.
        Keeps parsed context, re-runs from solving step.
        Always applies parameters against the ORIGINAL game context
        to prevent compound scaling on repeated refinements.
        """
        start_time = time.perf_counter()
        previous = None
        if self.session_store is not None:
            previous = self.session_store.get(session_id)

        if previous is None or previous.game_context is None or previous.classification is None:
            result = AnalysisResult(session_id=session_id, success=False)
            result.error_message = "Session not found or incomplete"
            result.total_time_ms = (time.perf_counter() - start_time) * 1000
            return result

        # Always deep-copy from the ORIGINAL context to prevent compound scaling
        base_context = previous.original_game_context or previous.game_context
        context = base_context.model_copy(deep=True)
        context = self._apply_parameter_updates(context, parameter_updates)

        result = AnalysisResult(session_id=session_id, success=False)
        result.game_context = context
        result.classification = previous.classification
        result.corrected_entries = set(previous.corrected_entries)
        # Preserve original context for future refinements
        result.original_game_context = (
            previous.original_game_context.model_copy(deep=True)
            if previous.original_game_context
            else previous.game_context.model_copy(deep=True)
        )

        try:
            game_type = GameType(previous.classification.primary_classification)

            result.current_step = AnalysisStep.SOLVING
            _solve = self.solvers.solve(context, game_type)
            solver_result = (await _solve) if asyncio.iscoroutine(_solve) else _solve
            if not solver_result.success:
                result.error_message = solver_result.error_message
                result.total_time_ms = (time.perf_counter() - start_time) * 1000
                return result
            result.solution = solver_result
            if getattr(solver_result, "warnings", None):
                result.warnings = list(result.warnings) + list(solver_result.warnings)

            result.current_step = AnalysisStep.VERIFICATION
            verification = self._verify(solver_result, context)
            result.verification = verification
            if not verification.is_valid:
                result.warnings = list(result.warnings)
                result.warnings.append(f"Verification warning: {verification.reason}")

            result.current_step = AnalysisStep.EXPLANATION
            assumptions_data = await self.llm.surface_assumptions(context, solver_result)
            assumptions_list = self._extract_assumptions(context, game_type) + self._format_surfaced_assumptions(assumptions_data)
            result.explanation = await self.llm.explain_solution(
                context,
                game_type,
                solver_result,
                assumptions_list,
                visuals=self._visual_titles(game_type, context, solver_result),
            )
            result.assumptions = assumptions_data.get("critical_assumptions", [])
            result.adjustable_parameters = assumptions_data.get("adjustable_parameters", [])

            if not result.adjustable_parameters:
                result.adjustable_parameters = self._generate_fallback_parameters(
                    context, game_type, solver_result
                )

            result.success = True

        except Exception as e:
            result.error_message = str(e)

        result.total_time_ms = (time.perf_counter() - start_time) * 1000
        return result

    async def correct_reading(self, session_id: str, values: Dict[str, float]) -> AnalysisResult:
        """
        Apply the user's corrections to the numbers read from their scenario, then classify (rules
        only), solve and verify again. No AI call: the explanation and assumptions are kept and
        flagged as describing the numbers before the correction.
        """
        from backend.src.api.reading import changed_entries, shows_costs
        from backend.src.llm.service import _set_audited_value

        start_time = time.perf_counter()
        previous = self.session_store.get(session_id) if self.session_store is not None else None
        if previous is None or previous.game_context is None or previous.classification is None:
            result = AnalysisResult(session_id=session_id, success=False)
            result.error_message = "Session not found or incomplete"
            return result

        context = previous.game_context.model_copy(deep=True)
        previous_type = previous.classification.primary_classification
        if shows_costs(context, previous_type):
            # The page shows costs as plain amounts; the solver reads them as losses
            values = {eid: -abs(v) if re.fullmatch(r"[PC][0-9-]+", eid) else v for eid, v in values.items()}
        if payoff_source(context) == "table" and any(re.fullmatch(r"P\d+", eid) for eid in values):
            context.group_payoff_rule = None  # it states the numbers from before the correction
        unknown = [eid for eid, value in values.items() if not _set_audited_value(context, eid, float(value))]
        if unknown:
            result = AnalysisResult(session_id=session_id, success=False)
            result.error_message = f"Unknown reading entries: {', '.join(sorted(unknown)[:5])}"
            return result

        result = AnalysisResult(session_id=session_id, success=False)
        result.game_context = context
        result.original_game_context = context.model_copy(deep=True)  # sliders start from the corrected numbers
        result.explanation = previous.explanation
        result.assumptions = previous.assumptions
        result.adjustable_parameters = previous.adjustable_parameters
        result.reading_edited = True
        result.corrected_entries = previous.corrected_entries | changed_entries(previous.original_game_context, context)
        result.explanation_stale = True

        cr = self._classify(context)
        is_auction = previous_type in {t.value for t in AUCTION_TYPES}
        if cr.confidence >= DISAMBIGUATION_THRESHOLD and not is_auction:  # a new value changes no auction rule
            result.classification = GameClassification(
                primary_classification=cr.game_type.value,
                confidence=cr.confidence,
                reasoning=cr.reasoning,
                alternative_classifications=[],
                key_features=getattr(cr, "matched_features", []),
            )
            if cr.game_type.value != previous_type:
                name = cr.game_type.value.replace("_", " ")
                result.warnings.append(
                    f"With your corrected numbers this is a {name}{'' if name.endswith('game') else ' game'} "
                    f"(it was read as {previous_type.replace('_', ' ')})."
                )
        else:
            result.classification = previous.classification
        game_type = GameType(result.classification.primary_classification)

        collector = WarningCollector()  # solver notes (e.g. filled cells) reach the user as in analyze()
        token = warning_collector_var.set(collector)
        try:
            result.current_step = AnalysisStep.SOLVING
            # Exact solver only: a correction must never trigger the AI fallback (or its cost)
            from backend.src.solvers.base import SolverMetadata
            from backend.src.solvers.validation_rules import is_valid_result

            exact = getattr(self.solvers, "_deterministic", self.solvers)
            _solve = exact.solve(context, game_type)
            solver_result = (await _solve) if asyncio.iscoroutine(_solve) else _solve
            if not is_valid_result(solver_result, game_type):
                result.error_message = (
                    f"{CORRECTION_NOT_SOLVABLE}: {solver_result.error_message or 'the corrected numbers are incomplete'}"
                )
                return result
            solver_result.metadata = SolverMetadata(solver_type="deterministic", verified=True, confidence=1.0)
            result.solution = solver_result
            if getattr(solver_result, "warnings", None):
                result.warnings = list(result.warnings) + list(solver_result.warnings)
            result.current_step = AnalysisStep.VERIFICATION
            result.verification = self._verify(solver_result, context)
            if not result.verification.is_valid:
                result.warnings.append(f"Verification warning: {result.verification.reason}")
            result.success = True
        except Exception as e:
            result.error_message = str(e)
        finally:
            warning_collector_var.reset(token)
        result.warnings = list(result.warnings) + collector.get_messages()
        result.total_time_ms = (time.perf_counter() - start_time) * 1000
        return result

    async def _audit_payoffs(self, context: GameContext) -> GameContext:
        """
        Optional second check of the parsed numbers against the scenario text (see
        LLMService.audit_payoffs), set by WRAITH_PAYOFF_AUDIT:
          off  (default) - not run. Measured on 62 live scenarios, the same model checking
                 its own parse changed correct numbers about as often as wrong ones
                 (sign flips, swapped players, $k units), so it must not run silently.
          warn - possible mismatches are listed as warnings; no number is changed.
          fix  - grounded corrections are applied (experimental).
        Never allowed to fail the analysis.
        """
        mode = os.getenv("WRAITH_PAYOFF_AUDIT", "off").strip().lower()
        audit = getattr(type(self.llm), "audit_payoffs", None)
        if audit is None or mode not in ("warn", "fix"):
            return context
        start = time.perf_counter()
        try:
            checked = await self.llm.audit_payoffs(context, apply=(mode == "fix"))
        except Exception as e:  # the parse is still usable without the check
            logger.warning("[AUDIT] payoff check skipped: %s", e)
            return context
        if not isinstance(checked, GameContext):
            return context
        logger.info(
            "[AUDIT] completed in %.1fms (%d correction(s))",
            (time.perf_counter() - start) * 1000, len(checked.parse_corrections),
        )
        return checked

    def _visual_titles(self, game_type: GameType, context: GameContext, solver_result: SolverResult) -> List[str]:
        """Titles of the charts the page will show, so the explanation refers to no others."""
        from backend.src.api.visualization_builder import build_visualizations

        try:
            return [
                v.title or v.type for v in build_visualizations(game_type.value, context, solver_result)
                if v.type != "none"
            ]
        except Exception as e:  # the explanation is still useful without them
            logger.warning("[EXPLAIN] chart titles skipped: %s", e)
            return []

    def _classify(self, context: GameContext) -> Any:
        """Run rule-based classification. Returns ClassificationResult from GameClassifier."""
        ctx_dict = context.model_dump() if hasattr(context, "model_dump") else {}
        return self._classifier.classify(ctx_dict)

    def _verify(
        self,
        solver_result: SolverResult,
        context: GameContext,
    ) -> VerificationResult:
        """Verify the solution."""
        if solver_result.equilibrium:
            return self.verifier.verify_equilibrium(solver_result.equilibrium, context)
        if solver_result.bargaining_solution:
            return self.verifier.verify_bargaining(solver_result.bargaining_solution)
        return VerificationResult(
            is_valid=True,
            reason="No equilibrium or bargaining solution to verify.",
            status=VerificationStatus.SKIPPED,
            scope="no_solution",
        )

    def _apply_parameter_updates(
        self, context: GameContext, parameter_updates: Dict[str, Any]
    ) -> GameContext:
        """
        Apply What-If parameter adjustments to the game context.

        Handles these parameter types:
        - Direct GameContext fields (e.g. ``confidence``)
        - ``payoff_scale``: multiplies all payoff values
        - ``discount_factor``: stored on context if field exists
        - ``outside_options.{player}``: updates a single player's BATNA
        - ``outside_options`` (dict): replaces entire outside_options
        - Unknown keys: logged and skipped
        """
        applied: List[str] = []

        for key, value in parameter_updates.items():
            # 1. Direct GameContext field match
            if hasattr(context, key) and key not in ("payoffs", "players", "actions"):
                setattr(context, key, value)
                applied.append(key)
                continue

            # 2. Payoff scaling — multiply all payoff values by this factor
            if key == "payoff_scale" and isinstance(value, (int, float)):
                scale = float(value)
                if scale > 0 and context.payoffs:
                    context.payoffs = [
                        Payoff(
                            player=p.player,
                            outcome=p.outcome,
                            value=p.value * scale,
                            unit=p.unit,
                        )
                        for p in context.payoffs
                    ]
                    applied.append(key)
                continue

            # 3. Dotted outside_options key: "outside_options.player_1"
            if key.startswith("outside_options."):
                player_id = key.split(".", 1)[1]
                if context.outside_options is None:
                    context.outside_options = {}
                context.outside_options[player_id] = float(value)
                applied.append(key)
                continue

            # 4. Full outside_options dict replacement
            if key == "outside_options" and isinstance(value, dict):
                context.outside_options = {
                    k: float(v) for k, v in value.items()
                    if isinstance(v, (int, float))
                }
                applied.append(key)
                continue

            # 5. risk_tolerance / other non-context params — skip (no solver effect yet)
            logger.debug(
                "[REFINE] parameter '%s' not mapped to game context; skipped", key
            )

        if applied:
            logger.info("[REFINE] applied %d parameter(s): %s", len(applied), applied)

        return context

    @staticmethod
    def _outside_option_label(context: GameContext, player_id: str, game_type: GameType) -> str:
        """An outside option in plain words: a bidder's value in an auction, else a fallback."""
        name = next((p.label or p.id for p in context.players if p.id == player_id), player_id)
        if outside_option_is_value(context, player_id, game_type):
            return f"What winning is worth to {subject(name)}"
        return f"What {subject(name)} {verb_for(name, 'gets')} with no deal"

    def _extract_assumptions(self, context: GameContext, game_type: GameType) -> List[str]:
        """Extract assumptions made during analysis."""
        assumptions: List[str] = []
        if getattr(context, "ambiguities", None):
            assumptions.extend([f"Ambiguity resolved: {a}" for a in context.ambiguities])
        if getattr(context, "payoffs", None) and not context.payoffs:
            assumptions.append("Payoffs estimated based on game type")
        if getattr(context, "outside_options", None) and context.outside_options:
            for player, batna in context.outside_options.items():
                assumptions.append(f"{self._outside_option_label(context, player, game_type)}: {batna}")
        return assumptions

    def _format_surfaced_assumptions(self, assumptions_data: Dict[str, Any]) -> List[str]:
        """Format LLM-surfaced assumptions for inclusion in the explanation prompt."""
        lines: List[str] = []
        for item in assumptions_data.get("critical_assumptions", []):
            if isinstance(item, dict):
                parts = [item.get("assumption", ""), item.get("impact", ""), item.get("if_wrong", "")]
                lines.append("Critical: " + " | ".join(p for p in parts if p))
        for item in assumptions_data.get("adjustable_parameters", []):
            if isinstance(item, dict):
                parts = [
                    item.get("parameter", ""),
                    str(item.get("current_value", "")),
                    item.get("sensitivity", ""),
                ]
                lines.append("Parameter: " + " | ".join(p for p in parts if p))
        return lines

    def _generate_fallback_parameters(
        self,
        context: GameContext,
        game_type: GameType,
        solver_result: SolverResult,
    ) -> List[Dict[str, Any]]:
        """
        Generate deterministic adjustable parameters from the game's structural data
        when the LLM doesn't surface any. This ensures the What-if Explorer is always functional.
        """
        params: List[Dict[str, Any]] = []

        # 1. Payoff scaling — if we have payoffs, allow scaling them
        payoff_list = getattr(context, "payoffs", None) or []
        if payoff_list:
            all_values = []
            for p in payoff_list:
                if isinstance(p, Payoff):
                    all_values.append(p.value)
                elif isinstance(p, dict):
                    # Legacy dict format
                    val = p.get("value")
                    if isinstance(val, (int, float)):
                        all_values.append(val)
                elif isinstance(p, (int, float)):
                    all_values.append(p)
            if all_values:
                max_val = max(abs(x) for x in all_values if isinstance(x, (int, float))) or 1
                params.append({
                    "parameter": "payoff_scale",
                    "current_value": 1.0,
                    "reasonable_range": {
                        "min": 0.1,
                        "max": round(max(3.0, 10.0 / max_val), 1),
                        "step": 0.1,
                    },
                    "label": "Payoff Scale Factor",
                })

        # 2. Discount factor for repeated/sequential/bargaining games
        _DISCOUNT_TYPES = {
            GameType.REPEATED_PRISONERS_DILEMMA,
            GameType.GRIM_TRIGGER,
            GameType.TIT_FOR_TAT,
            GameType.FORGIVING_TIT_FOR_TAT,
            GameType.STACKELBERG,
            GameType.CENTIPEDE,
            GameType.ENTRY_DETERRENCE,
            GameType.TRUST_GAME,
            GameType.NASH_BARGAINING,
            GameType.ULTIMATUM_GAME,
            GameType.ALTERNATING_OFFERS,
            GameType.DIVIDE_DOLLAR,
            GameType.KALAI_SMORODINSKY,
        }
        if game_type in _DISCOUNT_TYPES:
            current_discount = getattr(context, "discount_factor", 0.9)
            if current_discount is None:
                current_discount = 0.9
            params.append({
                "parameter": "discount_factor",
                "current_value": float(current_discount),
                "reasonable_range": {"min": 0.1, "max": 1.0, "step": 0.05},
                "label": "Discount Factor",
            })

        # 3. Outside option / BATNA for bargaining
        outside_opts = getattr(context, "outside_options", None) or {}
        if outside_opts:
            for player, batna in outside_opts.items():
                if isinstance(batna, (int, float)):
                    params.append({
                        "parameter": f"outside_options.{player}",
                        "current_value": float(batna),
                        "reasonable_range": {
                            "min": 0.0,
                            "max": round(float(batna) * 3, 1) if batna > 0 else 10.0,
                            "step": 0.5,
                        },
                        "label": self._outside_option_label(context, player, game_type),
                    })

        # 4. Risk tolerance (universal fallback for any game type)
        if len(params) == 0:
            params.append({
                "parameter": "risk_tolerance",
                "current_value": 0.5,
                "reasonable_range": {"min": 0.0, "max": 1.0, "step": 0.05},
                "label": "Risk Tolerance",
            })

        if params:
            logger.info("[FALLBACK_PARAMS] generated %d deterministic parameters", len(params))

        return params
