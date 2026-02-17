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
from pydantic import BaseModel, Field, validator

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
    
    @validator('scenario')
    def scenario_must_not_be_empty(cls, v):
        if not v.strip():
            raise ValueError('Scenario cannot be empty or whitespace only')
        return v.strip()
    
    @validator('language')
    def language_must_be_valid(cls, v):
        v = v.lower()
        if v not in ['en', 'sv']:
            raise ValueError('Language must be "en" or "sv"')
        return v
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
    
    @validator('analysis_id')
    def validate_uuid_format(cls, v):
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
from pydantic import BaseModel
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
    """Plain-language explanation"""
    reasoning: str  # Markdown format
    tradeoffs: str  # Markdown format
    assumptions: list[str]

class InteractiveParam(BaseModel):
    """Adjustable parameter for what-if analysis"""
    current: float
    min: float
    max: float
    step: float
    label: str

class Visualization(BaseModel):
    """Visualization data"""
    type: str  # "matrix", "tree", "bar", "none"
    data: dict  # Structure varies by type

class Metadata(BaseModel):
    """Analysis metadata"""
    processing_time_ms: int
    model_used: str  # e.g. "Qwen3-4B-Instruct-2507-F16.gguf" or "claude-sonnet-4"
    verification_passed: bool

class AnalysisResponse(BaseModel):
    """
    Complete analysis result
    
    This is returned by POST /api/analyze and POST /api/refine
    """
    analysis_id: str
    classification: Classification
    solution: Solution
    explanation: Explanation
    interactive_params: dict[str, InteractiveParam]
    visualization: Visualization
    metadata: Metadata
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
    Structured game elements extracted from scenario
    
    This is what LLM outputs when parsing context
    """
    players: list[Player]
    actions: dict[str, list[str]]  # player_id -> list of actions
    payoffs: list[Payoff]
    timing: str  # "simultaneous", "sequential", "repeated"
    information: str  # "complete", "incomplete", "asymmetric"
    confidence: float = Field(ge=0.0, le=1.0)
    ambiguities: list[str] = Field(default_factory=list)
    
    @validator('players')
    def must_have_players(cls, v):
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

## Session Models

### Session

**File**: `backend/src/models/session.py`
````python
import time

class Session(BaseModel):
    """
    In-memory session for analysis
    
    Stored in analyzer.sessions dict
    """
    analysis_id: str
    result: AnalysisResponse
    context: GameContext
    created_at: float = Field(default_factory=time.time)
    expires_at: float  # created_at + 3600
    
    def is_expired(self) -> bool:
        """Check if session has expired"""
        return time.time() > self.expires_at
    
    @classmethod
    def create(cls, analysis_id: str, result: AnalysisResponse, context: GameContext):
        """Create new session with 1-hour TTL"""
        now = time.time()
        return cls(
            analysis_id=analysis_id,
            result=result,
            context=context,
            created_at=now,
            expires_at=now + 3600  # 1 hour
        )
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
    """Ensure game type is recognized"""
    valid_types = [
        'prisoners_dilemma',
        'battle_of_sexes',
        'coordination_game',
        'nash_bargaining',
        'ultimatum_game',
        'stackelberg_competition',
        'sequential_strategic',
        'signaling_game',
        'auction',
        'repeated_game'
    ]
    if game_type not in valid_types:
        raise ValueError(f'Unknown game type: {game_type}')
    return game_type
````
````
