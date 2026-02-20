# Data Models

<!-- Specification for data structures and models -->
# Data Models Specification

## Overview
These are the Pydantic models that enforce structure and validation across the entire system.

---

## Request Models

### AnalyzeRequest

**File**: `backend/src/models/requests.py`
````python
from pydantic import BaseModel, Field, field_validator

class AnalyzeRequest(BaseModel):
    """
    Request to analyze a strategic scenario
    
    Example:
        {
            "scenario": "I'm negotiating salary...",
            "language": "en",
            "privacy_mode": false
        }
    """
    scenario: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="Natural language description of strategic situation"
    )
    language: str = Field(
        default="en",
        description="Language for explanation (en or sv)"
    )
    privacy_mode: bool = Field(
        default=False,
        description="If true, force local LLM (no API calls)"
    )
    
    @field_validator('scenario')
    @classmethod
    def scenario_must_not_be_empty(cls, v: str) -> str:
        stripped = v.strip()
        if not stripped:
            raise ValueError('Scenario cannot be empty or whitespace only')
        return stripped
    
    @field_validator('language')
    @classmethod
    def language_must_be_valid(cls, v: str) -> str:
        normalized = v.lower()
        if normalized not in ['en', 'sv']:
            raise ValueError('Language must be "en" or "sv"')
        return normalized
````

### RefineRequest
````python
class RefineRequest(BaseModel):
    """
    Request to recalculate with adjusted parameters
    
    Example:
        {
            "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
            "param_adjustments": {
                "bargaining_power": 0.7,
                "risk_tolerance": 0.3
            }
        }
    """
    analysis_id: str = Field(
        ...,
        description="UUID of original analysis"
    )
    param_adjustments: dict[str, float] = Field(
        ...,
        description="Parameter name to new value mapping"
    )
    
    @field_validator('analysis_id')
    @classmethod
    def validate_uuid_format(cls, v: str) -> str:
        import uuid
        try:
            uuid.UUID(v)
        except ValueError:
            raise ValueError('analysis_id must be valid UUID')
        return v
````

---

## Response Models

### AnalysisResponse

**File**: `backend/src/models/responses.py`
````python
from pydantic import BaseModel, Field
from typing import Optional

class Classification(BaseModel):
    """Game type classification"""
    primary_classification: str
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str

class Equilibrium(BaseModel):
    """Game theory equilibrium"""
    strategies: dict[str, str]  # player_id -> action
    payoffs: dict[str, float]   # player_id -> payoff value
    type: str  # "pure", "mixed", "subgame_perfect"

class Solution(BaseModel):
    """Strategic solution"""
    recommended_strategy: str
    expected_outcome: str
    success_probability: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    equilibrium: Equilibrium

class Explanation(BaseModel):
    """Structured plain-language explanation; all text fields support Markdown."""
    summary: str = ""           # 2-3 sentence situation overview
    action: str = ""            # Recommended action and rationale
    opponent_perspective: str = ""  # Other party's incentives
    outcome: str = ""           # Expected results if advice is followed
    insights: str = ""          # Game theory principles that apply
    caveats: str = ""           # Assumptions and when recommendation might change
    assumptions: list[str] = [] # Key assumptions underlying the analysis

class InteractiveParam(BaseModel):
    """Adjustable parameter for what-if analysis"""
    current: float
    min: float
    max: float
    step: float
    label: str

class Visualization(BaseModel):
    """Visualization data; multiple per analysis (e.g. matrix + bar + simplex)."""
    type: str  # "matrix", "bar", "game_tree", "pareto_frontier", "timeline", "strategy_simplex", "shapley_breakdown", "none"
    title: str = ""
    description: str = ""
    data: dict  # Structure varies by type
    priority: Optional[str] = None  # "primary", "secondary", "advanced"

class Metadata(BaseModel):
    """Analysis metadata"""
    processing_time_ms: int
    model_used: str  # e.g. "Qwen3-4B-Instruct-2507-F16.gguf" or "claude-sonnet-4"
    verification_passed: bool

class AnalysisResponse(BaseModel):
    """
    Complete analysis result.
    Returned by POST /analyze/, GET /analyze/{id}, and POST /analyze/{id}/refine.
    """
    analysis_id: str
    classification: Classification
    solution: Solution
    explanation: Explanation
    interactive_params: dict[str, InteractiveParam]
    visualization: list[Visualization]  # One or more visualizations per analysis
    metadata: Metadata
    warnings: list[str] = []  # Non-fatal warnings (coercion, assumptions, etc.)
````

### ErrorResponse
````python
class ErrorDetail(BaseModel):
    """Additional error context"""
    field: Optional[str] = None
    value: Optional[str] = None
    constraint: Optional[str] = None

class ErrorResponse(BaseModel):
    """
    Standard error response
    
    Used for 400, 404, 500 errors
    """
    code: str  # "VALIDATION_ERROR", "ANALYSIS_FAILED", etc.
    message: str  # Human-readable description
    details: Optional[ErrorDetail] = None
````

---

## Game Theory Models

### GameContext

**File**: `backend/src/models/game.py`
````python
class Player(BaseModel):
    """A player in the game"""
    id: str  # "player_1", "player_2"
    label: str  # "Employee", "Employer", "You", "Competitor"
    role: Optional[str] = None  # Additional context

