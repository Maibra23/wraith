"""
Analytics data models for Wraith backend.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional
from enum import Enum


class ExecutionKind(str, Enum):
    ANALYZE = "analyze"
    REFINE = "refine"


class ErrorKind(str, Enum):
    VALIDATION_ERROR = "validation_error"
    LLM_ERROR = "llm_error"
    SOLVER_ERROR = "solver_error"
    INTERNAL_ERROR = "internal_error"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class PipelineTimings:
    """Timing measurements for each pipeline stage."""
    parse_duration_ms: Optional[int] = None
    disambiguate_duration_ms: Optional[int] = None
    classify_duration_ms: Optional[int] = None
    solve_duration_ms: Optional[int] = None
    verify_duration_ms: Optional[int] = None
    explain_duration_ms: Optional[int] = None
    total_duration_ms: Optional[int] = None

    def to_dict(self) -> Dict[str, Optional[int]]:
        return {
            "parse_duration_ms": self.parse_duration_ms,
            "disambiguate_duration_ms": self.disambiguate_duration_ms,
            "classify_duration_ms": self.classify_duration_ms,
            "solve_duration_ms": self.solve_duration_ms,
            "verify_duration_ms": self.verify_duration_ms,
            "explain_duration_ms": self.explain_duration_ms,
            "total_duration_ms": self.total_duration_ms,
        }


@dataclass
class AnalysisExecution:
    """Data model for an analysis execution record."""
    analysis_id: str
    iteration: int
    execution_kind: ExecutionKind
    client_session_id: str
    user_id: str

    # Optional correlation
    request_id: Optional[str] = None
    api_route: Optional[str] = None

    # Scenario fingerprinting
    scenario_hmac: Optional[str] = None
    scenario_length: Optional[int] = None

    # Refine parameters
    parameter_updates: Dict[str, Any] = field(default_factory=dict)

    # Timings
    timings: PipelineTimings = field(default_factory=PipelineTimings)

    # Parse/classify outputs
    num_players: Optional[int] = None
    num_payoffs: Optional[int] = None
    game_type: Optional[str] = None
    classification_confidence: Optional[float] = None
    used_llm_disambiguation: bool = False

    # Solver/verification
    solver_name: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None
    verification_scope: Optional[str] = None
    verification_was_checked: bool = False
    verification_is_valid: Optional[bool] = None

    # Model + quality signals
    model_used: Optional[str] = None
    warning_count: int = 0
    warning_types: List[str] = field(default_factory=list)

    # Outcome
    success: bool = True
    error_kind: Optional[ErrorKind] = None
    error_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database insertion."""
        return {
            "analysis_id": self.analysis_id,
            "iteration": self.iteration,
            "execution_kind": self.execution_kind.value,
            "client_session_id": self.client_session_id,
            "user_id": self.user_id,
            "request_id": self.request_id,
            "api_route": self.api_route,
            "scenario_hmac": self.scenario_hmac,
            "scenario_length": self.scenario_length,
            "parameter_updates": self.parameter_updates,
            **self.timings.to_dict(),
            "num_players": self.num_players,
            "num_payoffs": self.num_payoffs,
            "game_type": self.game_type,
            "classification_confidence": self.classification_confidence,
            "used_llm_disambiguation": self.used_llm_disambiguation,
            "solver_name": self.solver_name,
            "verification_status": self.verification_status.value if self.verification_status else None,
            "verification_scope": self.verification_scope,
            "verification_was_checked": self.verification_was_checked,
            "verification_is_valid": self.verification_is_valid,
            "model_used": self.model_used,
            "warning_count": self.warning_count,
            "warning_types": self.warning_types,
            "success": self.success,
            "error_kind": self.error_kind.value if self.error_kind else None,
            "error_code": self.error_code,
        }


@dataclass
class ErrorEvent:
    """Data model for error event logging."""
    user_id: Optional[str] = None
    client_session_id: Optional[str] = None
    analysis_id: Optional[str] = None
    request_id: Optional[str] = None
    pipeline_stage: Optional[str] = None
    error_kind: Optional[ErrorKind] = None
    error_message: Optional[str] = None
    stack_trace: Optional[str] = None
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for database insertion."""
        return {
            "user_id": self.user_id,
            "client_session_id": self.client_session_id,
            "analysis_id": self.analysis_id,
            "request_id": self.request_id,
            "pipeline_stage": self.pipeline_stage,
            "error_kind": self.error_kind.value if self.error_kind else None,
            "error_message": self.error_message,
            "stack_trace": self.stack_trace,
            "context": self.context,
        }


@dataclass
class RefinementRecord:
    """Data model for refinement tracking."""
    analysis_id: str
    execution_id: Optional[str]
    user_id: str
    client_session_id: str
    refinement_number: int
    parameters_changed: Dict[str, Any]
    duration_ms: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "analysis_id": self.analysis_id,
            "execution_id": self.execution_id,
            "user_id": self.user_id,
            "client_session_id": self.client_session_id,
            "refinement_number": self.refinement_number,
            "parameters_changed": self.parameters_changed,
            "duration_ms": self.duration_ms,
        }
