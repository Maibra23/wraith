"""
LLM response models.

These models represent the responses from LLM calls and provide
utilities for parsing structured output.
"""

import json
import re
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


class LLMResponse(BaseModel):
    """
    Response from LLM call.
    
    Returned by QwenClient.call() and other LLM clients.
    Contains both the raw response and metadata about the call.
    
    Example:
        {
            "text": "{\"classification\": \"nash_bargaining\", ...}",
            "model": "Qwen3-4B-Instruct-2507-F16.gguf",
            "tokens_used": 450,
            "latency_ms": 1234,
            "success": true,
            "error": null
        }
    
    Attributes:
        text: Raw response text from the LLM.
        model: Which model was used (e.g., "Qwen3-4B-Instruct-2507-F16.gguf").
        tokens_used: Number of tokens consumed.
        latency_ms: Response latency in milliseconds.
        success: True if the call completed successfully.
        error: Error message if success is False.
    """
    
    text: str = Field(
        ...,
        description="Raw response text from LLM"
    )
    model: str = Field(
        ...,
        description="Model used (e.g., Qwen3-4B-Instruct-2507-F16.gguf)"
    )
    tokens_used: int = Field(
        ...,
        ge=0,
        description="Number of tokens consumed"
    )
    latency_ms: int = Field(
        ...,
        ge=0,
        description="Response latency in milliseconds"
    )
    success: bool = Field(
        ...,
        description="Whether the call succeeded"
    )
    error: Optional[str] = Field(
        default=None,
        description="Error message if call failed"
    )
    
    def as_json(self) -> Dict[str, Any]:
        """
        Parse response as JSON.
        
        Handles common LLM output formats:
        1. Plain JSON: {"key": "value"}
        2. Markdown code block: ```json\n{"key": "value"}\n```
        3. Markdown without language tag: ```\n{"key": "value"}\n```
        
        Returns:
            Parsed JSON as dictionary
            
        Raises:
            ValueError: If response cannot be parsed as JSON
            
        Example:
            >>> response = LLMResponse(text='```json\\n{"foo": "bar"}\\n```', ...)
            >>> response.as_json()
            {"foo": "bar"}
        """
        # Try parsing as plain JSON first
        try:
            return json.loads(self.text)
        except json.JSONDecodeError:
            pass
        
        # Try extracting from markdown code block with json tag
        match = re.search(r'```json\s*\n(.*?)\n\s*```', self.text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try extracting from markdown code block without tag
        match = re.search(r'```\s*\n(.*?)\n\s*```', self.text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try finding JSON object anywhere in the text
        match = re.search(r'\{.*\}', self.text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        raise ValueError(
            f"Response is not valid JSON: {self.text[:200]}..."
            if len(self.text) > 200
            else f"Response is not valid JSON: {self.text}"
        )
