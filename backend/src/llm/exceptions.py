"""Custom exceptions for LLM operations."""


class LLMError(Exception):
    """Base exception for LLM errors."""


class ParsingError(LLMError):
    """Failed to parse scenario into GameContext."""


class ClassificationError(LLMError):
    """Failed to disambiguate classification candidates."""


class ExplanationError(LLMError):
    """Failed to generate solution explanation."""


class LLMConnectionError(LLMError):
    """Failed to connect to LLM (use this instead of built-in ConnectionError)."""


class DailyBudgetExceeded(LLMError):
    """The day's budget of paid AI requests is used up."""
