"""
Per-request warning collector using contextvars.

Accumulates warnings from all pipeline stages so they can be surfaced
in the API response ``warnings[]`` field.
"""

from __future__ import annotations

import contextvars
from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class WarningSeverity(str, Enum):
    """How serious is this warning?"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class PipelineWarning:
    """A single warning emitted during pipeline execution."""
    message: str
    stage: str = ""
    severity: WarningSeverity = WarningSeverity.WARNING

    def __str__(self) -> str:
        return self.message


class WarningCollector:
    """Collects warnings during a single pipeline execution.

    Usage::

        collector = WarningCollector()
        token = warning_collector_var.set(collector)
        try:
            # ... run pipeline ...
        finally:
            warning_collector_var.reset(token)

        all_warnings = collector.get_messages()

    Or use the helper :func:`collect_warnings` context manager.
    """

    def __init__(self) -> None:
        self._warnings: List[PipelineWarning] = []

    def add(
        self,
        message: str,
        stage: str = "",
        severity: WarningSeverity = WarningSeverity.WARNING,
    ) -> None:
        """Add a warning to this collector."""
        self._warnings.append(PipelineWarning(
            message=message,
            stage=stage,
            severity=severity,
        ))

    @property
    def warnings(self) -> List[PipelineWarning]:
        return list(self._warnings)

    def get_messages(self) -> List[str]:
        """Return plain-text warning messages (for API response)."""
        return [w.message for w in self._warnings]

    def __len__(self) -> int:
        return len(self._warnings)


# Context variable: set per-request, accessed from anywhere in the pipeline
warning_collector_var: contextvars.ContextVar[Optional[WarningCollector]] = (
    contextvars.ContextVar("warning_collector_var", default=None)
)


def emit_warning(
    message: str,
    stage: str = "",
    severity: WarningSeverity = WarningSeverity.WARNING,
) -> None:
    """Emit a warning to the current request's collector (if any).

    Safe to call even when no collector is active (silently ignored).
    """
    collector = warning_collector_var.get()
    if collector is not None:
        collector.add(message, stage=stage, severity=severity)
