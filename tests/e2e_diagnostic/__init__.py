"""
E2E Diagnostic Testing Module

LLM-driven evaluation framework for testing game theory classification,
scenario understanding, payoff extraction, and solution quality.
"""

from .harness import DiagnosticTestHarness
from .prompts import AuditPrompts
from .scenarios import ScenarioLoader
from .models import ScenarioAuditResult, AuditDimension

__all__ = [
    "DiagnosticTestHarness",
    "AuditPrompts",
    "ScenarioLoader",
    "ScenarioAuditResult",
    "AuditDimension",
]
