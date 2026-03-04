"""
E2E Diagnostic Test Harness

Orchestrates single-scenario testing with LLM-based auditing.
"""

import json
import asyncio
import httpx
from datetime import datetime
from typing import Any
from pathlib import Path

from .models import (
    ScenarioAuditResult,
    InputQualityAudit,
    ClassificationAudit,
    ContextAudit,
    PayoffAudit,
    SolutionAudit,
    ExplanationAudit,
    StressTestResult,
    AggregatedReport,
    AuditDimension,
    ClassificationSignals,
    MissingElement,
    MisunderstoodElement,
    ExtractionIssue,
    Recommendation,
    ContextSufficiency,
    StructureAnalysis,
    IncentiveAlignment,
    Priority,
    Severity,
)
from .prompts import AuditPrompts
from .scenarios import TestScenario, ScenarioLoader


class DiagnosticTestHarness:
    """
    Orchestrates E2E diagnostic testing of the game theory system.

    For each scenario:
    1. Sends scenario to the analysis API
    2. Captures the system's response
    3. Runs LLM audits on each component
    4. Aggregates results and generates recommendations
    """

    def __init__(
        self,
        api_base_url: str = "http://localhost:8000",
        llm_audit_url: str | None = None,
        output_dir: str = "tests/e2e_diagnostic/results",
    ):
        self.api_base_url = api_base_url
        self.llm_audit_url = llm_audit_url or f"{api_base_url.rstrip('/')}/llm/chat"
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.results: list[ScenarioAuditResult] = []
        self.stress_results: list[StressTestResult] = []

    async def run_single_scenario(
        self,
        scenario: TestScenario,
        run_all_audits: bool = True,
    ) -> ScenarioAuditResult:
        """
        Run complete diagnostic testing on a single scenario.

        Args:
            scenario: The test scenario to evaluate
            run_all_audits: If True, run all audit types; if False, only classification

        Returns:
            Complete audit results for the scenario
        """
        print(f"\n{'='*60}")
        print(f"Testing: {scenario.name} ({scenario.id})")
        print(f"Expected Type: {scenario.expected_type}")
        print(f"{'='*60}")

        # Initialize result
        result = ScenarioAuditResult(
            scenario_id=scenario.id,
            scenario_name=scenario.name,
        )

        # Step 1: Send to analysis API
        print("\n[1/7] Sending to analysis API...")
        system_output = await self._call_analysis_api(scenario.description)
        result.raw_system_output = system_output

        if not system_output or "error" in system_output:
            print(f"  ERROR: API call failed - {system_output}")
            result.priority = Priority.CRITICAL
            return result

        # Step 2: Run Input Quality Audit
        if run_all_audits:
            print("\n[2/7] Running Input Quality Audit...")
            result.input_quality_audit = await self._run_input_quality_audit(
                scenario.description
            )
            print(f"  Score: {result.input_quality_audit.overall_score}/50")

        # Step 3: Run Classification Audit
        print("\n[3/7] Running Classification Audit...")
        result.classification_audit = await self._run_classification_audit(
            scenario.description,
            system_output,
            scenario.expected_type,
        )
        print(f"  Correct: {result.classification_audit.is_correct}")
        print(f"  Classified as: {result.classification_audit.classified_type}")

        # Step 4: Run Context Understanding Audit
        if run_all_audits:
            print("\n[4/7] Running Context Understanding Audit...")
            result.context_audit = await self._run_context_audit(
                scenario.description,
                system_output,
            )
            print(f"  Accuracy: {result.context_audit.extraction_accuracy}%")

        # Step 5: Run Payoff/Incentive Audit
        if run_all_audits:
            print("\n[5/7] Running Payoff/Incentive Audit...")
            result.payoff_audit = await self._run_payoff_audit(
                scenario.description,
                system_output,
            )
            print(f"  Accuracy: {result.payoff_audit.accuracy}%")

        # Step 6: Run Solution Quality Audit
        if run_all_audits:
            print("\n[6/7] Running Solution Quality Audit...")
            result.solution_audit = await self._run_solution_audit(
                scenario.description,
                system_output,
            )
            print(f"  Score: {result.solution_audit.overall_score:.0f}/100")

        # Step 7: Run Explanation Clarity Audit
        if run_all_audits:
            print("\n[7/7] Running Explanation Clarity Audit...")
            result.explanation_audit = await self._run_explanation_audit(
                scenario.description,
                system_output,
            )
            print(f"  Score: {result.explanation_audit.overall_score:.0f}/100")

        # Calculate final scores
        result.calculate_overall_score()
        result.determine_priority()

        print(f"\n{'='*60}")
        print(f"OVERALL SCORE: {result.overall_score:.1f}/100")
        print(f"PRIORITY: {result.priority.value.upper()}")
        print(f"{'='*60}")

        self.results.append(result)
        return result

    async def run_all_scenarios(
        self,
        include_stress_tests: bool = True,
    ) -> AggregatedReport:
        """Run diagnostic testing on all scenarios."""
        scenarios = ScenarioLoader.get_standard_scenarios()

        print(f"\nRunning diagnostics on {len(scenarios)} standard scenarios...")

        for scenario in scenarios:
            await self.run_single_scenario(scenario)

        if include_stress_tests:
            stress_scenarios = ScenarioLoader.get_stress_test_scenarios()
            print(f"\nRunning {len(stress_scenarios)} stress tests...")

            for scenario in stress_scenarios:
                stress_result = await self._run_stress_test(scenario)
                self.stress_results.append(stress_result)

        return self._generate_aggregated_report()

    async def run_scenario_by_id(self, scenario_id: str) -> ScenarioAuditResult | None:
        """Run diagnostic testing on a specific scenario by ID."""
        scenario = ScenarioLoader.get_scenario_by_id(scenario_id)
        if not scenario:
            print(f"Scenario not found: {scenario_id}")
            return None
        return await self.run_single_scenario(scenario)

    # =========================================================================
    # API Communication
    # =========================================================================

    def _normalize_analysis_response(self, data: dict[str, Any]) -> dict[str, Any]:
        """Normalize backend response to harness shape: primary_type, alternatives."""
        if "error" in data:
            return data
        classification = data.get("classification") or {}
        if isinstance(classification, dict):
            primary = classification.get("primary_classification") or classification.get("primary_type")
            alts = classification.get("alternative_classifications") or classification.get("alternatives") or []
            if isinstance(alts, list) and alts and isinstance(alts[0], dict):
                alts = [a.get("game_type", a.get("type", str(a))) for a in alts]
            data = dict(data)
            data["classification"] = dict(classification)
            data["classification"]["primary_type"] = primary or "unknown"
            data["classification"]["alternatives"] = alts
        return data

    async def _call_analysis_api(self, scenario_text: str) -> dict[str, Any]:
        """Call the game theory analysis API."""
        try:
            async with httpx.AsyncClient(timeout=180.0) as client:
                response = await client.post(
                    f"{self.api_base_url.rstrip('/')}/analyze/",
                    json={"scenario": scenario_text},
                )
                response.raise_for_status()
                data = response.json()
                return self._normalize_analysis_response(data)
        except httpx.HTTPStatusError as e:
            try:
                body = e.response.json()
                detail = body.get("detail", str(e))
            except Exception:
                detail = str(e)
            return {"error": f"HTTP {e.response.status_code}", "details": detail}
        except Exception as e:
            return {"error": "Request failed", "details": str(e)}

    async def _call_llm_audit(self, prompt: str) -> dict[str, Any]:
        """Call LLM to perform an audit."""
        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    self.llm_audit_url,
                    json={
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                        "response_format": {"type": "json_object"},
                    },
                )
                response.raise_for_status()
                result = response.json()

                # Extract content from various response formats
                content = result.get("content") or result.get("choices", [{}])[0].get("message", {}).get("content", "{}")
                return json.loads(content)
        except json.JSONDecodeError as e:
            return {"error": "JSON parse failed", "details": str(e)}
        except Exception as e:
            return {"error": "LLM audit failed", "details": str(e)}

    # =========================================================================
    # Individual Audit Methods
    # =========================================================================

    async def _run_input_quality_audit(self, scenario_text: str) -> InputQualityAudit:
        """Run input quality audit."""
        prompt = AuditPrompts.get_prompt("input_quality", scenario_description=scenario_text)
        result = await self._call_llm_audit(prompt)

        if "error" in result:
            return InputQualityAudit(overall_score=0, critical_issues=["Audit failed"])

        dimensions = [
            AuditDimension(
                name=d["name"],
                score=d.get("score", 3),
                issues=d.get("issues", []),
                improvement=d.get("improvement", ""),
            )
            for d in result.get("dimensions", [])
        ]

        return InputQualityAudit(
            overall_score=result.get("overall_score", 25),
            dimensions=dimensions,
            critical_issues=result.get("critical_issues", []),
            rewritten_input=result.get("rewritten_input", ""),
        )

    async def _run_classification_audit(
        self,
        scenario_text: str,
        system_output: dict,
        expected_type: str,
    ) -> ClassificationAudit:
        """Run classification accuracy audit."""
        classification = system_output.get("classification", {})
        classified_type = classification.get("primary_type", "unknown")
        confidence = classification.get("confidence", 0)
        alternatives = classification.get("alternatives", [])
        reasoning = classification.get("reasoning", "")

        prompt = AuditPrompts.get_prompt(
            "classification",
            scenario_description=scenario_text,
            classified_type=classified_type,
            confidence=int(confidence * 100) if confidence <= 1 else confidence,
            alternatives=", ".join(alternatives) if alternatives else "none",
            reasoning=reasoning,
            expected_type=expected_type,
        )

        result = await self._call_llm_audit(prompt)

        if "error" in result:
            # Fallback: simple string match for correctness
            is_correct = classified_type.lower().replace("_", " ") in expected_type.lower().replace("_", " ")
            return ClassificationAudit(
                is_correct=is_correct,
                classified_type=classified_type,
                expected_type=expected_type,
                confidence=confidence,
                suggested_confidence=confidence,
            )

        correctness = result.get("correctness", {})
        signals_data = result.get("signals", {})

        return ClassificationAudit(
            is_correct=correctness.get("is_correct", False),
            classified_type=classified_type,
            expected_type=expected_type,
            confidence=confidence,
            suggested_confidence=result.get("confidence_calibration", {}).get("suggested", confidence),
            signals=ClassificationSignals(
                supporting=signals_data.get("supporting", []),
                contradicting=signals_data.get("contradicting", []),
                conflicting=signals_data.get("conflicting", []),
            ),
            missed_rules=result.get("missed_rules", []),
            explanation=correctness.get("explanation", ""),
        )

    async def _run_context_audit(
        self,
        scenario_text: str,
        system_output: dict,
    ) -> ContextAudit:
        """Run context understanding audit. Extracts context from classification, solution, and visualization (no root 'context' key in API)."""
        classification = system_output.get("classification", {})
        solution = system_output.get("solution", {})
        visualizations = system_output.get("visualization", [])

        matrix_viz = next((v for v in visualizations if v.get("type") == "matrix"), None)
        context_data = {
            "game_type": classification.get("primary_type", classification.get("primary_classification", "unknown")),
            "confidence": classification.get("confidence", 0),
            "reasoning": classification.get("reasoning", ""),
            "strategies": solution.get("equilibrium", {}).get("strategies", {}),
            "payoff_matrix": matrix_viz.get("data", {}) if matrix_viz else {},
        }
        extracted_context = json.dumps(context_data, indent=2)

        prompt = AuditPrompts.get_prompt(
            "context",
            scenario_description=scenario_text,
            extracted_context=extracted_context,
        )

        result = await self._call_llm_audit(prompt)

        if "error" in result:
            return ContextAudit(extraction_accuracy=50)

        missing = [
            MissingElement(
                element=m["element"],
                importance=Severity[m.get("importance", "medium").upper()],
                impact=m.get("impact", ""),
            )
            for m in result.get("missing_elements", [])
        ]

        misunderstood = [
            MisunderstoodElement(
                element=m["element"],
                extracted=m.get("extracted", ""),
                actual=m.get("actual", ""),
            )
            for m in result.get("misunderstood_elements", [])
        ]

        sufficiency = result.get("context_sufficiency", {})

        return ContextAudit(
            extraction_accuracy=result.get("extraction_accuracy", 50),
            missing_elements=missing,
            misunderstood_elements=misunderstood,
            sufficiency=ContextSufficiency(
                for_classification=sufficiency.get("for_classification", False),
                for_solving=sufficiency.get("for_solving", False),
                for_explanation=sufficiency.get("for_explanation", False),
            ),
            recommendations=result.get("recommendations", []),
        )

    def _extract_payoff_structure(self, system_output: dict) -> dict:
        """
        Extract payoff structure for audit from equilibrium, visualizations, or solution.
        Supports matrix, game_tree, shapley_breakdown, bid_strategy, and bargaining_solution.
        """
        solution = system_output.get("solution", {})
        equilibrium = solution.get("equilibrium", {})
        visualizations = system_output.get("visualization", []) or []

        payoffs = equilibrium.get("payoffs", {})
        if payoffs:
            return dict(payoffs) if not isinstance(payoffs, dict) else payoffs

        matrix_viz = next((v for v in visualizations if v.get("type") == "matrix"), None)
        if matrix_viz and matrix_viz.get("data"):
            return {"matrix_data": matrix_viz.get("data", {})}

        collected: dict = {}
        game_tree_viz = next((v for v in visualizations if v.get("type") == "game_tree"), None)
        if game_tree_viz and game_tree_viz.get("data"):
            collected["game_tree_data"] = game_tree_viz.get("data", {})

        shapley_viz = next((v for v in visualizations if v.get("type") == "shapley_breakdown"), None)
        if shapley_viz and shapley_viz.get("data"):
            collected["shapley_data"] = shapley_viz.get("data", {})

        bid_viz = next((v for v in visualizations if v.get("type") == "bid_strategy"), None)
        if bid_viz and bid_viz.get("data"):
            collected["bid_strategy_data"] = bid_viz.get("data", {})

        bargaining = solution.get("bargaining_solution")
        if bargaining:
            collected["bargaining_solution"] = bargaining
        elif equilibrium.get("type") == "bargaining_solution" and equilibrium.get("payoffs"):
            collected["bargaining_solution"] = {
                "equilibrium_split": equilibrium.get("payoffs", {}),
                "type": "bargaining_solution",
            }

        return collected if collected else {}

    async def _run_payoff_audit(
        self,
        scenario_text: str,
        system_output: dict,
    ) -> PayoffAudit:
        """Run payoff/incentive audit. Extracts payoffs from equilibrium, matrix viz, or non-matrix viz/solution."""
        solution = system_output.get("solution", {})
        equilibrium = solution.get("equilibrium", {})
        visualizations = system_output.get("visualization", [])

        payoffs = self._extract_payoff_structure(system_output)

        game_type = system_output.get("classification", {}).get("primary_type", "unknown")
        payoff_structure = json.dumps(payoffs, indent=2)

        prompt = AuditPrompts.get_prompt(
            "payoff",
            scenario_description=scenario_text,
            payoff_structure=payoff_structure,
            game_type=game_type,
        )

        result = await self._call_llm_audit(prompt)

        if "error" in result:
            return PayoffAudit(accuracy=50)

        issues = [
            ExtractionIssue(
                issue=i["issue"],
                severity=Severity[i.get("severity", "medium").upper()],
                fix=i.get("fix", ""),
            )
            for i in result.get("extraction_issues", [])
        ]

        structure = result.get("structure_analysis", {})
        incentives = result.get("incentive_alignment", {})

        return PayoffAudit(
            accuracy=result.get("payoff_accuracy", 50),
            extraction_issues=issues,
            structure_analysis=StructureAnalysis(
                game_type_implied=structure.get("game_type_implied", ""),
                matches_classification=structure.get("matches_classification", False),
                relationship_pattern=structure.get("relationship_pattern", ""),
            ),
            incentive_alignment=IncentiveAlignment(
                player1_wants=incentives.get("player1_wants", ""),
                player2_wants=incentives.get("player2_wants", ""),
                conflict_type=incentives.get("conflict_type", ""),
            ),
            recommendations=result.get("recommendations", []),
        )

    async def _run_solution_audit(
        self,
        scenario_text: str,
        system_output: dict,
    ) -> SolutionAudit:
        """Run solution quality audit."""
        solution = system_output.get("solution", {})
        game_type = system_output.get("classification", {}).get("primary_type", "unknown")

        prompt = AuditPrompts.get_prompt(
            "solution",
            scenario_description=scenario_text,
            game_type=game_type,
            solution=json.dumps(solution, indent=2),
        )

        result = await self._call_llm_audit(prompt)

        if "error" in result:
            return SolutionAudit(correctness=50, completeness=50, actionability=50)

        return SolutionAudit(
            correctness=result.get("correctness", 50),
            completeness=result.get("completeness", 50),
            actionability=result.get("actionability", 50),
            issues=[i.get("issue", "") for i in result.get("issues", [])],
        )

    async def _run_explanation_audit(
        self,
        scenario_text: str,
        system_output: dict,
    ) -> ExplanationAudit:
        """Run explanation clarity audit."""
        explanation = system_output.get("explanation", "")
        game_type = system_output.get("classification", {}).get("primary_type", "unknown")

        prompt = AuditPrompts.get_prompt(
            "explanation",
            scenario_description=scenario_text,
            game_type=game_type,
            explanation=explanation if isinstance(explanation, str) else json.dumps(explanation),
        )

        result = await self._call_llm_audit(prompt)

        if "error" in result:
            return ExplanationAudit(clarity=50, accuracy=50, completeness=50)

        return ExplanationAudit(
            clarity=result.get("clarity", 50),
            accuracy=result.get("accuracy", 50),
            completeness=result.get("completeness", 50),
            issues=[i.get("issue", "") for i in result.get("issues", [])],
        )

    async def _run_stress_test(self, scenario: TestScenario) -> StressTestResult:
        """Run a stress test and evaluate the system's handling."""
        import time

        start_time = time.time()

        try:
            system_output = await self._call_analysis_api(scenario.description)
            response_time_ms = int((time.time() - start_time) * 1000)

            # Determine outcome
            if "error" in system_output:
                error_msg = system_output.get("details", "")
                if "timeout" in error_msg.lower():
                    outcome = "TIMEOUT"
                else:
                    outcome = "CRASH"
            else:
                # Check if response makes sense
                classification = system_output.get("classification", {})
                if not classification:
                    outcome = "SILENT_FAIL"
                else:
                    # Use LLM to evaluate stress test handling
                    prompt = AuditPrompts.get_prompt(
                        "stress_test",
                        category=scenario.category.value,
                        test_name=scenario.name,
                        test_description=scenario.notes,
                        input=scenario.description[:500],  # Truncate for prompt
                        response=json.dumps(system_output)[:1000],
                        expected_behavior=f"Handle {scenario.expected_type} scenario appropriately",
                    )
                    audit_result = await self._call_llm_audit(prompt)
                    outcome = audit_result.get("outcome", "PASS")

            return StressTestResult(
                test_name=scenario.name,
                test_category=scenario.category.value,
                input_description=scenario.description[:200],
                outcome=outcome,
                response_time_ms=response_time_ms,
                system_output=system_output,
                issues_found=[],
                recommendations=[],
            )

        except Exception as e:
            return StressTestResult(
                test_name=scenario.name,
                test_category=scenario.category.value,
                input_description=scenario.description[:200],
                outcome="CRASH",
                error_message=str(e),
            )

    # =========================================================================
    # Reporting
    # =========================================================================

    def _generate_aggregated_report(self) -> AggregatedReport:
        """Generate aggregated report from all results."""
        if not self.results:
            return AggregatedReport(total_scenarios=0)

        report = AggregatedReport(
            total_scenarios=len(self.results),
            scenario_results=self.results,
            stress_test_results=self.stress_results,
        )

        # Calculate averages
        scores = [r.overall_score for r in self.results if r.overall_score]
        report.average_overall_score = sum(scores) / len(scores) if scores else 0

        # Classification accuracy
        correct = sum(1 for r in self.results if r.classification_audit and r.classification_audit.is_correct)
        report.classification_accuracy = (correct / len(self.results)) * 100

        # Component averages
        input_scores = [r.input_quality_audit.overall_score * 2 for r in self.results if r.input_quality_audit]
        report.input_quality_average = sum(input_scores) / len(input_scores) if input_scores else 0

        context_scores = [r.context_audit.extraction_accuracy for r in self.results if r.context_audit]
        report.context_accuracy_average = sum(context_scores) / len(context_scores) if context_scores else 0

        payoff_scores = [r.payoff_audit.accuracy for r in self.results if r.payoff_audit]
        report.payoff_accuracy_average = sum(payoff_scores) / len(payoff_scores) if payoff_scores else 0

        solution_scores = [r.solution_audit.overall_score for r in self.results if r.solution_audit]
        report.solution_quality_average = sum(solution_scores) / len(solution_scores) if solution_scores else 0

        explanation_scores = [r.explanation_audit.overall_score for r in self.results if r.explanation_audit]
        report.explanation_clarity_average = sum(explanation_scores) / len(explanation_scores) if explanation_scores else 0

        # Priority counts
        for r in self.results:
            if r.priority == Priority.CRITICAL:
                report.critical_issues += 1
            elif r.priority == Priority.HIGH:
                report.high_priority_issues += 1
            elif r.priority == Priority.MEDIUM:
                report.medium_priority_issues += 1
            else:
                report.low_priority_issues += 1

        # Component scores summary
        report.component_scores = {
            "input_parsing": report.input_quality_average,
            "classification": report.classification_accuracy,
            "context_understanding": report.context_accuracy_average,
            "payoff_extraction": report.payoff_accuracy_average,
            "solution_quality": report.solution_quality_average,
            "explanation_clarity": report.explanation_clarity_average,
        }

        return report

    def save_results(self, filename: str | None = None) -> Path:
        """Save all results to JSON file."""
        if filename is None:
            filename = f"diagnostic_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        filepath = self.output_dir / filename

        report = self._generate_aggregated_report()

        output = {
            "timestamp": datetime.now().isoformat(),
            "total_scenarios": report.total_scenarios,
            "summary": {
                "average_overall_score": report.average_overall_score,
                "classification_accuracy": report.classification_accuracy,
                "component_scores": report.component_scores,
                "priority_counts": {
                    "critical": report.critical_issues,
                    "high": report.high_priority_issues,
                    "medium": report.medium_priority_issues,
                    "low": report.low_priority_issues,
                },
            },
            "scenarios": [r.to_dict() for r in self.results],
            "stress_tests": [
                {
                    "name": s.test_name,
                    "category": s.test_category,
                    "outcome": s.outcome,
                    "response_time_ms": s.response_time_ms,
                }
                for s in self.stress_results
            ],
        }

        with open(filepath, "w") as f:
            json.dump(output, f, indent=2)

        print(f"\nResults saved to: {filepath}")
        return filepath


