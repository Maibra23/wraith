"""
Analytics Logger for Wraith pipeline.

Provides high-level logging interface for pipeline stages and outcomes.
"""

import hashlib
import hmac
import logging
import os
import time
import traceback
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, AsyncGenerator

from .client import SupabaseAnalyticsClient, get_analytics_client
from .models import (
    AnalysisExecution,
    ErrorEvent,
    ErrorKind,
    ExecutionKind,
    PipelineTimings,
    RefinementRecord,
    VerificationStatus,
)

logger = logging.getLogger(__name__)


@dataclass
class PipelineStageTimer:
    """Context manager for timing pipeline stages."""
    stage_name: str
    start_time: float = field(default_factory=time.perf_counter)
    end_time: Optional[float] = None
    duration_ms: Optional[int] = None

    def stop(self) -> int:
        """Stop the timer and return duration in milliseconds."""
        self.end_time = time.perf_counter()
        self.duration_ms = int((self.end_time - self.start_time) * 1000)
        return self.duration_ms


class AnalyticsLogger:
    """
    High-level analytics logger for the Wraith pipeline.

    Tracks pipeline execution, timings, and errors.
    """

    def __init__(self, client: Optional[SupabaseAnalyticsClient] = None):
        """
        Initialize the analytics logger.

        Args:
            client: Optional Supabase client (uses singleton if not provided)
        """
        self._client = client or get_analytics_client()
        self._hmac_key = os.environ.get("ANALYTICS_HMAC_KEY", "").encode()
        self._enabled = os.environ.get("ANALYTICS_ENABLED", "false").lower() == "true"

    @property
    def enabled(self) -> bool:
        """Check if analytics logging is enabled."""
        return self._enabled and self._client.enabled

    def compute_scenario_hmac(self, scenario: str) -> str:
        """
        Compute HMAC-SHA256 of scenario text for fingerprinting.

        Uses server-side HMAC key for privacy (not plain SHA-256).
        """
        if not self._hmac_key:
            # Fallback to a derived key if not configured
            self._hmac_key = b"wraith-default-hmac-key"

        return hmac.new(
            self._hmac_key,
            scenario.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()[:32]  # Truncate for storage efficiency

    @asynccontextmanager
    async def track_execution(
        self,
        analysis_id: str,
        user_id: str,
        client_session_id: str,
        execution_kind: ExecutionKind = ExecutionKind.ANALYZE,
        iteration: int = 0,
        request_id: Optional[str] = None,
        api_route: Optional[str] = None,
        scenario: Optional[str] = None,
        parameter_updates: Optional[Dict[str, Any]] = None,
    ) -> AsyncGenerator["ExecutionTracker", None]:
        """
        Context manager for tracking a full pipeline execution.

        Usage:
            async with logger.track_execution(...) as tracker:
                # Run pipeline stages
                tracker.record_parse(num_players=2, num_payoffs=4)
                # etc.
        """
        tracker = ExecutionTracker(
            logger=self,
            analysis_id=analysis_id,
            user_id=user_id,
            client_session_id=client_session_id,
            execution_kind=execution_kind,
            iteration=iteration,
            request_id=request_id,
            api_route=api_route,
            scenario=scenario,
            parameter_updates=parameter_updates or {},
        )

        try:
            # Ensure analysis session exists
            if self.enabled:
                await self._client.create_analysis_session(
                    analysis_id=analysis_id,
                    client_session_id=client_session_id,
                    user_id=user_id,
                )

            yield tracker

            # Mark as successful if no exception
            tracker.mark_success()
        except Exception as e:
            # Record error
            tracker.mark_failure(e)
            raise
        finally:
            # Always record the execution
            await tracker.finalize()

    async def log_error(
        self,
        error: Exception,
        user_id: Optional[str] = None,
        client_session_id: Optional[str] = None,
        analysis_id: Optional[str] = None,
        request_id: Optional[str] = None,
        pipeline_stage: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Log an error event."""
        if not self.enabled:
            return

        # Determine error kind
        error_kind = self._classify_error(error)

        error_event = ErrorEvent(
            user_id=user_id,
            client_session_id=client_session_id,
            analysis_id=analysis_id,
            request_id=request_id,
            pipeline_stage=pipeline_stage,
            error_kind=error_kind,
            error_message=str(error)[:500],  # Truncate for safety
            stack_trace=traceback.format_exc()[:2000],  # Truncate
            context=context or {},
        )

        await self._client.record_error(error_event.to_dict())

    def _classify_error(self, error: Exception) -> ErrorKind:
        """Classify an exception into an error kind."""
        error_type = type(error).__name__.lower()
        error_msg = str(error).lower()

        if "validation" in error_type or "validation" in error_msg:
            return ErrorKind.VALIDATION_ERROR
        elif "llm" in error_type or "model" in error_msg or "inference" in error_msg:
            return ErrorKind.LLM_ERROR
        elif "solver" in error_type or "equilibrium" in error_msg:
            return ErrorKind.SOLVER_ERROR
        else:
            return ErrorKind.INTERNAL_ERROR


class ExecutionTracker:
    """
    Tracks a single pipeline execution with stage timings.
    """

    def __init__(
        self,
        logger: AnalyticsLogger,
        analysis_id: str,
        user_id: str,
        client_session_id: str,
        execution_kind: ExecutionKind,
        iteration: int,
        request_id: Optional[str],
        api_route: Optional[str],
        scenario: Optional[str],
        parameter_updates: Dict[str, Any],
    ):
        self._logger = logger
        self._start_time = time.perf_counter()
        self._timings = PipelineTimings()
        self._current_stage: Optional[PipelineStageTimer] = None

        # Build execution record
        self._execution = AnalysisExecution(
            analysis_id=analysis_id,
            iteration=iteration,
            execution_kind=execution_kind,
            client_session_id=client_session_id,
            user_id=user_id,
            request_id=request_id,
            api_route=api_route,
            parameter_updates=parameter_updates,
            timings=self._timings,
        )

        # Set scenario fingerprint
        if scenario:
            self._execution.scenario_hmac = logger.compute_scenario_hmac(scenario)
            self._execution.scenario_length = len(scenario)

    def start_stage(self, stage_name: str) -> PipelineStageTimer:
        """Start timing a pipeline stage."""
        self._current_stage = PipelineStageTimer(stage_name=stage_name)
        return self._current_stage

    def end_stage(self, stage_name: str) -> int:
        """End timing a pipeline stage and return duration."""
        if self._current_stage and self._current_stage.stage_name == stage_name:
            duration = self._current_stage.stop()

            # Update timings
            if stage_name == "parse":
                self._timings.parse_duration_ms = duration
            elif stage_name == "disambiguate":
                self._timings.disambiguate_duration_ms = duration
            elif stage_name == "classify":
                self._timings.classify_duration_ms = duration
            elif stage_name == "solve":
                self._timings.solve_duration_ms = duration
            elif stage_name == "verify":
                self._timings.verify_duration_ms = duration
            elif stage_name == "explain":
                self._timings.explain_duration_ms = duration

            self._current_stage = None
            return duration
        return 0

    def record_parse(
        self,
        num_players: int,
        num_payoffs: int,
        duration_ms: Optional[int] = None,
    ) -> None:
        """Record parse stage results."""
        self._execution.num_players = num_players
        self._execution.num_payoffs = num_payoffs
        if duration_ms:
            self._timings.parse_duration_ms = duration_ms

    def record_classify(
        self,
        game_type: str,
        confidence: float,
        used_llm_disambiguation: bool = False,
        duration_ms: Optional[int] = None,
    ) -> None:
        """Record classification stage results."""
        self._execution.game_type = game_type
        self._execution.classification_confidence = confidence
        self._execution.used_llm_disambiguation = used_llm_disambiguation
        if duration_ms:
            self._timings.classify_duration_ms = duration_ms

    def record_solve(
        self,
        solver_name: str,
        duration_ms: Optional[int] = None,
    ) -> None:
        """Record solve stage results."""
        self._execution.solver_name = solver_name
        if duration_ms:
            self._timings.solve_duration_ms = duration_ms

    def record_verify(
        self,
        status: str,
        scope: Optional[str] = None,
        is_valid: Optional[bool] = None,
        duration_ms: Optional[int] = None,
    ) -> None:
        """Record verification stage results."""
        self._execution.verification_was_checked = True
        self._execution.verification_is_valid = is_valid
        self._execution.verification_scope = scope

        # Map status string to enum
        status_map = {
            "verified": VerificationStatus.VERIFIED,
            "partial": VerificationStatus.PARTIAL,
            "failed": VerificationStatus.FAILED,
            "skipped": VerificationStatus.SKIPPED,
        }
        self._execution.verification_status = status_map.get(status.lower())

        if duration_ms:
            self._timings.verify_duration_ms = duration_ms

    def record_explain(self, duration_ms: Optional[int] = None) -> None:
        """Record explanation stage."""
        if duration_ms:
            self._timings.explain_duration_ms = duration_ms

    def record_warnings(self, warnings: List[str]) -> None:
        """Record warnings from the pipeline."""
        self._execution.warning_count = len(warnings)
        # Extract warning types (simplified categorization)
        warning_types = set()
        for w in warnings:
            w_lower = w.lower()
            if "payoff" in w_lower:
                warning_types.add("payoff")
            elif "player" in w_lower:
                warning_types.add("player")
            elif "strategy" in w_lower:
                warning_types.add("strategy")
            elif "parse" in w_lower:
                warning_types.add("parse")
            else:
                warning_types.add("other")
        self._execution.warning_types = list(warning_types)

    def record_model(self, model_name: str) -> None:
        """Record the model used for inference."""
        self._execution.model_used = model_name

    def mark_success(self) -> None:
        """Mark the execution as successful."""
        self._execution.success = True
        self._execution.error_kind = None
        self._execution.error_code = None

    def mark_failure(self, error: Exception) -> None:
        """Mark the execution as failed."""
        self._execution.success = False
        self._execution.error_kind = self._logger._classify_error(error)
        self._execution.error_code = type(error).__name__

    async def finalize(self) -> None:
        """Finalize and record the execution."""
        # Calculate total duration
        total_duration = time.perf_counter() - self._start_time
        self._timings.total_duration_ms = int(total_duration * 1000)

        # Record to database
        if self._logger.enabled:
            await self._logger._client.record_execution(self._execution.to_dict())


# Singleton instance
_analytics_logger: Optional[AnalyticsLogger] = None


def get_analytics_logger() -> AnalyticsLogger:
    """Get or create the singleton analytics logger."""
    global _analytics_logger

    if _analytics_logger is None:
        _analytics_logger = AnalyticsLogger()

    return _analytics_logger
