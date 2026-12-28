"""
Session models for in-memory state management.

These models represent analysis sessions stored in memory
for retrieval and for corrections of the numbers.
"""

import time
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from backend.src.models.game import GameContext
    from backend.src.models.responses import AnalysisResponse


class Session(BaseModel):
    """
    In-memory session for analysis.
    
    Stored in the session store to enable corrections of
    previous analyses. Sessions expire after 1 hour.
    
    Example:
        {
            "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
            "result": {...},
            "context": {...},
            "created_at": 1699999999.0,
            "expires_at": 1700003599.0
        }
    
    Attributes:
        analysis_id: UUID of the analysis.
        result: The complete analysis response.
        context: The parsed game context from the scenario.
        created_at: Unix timestamp when session was created.
        expires_at: Unix timestamp when session expires (created_at + 3600).
    """
    
    analysis_id: str = Field(
        ...,
        description="UUID of the analysis"
    )
    result: dict = Field(
        ...,
        description="Complete analysis response (AnalysisResponse dict)"
    )
    context: dict = Field(
        ...,
        description="Parsed game context (GameContext dict)"
    )
    created_at: float = Field(
        default_factory=time.time,
        description="Unix timestamp when session was created"
    )
    expires_at: float = Field(
        ...,
        description="Unix timestamp when session expires"
    )
    
    def is_expired(self) -> bool:
        """
        Check if session has expired.
        
        Sessions expire 1 hour (3600 seconds) after creation.
        
        Returns:
            True if current time is past expires_at
            
        Example:
            >>> session = Session.create(...)
            >>> session.is_expired()
            False
            >>> # After 1 hour...
            >>> session.is_expired()
            True
        """
        return time.time() > self.expires_at
    
    @classmethod
    def create(
        cls,
        analysis_id: str,
        result: dict,
        context: dict
    ) -> "Session":
        """
        Create new session with 1-hour TTL.
        
        Factory method for creating sessions with proper
        timestamp initialization.
        
        Args:
            analysis_id: UUID of the analysis
            result: AnalysisResponse as dictionary
            context: GameContext as dictionary
            
        Returns:
            New Session instance with expires_at set to 1 hour from now
            
        Example:
            >>> session = Session.create(
            ...     analysis_id="550e8400-e29b-41d4-a716-446655440000",
            ...     result=analysis_response.model_dump(),
            ...     context=game_context.model_dump()
            ... )
        """
        now = time.time()
        return cls(
            analysis_id=analysis_id,
            result=result,
            context=context,
            created_at=now,
            expires_at=now + 3600  # 1 hour TTL
        )
    
    class Config:
        """Pydantic configuration."""
        arbitrary_types_allowed = True
