"""
PipelineContext: carries upstream results through the analysis pipeline.

Each stage can read results from previous stages and record its own
outputs, enabling richer downstream decisions (e.g. explanation LLM
can reference classification reasoning).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class StageResult:
    """Result from a single pipeline stage."""
    stage_name: str
    data: Dict[str, Any] = field(default_factory=dict)
    duration_ms: float = 0.0


@dataclass
class PipelineContext:
    """Flows through all pipeline stages, accumulating upstream context.

    Stages append their results via :meth:`record_stage`, and downstream
    stages can retrieve them via :meth:`get_stage`.
    """

    stages: Dict[str, StageResult] = field(default_factory=dict)

    def record_stage(
        self,
        name: str,
        data: Dict[str, Any] | None = None,
        duration_ms: float = 0.0,
    ) -> None:
        self.stages[name] = StageResult(
            stage_name=name,
            data=data or {},
            duration_ms=duration_ms,
        )

    def get_stage(self, name: str) -> Optional[StageResult]:
        return self.stages.get(name)

    def summary_for_explanation(self) -> str:
        """Build a concise text summary for the explanation LLM prompt."""
        parts: List[str] = []
        parse_stage = self.get_stage("parse")
        if parse_stage:
            n_players = parse_stage.data.get("num_players")
            if n_players is not None:
                parts.append(f"Players: {n_players}")
            n_payoffs = parse_stage.data.get("num_payoffs")
            if n_payoffs is not None:
                parts.append(f"Payoffs extracted: {n_payoffs}")

        classify_stage = self.get_stage("classify")
        if classify_stage:
            game_type = classify_stage.data.get("game_type")
            confidence = classify_stage.data.get("confidence")
            reasoning = classify_stage.data.get("reasoning")
            if game_type:
                parts.append(f"Classification: {game_type} (confidence={confidence})")
            if reasoning:
                parts.append(f"Reasoning: {reasoning}")

        solve_stage = self.get_stage("solve")
        if solve_stage:
            solver_name = solve_stage.data.get("solver_name")
            if solver_name:
                parts.append(f"Solver: {solver_name}")

        verify_stage = self.get_stage("verify")
        if verify_stage:
            status = verify_stage.data.get("status")
            scope = verify_stage.data.get("scope")
            if status:
                parts.append(f"Verification: {status} (scope={scope})")

        return "\n".join(parts) if parts else ""
