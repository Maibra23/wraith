"""
Response models for API endpoints.

These models define the contract for outgoing API responses.
All responses are serialized to JSON via Pydantic.
"""

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


VisualizationType = Literal[
    "matrix",
    "bar",
    "game_tree",
    "pareto_frontier",
    "timeline",
    "strategy_simplex",
    "shapley_breakdown",
    "bid_strategy",
    "none",
]

VisualizationPriority = Literal["primary", "secondary", "advanced"]


class Classification(BaseModel):
    """
    Game type classification result.
    
    Identifies what type of game theory model best fits the scenario.
    
    Example:
        {
            "primary_classification": "nash_bargaining",
            "confidence": 0.85,
            "reasoning": "Two-party negotiation with clear reservation values"
        }
    
    Attributes:
        primary_classification: Name of the identified game type.
                                e.g., "prisoners_dilemma", "nash_bargaining"
        confidence: Confidence score from 0.0 to 1.0.
                    Higher means more certain about classification.
        reasoning: Human-readable explanation of why this classification
                   was chosen over alternatives.
    """
    
    primary_classification: str = Field(
        ...,
        description="Game type name"
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Classification confidence (0.0-1.0)"
    )
    reasoning: str = Field(
        ...,
        description="Why this classification was chosen"
    )


class Equilibrium(BaseModel):
    """
    Game theory equilibrium solution.
    
    Describes the stable outcome where no player wants to deviate.
    
    Example:
        {
            "strategies": {"player_1": "cooperate", "player_2": "defect"},
            "payoffs": {"player_1": 0.0, "player_2": 5.0},
            "type": "pure"
        }
    
    Attributes:
        strategies: Mapping of player ID to their equilibrium action.
        payoffs: Mapping of player ID to their resulting payoff value.
        type: Type of equilibrium - "pure", "mixed", or "subgame_perfect".
    """
    
    strategies: Dict[str, str] = Field(
        ...,
        description="Player ID to action mapping"
    )
    payoffs: Dict[str, float] = Field(
        ...,
        description="Player ID to payoff value mapping"
    )
    type: str = Field(
        ...,
        description="Equilibrium type: pure, mixed, or subgame_perfect"
    )


class Solution(BaseModel):
    """
    Strategic solution recommendation.
    
    The main output providing actionable advice for the user.
    
    Example:
        {
            "recommended_strategy": "Counter-offer at $58k with flexibility",
            "expected_outcome": "Settlement around $56-58k range",
            "success_probability": 0.75,
            "equilibrium": {...}
        }
    
    Attributes:
        recommended_strategy: The main action the user should take.
                              Should be specific and actionable.
        expected_outcome: Predicted result if strategy is followed.
        success_probability: Estimated probability of success (0.0-1.0),
                             or null if not quantifiable.
        equilibrium: The game-theoretic equilibrium backing this recommendation.
    """
    
    recommended_strategy: str = Field(
        ...,
        description="Main action to take"
    )
    expected_outcome: str = Field(
        ...,
        description="Predicted result"
    )
    success_probability: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Probability of success (0.0-1.0) or null"
    )
    equilibrium: Equilibrium = Field(
        ...,
        description="Game theory equilibrium"
    )
    other_equilibria: List[Equilibrium] = Field(
        default_factory=list,
        description="Other stable outcomes the solver found (e.g. 'exactly 3 of 5 go'), best first"
    )
    equilibrium_note: Optional[str] = Field(
        default=None,
        description="Why the recommended outcome is stable and what other outcomes exist, in plain words"
    )


class Explanation(BaseModel):
    """
    Structured plain-language explanation of the analysis.

    Each field maps to a distinct section rendered in the frontend.
    All text fields support Markdown formatting.

    Attributes:
        summary: 2-3 sentence overview of the strategic situation and key players.
        action: What the user should do and why it's optimal.
        opponent_perspective: Why the other party plays their strategy; their incentives.
        outcome: What happens if the user follows this advice; expected payoffs.
        insights: Game theory principles that apply and things to watch out for.
        caveats: Assumptions that affect the analysis and when the recommendation might change.
        assumptions: List of key assumptions underlying the analysis.
    """

    summary: str = Field(
        default="",
        description="2-3 sentence situation overview"
    )
    action: str = Field(
        default="",
        description="Recommended action and rationale"
    )
    opponent_perspective: str = Field(
        default="",
        description="Other party's incentives and strategy"
    )
    outcome: str = Field(
        default="",
        description="Expected results if advice is followed"
    )
    insights: str = Field(
        default="",
        description="Applicable game theory principles"
    )
    caveats: str = Field(
        default="",
        description="Key assumptions and when recommendation might change"
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description="Key assumptions underlying the analysis"
    )


