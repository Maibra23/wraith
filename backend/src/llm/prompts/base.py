"""Base class for LLM prompt templates."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class PromptTemplate(ABC):
    """Base class for all prompt templates."""

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """System prompt for this template."""
        ...

    @abstractmethod
    def format(self, **kwargs: Any) -> str:
        """Format user prompt with arguments."""
        ...

    @property
    def output_schema(self) -> Optional[Dict[str, Any]]:
        """JSON schema for output validation (optional)."""
        return None

    def validate_output(self, output: Dict[str, Any]) -> bool:
        """Validate output against schema if defined."""
        if self.output_schema is None:
            return True
        required = self.output_schema.get("required", [])
        properties = self.output_schema.get("properties", {})
        for field in required:
            if field not in output:
                return False
        for key in output:
            if key not in properties and key not in required:
                continue
        return True
