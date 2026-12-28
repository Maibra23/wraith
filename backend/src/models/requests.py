"""
Request models for API endpoints.

These models define the contract for incoming API requests.
All validation is enforced at the Pydantic level.
"""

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