class InteractiveParam(BaseModel):
    """
    Adjustable parameter for what-if analysis.
    
    Allows users to modify assumptions and see how results change.
    
    Example:
        {
            "current": 0.5,
            "min": 0.0,
            "max": 1.0,
            "step": 0.1,
            "label": "Bargaining Power"
        }
    
    Attributes:
        current: Current value of the parameter.
        min: Minimum allowed value.
        max: Maximum allowed value.
        step: Recommended increment for slider UI.
        label: Human-readable display name.
    """
    
    current: float = Field(
        ...,
        description="Current parameter value"
    )
    min: float = Field(
        ...,
        description="Minimum allowed value"
    )
    max: float = Field(
        ...,
        description="Maximum allowed value"
    )
    step: float = Field(
        ...,
        description="Recommended increment for adjustments"
    )
    label: str = Field(
        ...,
        description="Human-readable display name"
    )


class Visualization(BaseModel):
    """
    Visualization data for the frontend.

    Contains data needed to render game theory visualizations.
    Multiple visualizations can be returned per analysis to cover
    different aspects of the result (e.g. a matrix AND a chart).

    Supported types:
        - matrix: Payoff matrix with rows, cols, cells
        - bar: Bar chart with labels and values
        - game_tree: Decision tree with nodes and edges for sequential games
        - pareto_frontier: Scatter/line plot of feasible outcomes for bargaining
        - timeline: Round-by-round payoff/strategy evolution for repeated games
        - strategy_simplex: Probability distributions for mixed strategies
        - shapley_breakdown: Shapley value / power index allocation for coalitions
        - none: No visualization data

    Attributes:
        type: Visualization type identifier.
        title: Human-readable title for the visualization tab.
        description: Brief caption explaining what the visual shows.
        data: Visualization-specific data structure.
    """

    type: VisualizationType = Field(
        ...,
        description="Visualization type identifier"
    )
    title: str = Field(
        default="",
        description="Human-readable title for the visualization tab"
    )
    description: str = Field(
        default="",
        description="Brief caption explaining what the visual shows"
    )
    data: Dict[str, Any] = Field(
        ...,
        description="Visualization data (structure depends on type)"
    )
    priority: Optional[VisualizationPriority] = Field(
        default=None,
        description="Display hierarchy: primary (always visible), secondary (collapsible), advanced (hidden by default)"
    )


class Metadata(BaseModel):
    """
    Analysis metadata for debugging and transparency.
    
    Example:
        {
            "processing_time_ms": 2345,
            "model_used": "Qwen3-4B-Instruct-2507-F16.gguf",
            "verification_passed": true
        }
    
    Attributes:
        processing_time_ms: Total processing time in milliseconds.
        model_used: Which LLM model was used (e.g., "Qwen3-4B-Instruct-2507-F16.gguf").
        verification_passed: Whether mathematical verification succeeded.
    """

    model_config = ConfigDict(protected_namespaces=())

    processing_time_ms: int = Field(
        ...,
        ge=0,
        description="Processing time in milliseconds"
    )
    model_used: str = Field(
        ...,
        description="LLM model used (e.g., Qwen3-4B-Instruct-2507-F16.gguf)"
    )
    verification_passed: bool = Field(
        ...,
        description="Whether mathematical verification passed"
    )
    verification_status: str = Field(
        default="unknown",
        description="Three-state verification: verified, skipped, or failed"
    )
    verification_scope: str = Field(
        default="",
        description="What was verified: pure_nash_2player, mixed_nash_2player, bargaining_solution, not_applicable"
    )
    verification_was_checked: bool = Field(
        default=False,
        description="True only if verification actually ran (not skipped)"
    )
    solver_type: str = Field(
        default="deterministic",
        description="How the answer was computed: deterministic (exact solver) or llm_fallback (AI estimate)"
    )
    solver_note: Optional[str] = Field(
        default=None,
        description="Why the exact solver could not answer, when solver_type is llm_fallback"
    )
    reading_edited: bool = Field(
        default=False,
        description="True when the user corrected the numbers read from their scenario"
    )
    explanation_stale: bool = Field(
        default=False,
        description="True when the explanation was written for the numbers before the user's correction"
    )


class ReadingEntry(BaseModel):
    """One number taken from the scenario, which the user can correct, or one the scenario left out."""

    id: str = Field(..., description="Stable id used to send a correction back (e.g. P3, G0, PB)")
    group: str = Field(..., description="Section the number belongs to (Payoffs, Group payoff rule, ...)")
    label: str = Field(..., description="What the number means, in plain words")
    value: Optional[float] = Field(None, description="The number as read; None when it is missing")
    source: Optional[Literal["text", "inferred", "changed", "missing"]] = Field(
        None,
        description="'text' when the number is written in the scenario, 'changed' when the user set it, "
        "'missing' when the scenario does not give it, else 'inferred'. None in results stored before "
        "this field existed.",
    )


class ReadingCell(BaseModel):
    """One cell of a two-player payoff table: the entry ids of both players' payoffs."""

    p1: str = Field(..., description="Entry id of the row player's payoff")
    p2: str = Field(..., description="Entry id of the column player's payoff")


class ReadingMatrix(BaseModel):
    """Two-player payoffs arranged as a table, so they can be checked and edited at a glance."""

    row_player: str
    col_player: str
    rows: List[str]
    cols: List[str]
    cells: List[List[ReadingCell]]


class ReadingTableRow(BaseModel):
    """One outcome: what each player chooses and the entry id of what each player gets."""

    choices: List[str]
    entries: List[str]


