"""
Pydantic models for the Wraith game theory analyzer.

This module exports all model classes for convenient imports:

    from backend.src.models import AnalyzeRequest, AnalysisResponse

Request models:
    - AnalyzeRequest: POST /api/analyze request body
    - RefineRequest: POST /api/refine request body

Response models:
    - AnalysisResponse: Full analysis result
    - Classification: Game type classification
    - Solution: Strategic solution
    - Equilibrium: Game equilibrium
    - Explanation: Plain-language explanation
    - InteractiveParam: Adjustable parameter
    - Visualization: Visualization data
    - Metadata: Processing metadata
    - ErrorResponse: Error response
    - ErrorDetail: Error context
    - HealthResponse: Health check response

Game models:
    - Player: Game player
    - Payoff: Outcome payoff
    - GameContext: Extracted game elements
    - GameClassification: Classification result
    - EquilibriumResult: Solver output
    - BargainingSolution: Bargaining solution

Other models:
    - VerificationResult: Verification output
    - LLMResponse: LLM call response
    - Session: In-memory session
"""

from .requests import (
    AnalyzeRequest,
    RefineRequest,
)

from .responses import (
    AnalysisResponse,
    Classification,
    Equilibrium,
    ErrorDetail,
    ErrorResponse,
    Explanation,
    HealthResponse,
    InteractiveParam,
    Metadata,
    Solution,
    Visualization,
)

from .game import (
    BargainingSolution,
    EquilibriumResult,
    GameClassification,
    GameContext,
    Payoff,
    Player,
)

from .verification import (
    VerificationResult,
)

from .llm import (
    LLMResponse,
)

from .session import (
    Session,
)

__all__ = [
    # Request models
    "AnalyzeRequest",
    "RefineRequest",
    # Response models
    "AnalysisResponse",
    "Classification",
    "Equilibrium",
    "ErrorDetail",
    "ErrorResponse",
    "Explanation",
    "HealthResponse",
    "InteractiveParam",
    "Metadata",
    "Solution",
    "Visualization",
    # Game models
    "BargainingSolution",
    "EquilibriumResult",
    "GameClassification",
    "GameContext",
    "Payoff",
    "Player",
    # Other models
    "LLMResponse",
    "Session",
    "VerificationResult",
]
