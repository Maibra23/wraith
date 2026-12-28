"""
Request models for API endpoints.

These models define the contract for incoming API requests.
All validation is enforced at the Pydantic level.
"""

import uuid
from typing import Dict

from pydantic import BaseModel, Field, field_validator


class AnalyzeRequest(BaseModel):
    """
    Request to analyze a strategic scenario.
    
    This is the primary entry point for game theory analysis.
    The scenario text is parsed by LLM to extract game elements.
    
    Example:
        {
            "scenario": "I'm negotiating salary with my employer. They offered $55k but market rate is $60k. I have another offer at $50k.",
            "language": "en"
        }
    
    Attributes:
        scenario: Natural language description of strategic situation.
                  Must be 10-5000 characters. Whitespace is trimmed.
        language: Language for explanation output. Either "en" (English)
                  or "sv" (Swedish). Case insensitive, defaults to "en".
        privacy_mode: Has no effect. Accepted so that older clients keep working;
                      the text is still sent to the language model.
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
        description="Has no effect; the text is still sent to the language model"
    )
    example: bool = Field(
        default=False,
        description=(
            "True when the text is one of the site's examples, unedited. Its result is then "
            "shared between visitors instead of re-running three AI calls each time."
        ),
    )
    
    @field_validator('scenario')
    @classmethod
    def scenario_must_not_be_empty(cls, v: str) -> str:
        """
        Validate and clean scenario text.
        
        - Strips leading/trailing whitespace
        - Ensures non-empty after stripping
        
        Args:
            v: Raw scenario string
            
        Returns:
            Trimmed scenario string
            
        Raises:
            ValueError: If scenario is empty or whitespace only
        """
        stripped = v.strip()
        if not stripped:
            raise ValueError('Scenario cannot be empty or whitespace only')
        return stripped
    
    @field_validator('language')
    @classmethod
    def language_must_be_valid(cls, v: str) -> str:
        """
        Validate and normalize language code.
        
        - Converts to lowercase
        - Validates against allowed values
        
        Args:
            v: Raw language code
            
        Returns:
            Normalized lowercase language code
            
        Raises:
            ValueError: If language is not "en" or "sv"
        """
        normalized = v.lower()
        if normalized not in ['en', 'sv']:
            raise ValueError('Language must be "en" or "sv"')
        return normalized


class RefineRequest(BaseModel):
    """
    Request to recalculate analysis with adjusted parameters.
    
    This allows what-if analysis by modifying interactive parameters
    from a previous analysis. The original analysis must still be
    in the session store (not expired).
    
    Example:
        {
            "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
            "param_adjustments": {
                "payoff_scale": 1.5,
                "outside_options.player_1": 80
            }
        }
    
    Attributes:
        analysis_id: UUID of the original analysis to refine.
                     Must be a valid UUID v4 format.
        param_adjustments: Mapping of parameter names to new float values.
                           Unknown parameters are ignored (no error).
                           Values must be within min/max bounds from
                           the original analysis's interactive_params.
    """
    
    analysis_id: str = Field(
        ...,
        description="UUID of original analysis"
    )
    param_adjustments: Dict[str, float] = Field(
        ...,
        description="Parameter name to new value mapping"
    )
    
    @field_validator('analysis_id')
    @classmethod
    def validate_uuid_format(cls, v: str) -> str:
        """
        Validate that analysis_id is a valid UUID.
        
        Args:
            v: Raw analysis ID string
            
        Returns:
            Validated UUID string
            
        Raises:
            ValueError: If not a valid UUID format
        """
        try:
            uuid.UUID(v)
        except ValueError:
            raise ValueError('analysis_id must be valid UUID')
        return v
    
    @field_validator('param_adjustments')
    @classmethod
    def validate_param_values(cls, v: Dict[str, float]) -> Dict[str, float]:
        """
        Validate parameter adjustment values.
        
        Ensures all values are finite floats (not NaN or infinity).
        Actual min/max bounds are checked against the original analysis
        at runtime, not here.
        
        Args:
            v: Parameter adjustments dictionary
            
        Returns:
            Validated parameter adjustments
            
        Raises:
            ValueError: If any value is not a finite float
        """
        import math
        for param_name, value in v.items():
            if not isinstance(value, (int, float)):
                raise ValueError(f'Parameter "{param_name}" must be a number')
            if math.isnan(value) or math.isinf(value):
                raise ValueError(f'Parameter "{param_name}" must be a finite number')
        return v


class ReadingUpdateRequest(BaseModel):
    """
    Corrections to the numbers read from the scenario, keyed by the entry ids in the response's
    `reading` (e.g. {"P3": -4}). The game is re-solved and re-checked without another AI call.
    """

    values: Dict[str, float] = Field(..., description="Entry id to corrected value")

    @field_validator('values')
    @classmethod
    def validate_values(cls, v: Dict[str, float]) -> Dict[str, float]:
        import math
        if not v:
            raise ValueError('Send at least one corrected value')
        if len(v) > 500:
            raise ValueError('Too many values')
        for entry_id, value in v.items():
            if len(entry_id) > 64:
                raise ValueError('Invalid entry id')
            if math.isnan(value) or math.isinf(value) or abs(value) > 1e12:
                raise ValueError(f'Value for "{entry_id}" must be a finite number')
        return v