# =========================================================================
# CLI Entry Point
# =========================================================================

async def main():
    """CLI entry point for running diagnostics."""
    import argparse

    parser = argparse.ArgumentParser(description="E2E Diagnostic Test Harness")
    parser.add_argument("--scenario", help="Run specific scenario by ID")
    parser.add_argument("--all", action="store_true", help="Run all scenarios")
    parser.add_argument("--stress", action="store_true", help="Run stress tests only")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--output", help="Output filename")

    args = parser.parse_args()

    harness = DiagnosticTestHarness(api_base_url=args.api_url)

    if args.scenario:
        result = await harness.run_scenario_by_id(args.scenario)
        if result:
            print(f"\nResult: {result.to_dict()}")
    elif args.stress:
        for scenario in ScenarioLoader.get_stress_test_scenarios():
            result = await harness._run_stress_test(scenario)
            harness.stress_results.append(result)
            print(f"  {scenario.name}: {result.outcome}")
    elif args.all:
        report = await harness.run_all_scenarios()
        print(f"\n\nFINAL REPORT:")
        print(f"  Total Scenarios: {report.total_scenarios}")
        print(f"  Average Score: {report.average_overall_score:.1f}/100")
        print(f"  Classification Accuracy: {report.classification_accuracy:.1f}%")
        print(f"\n  Component Scores:")
        for component, score in report.component_scores.items():
            print(f"    {component}: {score:.1f}")
    else:
        parser.print_help()
        return

    if args.output or args.all:
        harness.save_results(args.output)


if __name__ == "__main__":
    asyncio.run(main())