class ReadingTable(BaseModel):
    """Payoffs of two or more players, one row per outcome. The first player's choice changes slowest."""

    players: List[str]
    rows: List[ReadingTableRow]


class Reading(BaseModel):
    """The numbers the AI read from the scenario. Correcting them re-solves without another AI call."""

    entries: List[ReadingEntry] = Field(default_factory=list)
    matrix: Optional[ReadingMatrix] = Field(
        default=None, description="Present when the payoffs form a two-player table"
    )
    table: Optional[ReadingTable] = Field(
        default=None, description="Present when every payoff belongs to one choice of each player"
    )


class PlayerInfo(BaseModel):
    """Player id and optional display name for use in recommendation and viz labels."""

    id: str = Field(..., description="Player identifier (e.g. player_1, Alice)")
    name: Optional[str] = Field(default=None, description="Display name when different from id (e.g. Alice, Bob)")


class AnalysisResponse(BaseModel):
    """
    Complete analysis result.
    
    This is the main response returned by POST /analyze/,
    GET /analyze/{id}, and POST /analyze/{id}/refine.
    
    Example:
        {
            "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
            "classification": {...},
            "solution": {...},
            "explanation": {...},
            "interactive_params": {...},
            "visualization": {...},
            "metadata": {...}
        }
    
    Attributes:
        analysis_id: Unique identifier for this analysis (UUID v4).
                     Used to reference this analysis in /api/refine.
        classification: Game type classification result.
        solution: Strategic solution and equilibrium.
        explanation: Plain-language explanation.
        interactive_params: Adjustable parameters for what-if analysis.
        visualization: Data for rendering visualizations.
        metadata: Processing metadata.
    """
    
    analysis_id: str = Field(
        ...,
        description="UUID identifier for this analysis"
    )
    classification: Classification = Field(
        ...,
        description="Game type classification"
    )
    solution: Solution = Field(
        ...,
        description="Strategic solution"
    )
    explanation: Explanation = Field(
        ...,
        description="Plain-language explanation"
    )
    interactive_params: Dict[str, InteractiveParam] = Field(
        ...,
        description="Adjustable parameters for what-if analysis"
    )
    visualization: List[Visualization] = Field(
        ...,
        description="List of visualizations (multiple views per analysis)"
    )
    metadata: Metadata = Field(
        ...,
        description="Processing metadata"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Non-fatal warnings about assumptions, data coercion, or approximations made during analysis"
    )
    players: Optional[List[PlayerInfo]] = Field(
        default=None,
        description="Player id and display name for recommendation labels (from game context)"
    )
    reading: Optional[Reading] = Field(
        default=None,
        description="Numbers read from the scenario; POST corrections to /analyze/{id}/reading"
    )


class ErrorDetail(BaseModel):
    """
    Additional context for error responses.
    
    Provides structured information about what went wrong.
    
    Example:
        {
            "field": "scenario",
            "value": "hi",
            "constraint": "min_length=10"
        }
    
    Attributes:
        field: Which field caused the error, if applicable.
        value: The invalid value that was provided, if applicable.
        constraint: Which constraint was violated, if applicable.
    """
    
    field: Optional[str] = Field(
        default=None,
        description="Which field caused the error"
    )
    value: Optional[str] = Field(
        default=None,
        description="The invalid value provided"
    )
    constraint: Optional[str] = Field(
        default=None,
        description="Which constraint was violated"
    )


class ErrorResponse(BaseModel):
    """
    Standard error response format.
    
    Used for 400 Bad Request, 404 Not Found, and 500 Internal Server Error.
    
    Error codes:
        - VALIDATION_ERROR: Request validation failed
        - ANALYSIS_NOT_FOUND: Analysis ID not found or session expired
        - ANALYSIS_FAILED: Internal error during analysis
    
    Example:
        {
            "code": "VALIDATION_ERROR",
            "message": "Scenario must be at least 10 characters",
            "details": {"field": "scenario", "constraint": "min_length=10"}
        }
    
    Attributes:
        code: Machine-readable error code.
        message: Human-readable error description.
        details: Additional error context, if available.
    """
    
    code: str = Field(
        ...,
        description="Error code (e.g., VALIDATION_ERROR, ANALYSIS_FAILED)"
    )
    message: str = Field(
        ...,
        description="Human-readable error message"
    )
    details: Optional[ErrorDetail] = Field(
        default=None,
        description="Additional error context"
    )


class HealthResponse(BaseModel):
    """
    Health check response.
    
    Returned by GET /health endpoint.
    
    Example:
        {
            "status": "healthy",
            "qwen": true,
            "uptime_seconds": 3600
        }
    
    Attributes:
        status: Overall system status - "healthy" or "degraded".
        qwen: Whether Ollama/Qwen is available.
        uptime_seconds: Server uptime in seconds.
    """
    
    status: str = Field(
        ...,
        description="System status: healthy or degraded"
    )
    qwen: bool = Field(
        ...,
        description="Whether Ollama/Qwen is available"
    )
    uptime_seconds: int = Field(
        ...,
        ge=0,
        description="Server uptime in seconds"
    )
