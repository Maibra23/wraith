"""
Data models for E2E diagnostic testing.
"""

from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum
from datetime import datetime


class Priority(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Severity(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class AuditDimension:
    """Score for a single audit dimension."""
    name: str
    score: int  # 1-5
    issues: list[str] = field(default_factory=list)
    improvement: str = ""


@dataclass
class MissingElement:
    """Element missing from context extraction."""
    element: str
    importance: Severity
    impact: str


@dataclass
class MisunderstoodElement:
    """Element that was incorrectly extracted."""
    element: str
    extracted: str
    actual: str


@dataclass
class ExtractionIssue:
    """Issue with payoff extraction."""
    issue: str
    severity: Severity
    fix: str


@dataclass
class Recommendation:
    """Improvement recommendation."""
    component: str
    issue: str
    suggestion: str
    effort: Severity
    impact: Severity


@dataclass
class InputQualityAudit:
    """Results of input quality audit."""
    overall_score: int  # 1-50
    dimensions: list[AuditDimension] = field(default_factory=list)
    critical_issues: list[str] = field(default_factory=list)
    rewritten_input: str = ""

    @property
    def average_dimension_score(self) -> float:
        if not self.dimensions:
            return 0
        return sum(d.score for d in self.dimensions) / len(self.dimensions)


@dataclass
class ClassificationSignals:
    """Signals found during classification audit."""
    supporting: list[str] = field(default_factory=list)
    contradicting: list[str] = field(default_factory=list)
    conflicting: list[str] = field(default_factory=list)


@dataclass
class ClassificationAudit:
    """Results of classification accuracy audit."""
    is_correct: bool
    classified_type: str
    expected_type: str
    confidence: float
    suggested_confidence: float
    signals: ClassificationSignals = field(default_factory=ClassificationSignals)
    missed_rules: list[str] = field(default_factory=list)
    explanation: str = ""


@dataclass
class ContextSufficiency:
    """Whether context is sufficient for each stage."""
    for_classification: bool = False
    for_solving: bool = False
    for_explanation: bool = False


@dataclass
class ContextAudit:
    """Results of context understanding audit."""
    extraction_accuracy: int  # 0-100
    missing_elements: list[MissingElement] = field(default_factory=list)
    misunderstood_elements: list[MisunderstoodElement] = field(default_factory=list)
    sufficiency: ContextSufficiency = field(default_factory=ContextSufficiency)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class StructureAnalysis:
    """Analysis of payoff structure."""
    game_type_implied: str = ""
    matches_classification: bool = False
    relationship_pattern: str = ""  # e.g., "T>R>P>S"


@dataclass
class IncentiveAlignment:
    """Analysis of player incentives."""
    player1_wants: str = ""
    player2_wants: str = ""
    conflict_type: str = ""  # zero-sum, cooperative, mixed


@dataclass
class PayoffAudit:
    """Results of payoff/incentive audit."""
    accuracy: int  # 0-100
    extraction_issues: list[ExtractionIssue] = field(default_factory=list)
    structure_analysis: StructureAnalysis = field(default_factory=StructureAnalysis)
    incentive_alignment: IncentiveAlignment = field(default_factory=IncentiveAlignment)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class SolutionAudit:
    """Results of solution quality audit."""
    correctness: int = 0  # 0-100
    completeness: int = 0  # 0-100
    actionability: int = 0  # 0-100
    issues: list[str] = field(default_factory=list)

    @property
    def overall_score(self) -> float:
        return (self.correctness + self.completeness + self.actionability) / 3


@dataclass
class ExplanationAudit:
    """Results of explanation clarity audit."""
    clarity: int = 0  # 0-100
    accuracy: int = 0  # 0-100
    completeness: int = 0  # 0-100
    issues: list[str] = field(default_factory=list)

    @property
    def overall_score(self) -> float:
        return (self.clarity + self.accuracy + self.completeness) / 3


@dataclass
class ScenarioAuditResult:
    """Complete audit results for a single scenario."""
    scenario_id: str
    scenario_name: str
    timestamp: datetime = field(default_factory=datetime.now)

    # Individual audits
    input_quality_audit: Optional[InputQualityAudit] = None
    classification_audit: Optional[ClassificationAudit] = None
    context_audit: Optional[ContextAudit] = None
    payoff_audit: Optional[PayoffAudit] = None
    solution_audit: Optional[SolutionAudit] = None
    explanation_audit: Optional[ExplanationAudit] = None

    # Aggregated results
    overall_score: float = 0.0
    priority: Priority = Priority.MEDIUM
    recommendations: list[Recommendation] = field(default_factory=list)

    # Raw data for debugging
    raw_system_output: Optional[dict] = None
    raw_llm_responses: dict = field(default_factory=dict)

    def calculate_overall_score(self) -> float:
        """Calculate weighted average of all audit scores."""
        scores = []
        weights = []

        if self.input_quality_audit:
            scores.append(self.input_quality_audit.overall_score * 2)  # Scale 1-50 to 2-100
            weights.append(0.15)

        if self.classification_audit:
            scores.append(100 if self.classification_audit.is_correct else 0)
            weights.append(0.25)

        if self.context_audit:
            scores.append(self.context_audit.extraction_accuracy)
            weights.append(0.15)

        if self.payoff_audit:
            scores.append(self.payoff_audit.accuracy)
            weights.append(0.20)

        if self.solution_audit:
            scores.append(self.solution_audit.overall_score)
            weights.append(0.15)

        if self.explanation_audit:
            scores.append(self.explanation_audit.overall_score)
            weights.append(0.10)

        if not scores:
            return 0.0

        total_weight = sum(weights)
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        self.overall_score = weighted_sum / total_weight if total_weight > 0 else 0
        return self.overall_score

    def determine_priority(self) -> Priority:
        """Determine priority based on audit results."""
        score = self.calculate_overall_score()

        # Check for critical failures
        if self.classification_audit and not self.classification_audit.is_correct:
            self.priority = Priority.CRITICAL
        elif score < 50:
            self.priority = Priority.CRITICAL
        elif score < 70:
            self.priority = Priority.HIGH
        elif score < 85:
            self.priority = Priority.MEDIUM
        else:
            self.priority = Priority.LOW

        return self.priority

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "scenario_id": self.scenario_id,
            "scenario_name": self.scenario_name,
            "timestamp": self.timestamp.isoformat(),
            "overall_score": self.overall_score,
            "priority": self.priority.value,
            "input_quality": {
                "score": self.input_quality_audit.overall_score if self.input_quality_audit else None,
                "critical_issues": self.input_quality_audit.critical_issues if self.input_quality_audit else [],
            },
            "classification": {
                "correct": self.classification_audit.is_correct if self.classification_audit else None,
                "classified_as": self.classification_audit.classified_type if self.classification_audit else None,
                "expected": self.classification_audit.expected_type if self.classification_audit else None,
            },
            "context": {
                "accuracy": self.context_audit.extraction_accuracy if self.context_audit else None,
            },
            "payoff": {
                "accuracy": self.payoff_audit.accuracy if self.payoff_audit else None,
            },
            "solution": {
                "score": self.solution_audit.overall_score if self.solution_audit else None,
            },
            "explanation": {
                "score": self.explanation_audit.overall_score if self.explanation_audit else None,
            },
            "recommendations": [
                {"component": r.component, "suggestion": r.suggestion}
                for r in self.recommendations[:5]  # Top 5
            ],
        }


@dataclass
class StressTestResult:
    """Result of a single stress test."""
    test_name: str
    test_category: str  # ambiguity, edge_case, malformed, boundary
    input_description: str

    # Outcome
    outcome: str  # PASS, GRACEFUL_FAIL, SILENT_FAIL, CRASH, TIMEOUT

    # Details
    error_message: Optional[str] = None
    response_time_ms: Optional[int] = None
    system_output: Optional[dict] = None

    # Analysis
    issues_found: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class AggregatedReport:
    """Aggregated report across all scenarios."""
    total_scenarios: int
    timestamp: datetime = field(default_factory=datetime.now)

    # Score distributions
    average_overall_score: float = 0.0
    classification_accuracy: float = 0.0
    input_quality_average: float = 0.0
    context_accuracy_average: float = 0.0
    payoff_accuracy_average: float = 0.0
    solution_quality_average: float = 0.0
    explanation_clarity_average: float = 0.0

    # Issue counts
    critical_issues: int = 0
    high_priority_issues: int = 0
    medium_priority_issues: int = 0
    low_priority_issues: int = 0

    # Confusion matrix (which types are confused)
    confusion_matrix: dict[str, dict[str, int]] = field(default_factory=dict)

    # Top issues
    top_issues: list[dict[str, Any]] = field(default_factory=list)

    # Component scores
    component_scores: dict[str, float] = field(default_factory=dict)

    # Improvement roadmap
    improvement_roadmap: list[dict[str, Any]] = field(default_factory=list)

    # Individual results
    scenario_results: list[ScenarioAuditResult] = field(default_factory=list)
    stress_test_results: list[StressTestResult] = field(default_factory=list)