class Payoff(BaseModel):
    """A payoff for a specific outcome"""
    player: str  # player_id
    outcome: str  # Action profile description
    value: float
    unit: Optional[str] = None  # "USD", "points", etc.

class GameContext(BaseModel):
    """
    Structured game elements extracted from scenario.
    Output of LLM parse step (see backend/src/models/game.py).
    """
    raw_scenario: str = ""  # Original natural language scenario
    players: list[Player]
    actions: dict[str, list[str]]  # player_id -> list of actions
    payoffs: list[Payoff]
    timing: str  # "simultaneous", "sequential", "repeated"
    information: str  # "complete", "incomplete", "asymmetric"
    confidence: float = Field(ge=0.0, le=1.0)
    ambiguities: list[str] = Field(default_factory=list)
    outside_options: Optional[dict[str, float]] = None  # BATNA per player_id (bargaining)
    
    @field_validator('players')
    @classmethod
    def must_have_players(cls, v: list) -> list:
        if len(v) < 2:
            raise ValueError('Game must have at least 2 players')
        if len(v) > 5:
            raise ValueError('Maximum 5 players supported')
        return v
````

### GameClassification
````python
class GameClassification(BaseModel):
    """
    Game type classification result
    
    Output of classification step
    """
    primary_classification: str  # Game type name
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str  # Why this classification
    alternative_classifications: list[dict] = Field(default_factory=list)
    key_features: list[str] = Field(default_factory=list)
````

### EquilibriumResult
````python
class EquilibriumResult(BaseModel):
    """
    Game theory equilibrium solution
    
    Output of solver
    """
    equilibrium_type: str  # "nash", "subgame_perfect", "bayesian"
    strategies: dict[str, str]  # player_id -> action
    payoffs: dict[str, float]  # player_id -> payoff
    is_pure_strategy: bool
    is_pareto_optimal: Optional[bool] = None
    stability_explanation: str
````

### BargainingSolution
````python
class BargainingSolution(BaseModel):
    """
    Nash bargaining solution
    
    Specific to bargaining games
    """
    equilibrium_split: dict[str, float]  # player_id -> value
    bargaining_power: dict[str, float]  # player_id -> power (0-1)
    reservation_values: dict[str, float]  # player_id -> BATNA
    total_surplus: float
    deal_reached: bool
````

---

## Verification Models

### VerificationResult

**File**: `backend/src/models/verification.py`
````python
class VerificationResult(BaseModel):
    """
    Result of mathematical verification
    
    Used by verifiers to check LLM solutions
    """
    valid: bool
    reason: str  # Explanation of verification result
    failing_player: Optional[str] = None  # If invalid, which player can improve
    improvement_available: Optional[float] = None  # How much better they can do
    verification_time_ms: int = 0
````

---

## LLM Models

### LLMResponse

**File**: `backend/src/models/llm.py`
````python
class LLMResponse(BaseModel):
    """
    Response from LLM call
    
    Returned by QwenClient.call()
    """
    text: str  # Raw response text
    model: str  # e.g. "Qwen3-4B-Instruct-2507-F16.gguf"
    tokens_used: int
    latency_ms: int
    success: bool
    error: Optional[str] = None
    
    def as_json(self) -> dict:
        """
        Parse response as JSON
        
        Handles markdown code blocks:
```json
        {"key": "value"}
```
        """
        import json
        import re
        
        try:
            return json.loads(self.text)
        except json.JSONDecodeError:
            # Try extracting from markdown
            match = re.search(r'```json\n(.*?)\n```', self.text, re.DOTALL)
            if match:
                return json.loads(match.group(1))
            raise ValueError(f"Response is not valid JSON: {self.text[:200]}")
````

---

## Session Store

### SessionStore

**File**: `backend/src/utils/session.py`

Sessions are stored in memory (no Pydantic Session model). The store holds `AnalysisResult` objects keyed by `session_id`.

````python
class SessionStore:
    """In-memory session storage with TTL (default 60 minutes)."""
    def __init__(self, ttl_minutes: int = 60): ...
    def save(self, result: AnalysisResult) -> str: ...
    def get(self, session_id: str) -> Optional[AnalysisResult]: ...
    def delete(self, session_id: str) -> bool: ...
    def cleanup_expired(self) -> int: ...
    def list_sessions(self) -> List[str]: ...
````

---

## Validation Helpers

### Common Validators
````python
# backend/src/utils/validation.py

from pydantic import validator

def validate_probability(value: float) -> float:
    """Ensure value is valid probability (0-1)"""
    if not 0.0 <= value <= 1.0:
        raise ValueError(f'Probability must be 0-1, got {value}')
    return value

def validate_player_count(players: list) -> list:
    """Ensure valid number of players"""
    if len(players) < 2:
        raise ValueError('Minimum 2 players required')
    if len(players) > 5:
        raise ValueError('Maximum 5 players supported')
    return players

def validate_game_type(game_type: str) -> str:
    """Ensure game type is recognized (see backend/src/game_theory/definitions.py GameType enum)."""
    from backend.src.game_theory.definitions import GameType
    try:
        GameType(game_type)
    except ValueError:
        raise ValueError(f'Unknown game type: {game_type}')
    return game_type
````
````
