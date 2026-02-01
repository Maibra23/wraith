"""
Verification models for mathematical validation.

These models represent the results of verifying LLM-generated
solutions against mathematical game theory principles.
"""

from typing import Optional

from pydantic import BaseModel, Field


class VerificationResult(BaseModel):
    """
    Result of mathematical verification.
    
    Used by verifiers to check LLM solutions against game theory
    principles. For example, verifying that a claimed Nash equilibrium
    actually satisfies the equilibrium conditions.
    
    Example (valid equilibrium):
        {
            "valid": true,
            "reason": "No player can improve by unilateral deviation",
            "failing_player": null,
            "improvement_available": null,
            "verification_time_ms": 15
        }
    
    Example (invalid equilibrium):
        {
            "valid": false,
            "reason": "Player 1 can improve by switching to 'defect'",
            "failing_player": "player_1",
            "improvement_available": 2.5,
            "verification_time_ms": 12
        }
    
    Attributes:
        valid: True if the solution passes verification.
        reason: Human-readable explanation of the verification result.
        failing_player: If invalid, which player can profitably deviate.
        improvement_available: If invalid, how much better the deviating
                               player can do by switching strategy.
        verification_time_ms: How long verification took in milliseconds.
    """
    
    valid: bool = Field(
        ...,
        description="Whether the solution passed verification"
    )
    reason: str = Field(
        ...,
        description="Explanation of verification result"
    )
    failing_player: Optional[str] = Field(
        default=None,
        description="If invalid, which player can improve"
    )
    improvement_available: Optional[float] = Field(
        default=None,
        description="If invalid, how much better the player can do"
    )
    verification_time_ms: int = Field(
        default=0,
        ge=0,
        description="Verification time in milliseconds"
    )
