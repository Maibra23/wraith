"""
Reporting utilities for E2E diagnostic testing.

Generates human-readable reports and actionable improvement roadmaps.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import (
    ScenarioAuditResult,
    AggregatedReport,
    StressTestResult,
    Priority,
)


class DiagnosticReporter:
    """Generates reports from diagnostic test results."""

    def __init__(self, results: list[ScenarioAuditResult], stress_results: list[StressTestResult] | None = None):
        self.results = results
        self.stress_results = stress_results or []

    def generate_summary_report(self) -> str:
        """Generate a human-readable summary report."""
        lines = []
        lines.append("=" * 70)
        lines.append("E2E DIAGNOSTIC TEST REPORT")
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 70)

        # Overview
        lines.append("\n## OVERVIEW")
        lines.append(f"Total Scenarios Tested: {len(self.results)}")
        lines.append(f"Stress Tests Run: {len(self.stress_results)}")

        # Calculate metrics
        if self.results:
            avg_score = sum(r.overall_score for r in self.results) / len(self.results)
            correct_class = sum(1 for r in self.results if r.classification_audit and r.classification_audit.is_correct)
            class_accuracy = (correct_class / len(self.results)) * 100

            lines.append(f"\nAverage Overall Score: {avg_score:.1f}/100")
            lines.append(f"Classification Accuracy: {class_accuracy:.1f}%")

        # Priority breakdown
        lines.append("\n## PRIORITY BREAKDOWN")
        priorities = {p: 0 for p in Priority}
        for r in self.results:
            priorities[r.priority] += 1

        for priority, count in priorities.items():
            lines.append(f"  {priority.value.upper()}: {count}")

        # Classification results
        lines.append("\n## CLASSIFICATION RESULTS")
        lines.append("-" * 50)
        for r in self.results:
            if r.classification_audit:
                status = "CORRECT" if r.classification_audit.is_correct else "WRONG"
                lines.append(
                    f"  {r.scenario_name}: {status} "
                    f"(got: {r.classification_audit.classified_type}, "
                    f"expected: {r.classification_audit.expected_type})"
                )

        # Misclassifications detail
        misclassified = [r for r in self.results if r.classification_audit and not r.classification_audit.is_correct]
        if misclassified:
            lines.append("\n## MISCLASSIFICATIONS (Need Investigation)")
            lines.append("-" * 50)
            for r in misclassified:
                lines.append(f"\n### {r.scenario_name}")
                lines.append(f"  Expected: {r.classification_audit.expected_type}")
                lines.append(f"  Got: {r.classification_audit.classified_type}")
                lines.append(f"  Confidence: {r.classification_audit.confidence:.0%}")
                if r.classification_audit.signals.supporting:
                    lines.append(f"  Supporting Signals: {', '.join(r.classification_audit.signals.supporting[:3])}")
                if r.classification_audit.signals.contradicting:
                    lines.append(f"  Contradicting: {', '.join(r.classification_audit.signals.contradicting[:3])}")

        # Input quality issues
        lines.append("\n## INPUT QUALITY ISSUES")
        lines.append("-" * 50)
        low_quality = [r for r in self.results if r.input_quality_audit and r.input_quality_audit.overall_score < 30]
        if low_quality:
            for r in low_quality:
                lines.append(f"\n### {r.scenario_name} (Score: {r.input_quality_audit.overall_score}/50)")
                for issue in r.input_quality_audit.critical_issues[:3]:
                    lines.append(f"  - {issue}")
        else:
            lines.append("  No critical input quality issues found.")

        # Stress test results
        if self.stress_results:
            lines.append("\n## STRESS TEST RESULTS")
            lines.append("-" * 50)
            outcomes = {}
            for s in self.stress_results:
                outcomes[s.outcome] = outcomes.get(s.outcome, 0) + 1

            for outcome, count in outcomes.items():
                lines.append(f"  {outcome}: {count}")

            # List failures
            failures = [s for s in self.stress_results if s.outcome not in ("PASS", "GRACEFUL_FAIL")]
            if failures:
                lines.append("\n  Failures:")
                for f in failures:
                    lines.append(f"    - {f.test_name}: {f.outcome}")
                    if f.error_message:
                        lines.append(f"      Error: {f.error_message[:100]}")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)

    def generate_improvement_roadmap(self) -> str:
        """Generate prioritized improvement roadmap."""
        lines = []
        lines.append("=" * 70)
        lines.append("IMPROVEMENT ROADMAP")
        lines.append("=" * 70)

        # Quick wins (low effort, high impact)
        lines.append("\n## QUICK WINS (Implement First)")
        lines.append("-" * 50)

        quick_wins = []

        # Check for common issues
        if self.results:
            # Classification confusion patterns
            confusion_pairs = {}
            for r in self.results:
                if r.classification_audit and not r.classification_audit.is_correct:
                    pair = (r.classification_audit.expected_type, r.classification_audit.classified_type)
                    confusion_pairs[pair] = confusion_pairs.get(pair, 0) + 1

            for (expected, got), count in sorted(confusion_pairs.items(), key=lambda x: -x[1]):
                if count > 1:
                    quick_wins.append(
                        f"Add rule to distinguish {expected} from {got} ({count} instances)"
                    )

            # Input quality patterns
            dimension_issues = {}
            for r in self.results:
                if r.input_quality_audit:
                    for dim in r.input_quality_audit.dimensions:
                        if dim.score < 3:
                            dimension_issues[dim.name] = dimension_issues.get(dim.name, 0) + 1

            for dim, count in sorted(dimension_issues.items(), key=lambda x: -x[1])[:3]:
                quick_wins.append(
                    f"Improve {dim} extraction ({count} scenarios affected)"
                )

        if quick_wins:
            for i, win in enumerate(quick_wins[:5], 1):
                lines.append(f"  {i}. {win}")
        else:
            lines.append("  No quick wins identified - system performing well!")

        # Medium priority (classification rules)
        lines.append("\n## CLASSIFICATION IMPROVEMENTS")
        lines.append("-" * 50)

        class_improvements = []

        # Analyze missed rules
        for r in self.results:
            if r.classification_audit and r.classification_audit.missed_rules:
                for rule in r.classification_audit.missed_rules:
                    class_improvements.append(f"Add rule: {rule}")

        # Analyze low confidence correct classifications
        low_conf_correct = [
            r for r in self.results
            if r.classification_audit
            and r.classification_audit.is_correct
            and r.classification_audit.confidence < 0.7
        ]
        if low_conf_correct:
            class_improvements.append(
                f"Strengthen signals for {len(low_conf_correct)} scenarios with correct but low-confidence classifications"
            )

        if class_improvements:
            for improvement in class_improvements[:5]:
                lines.append(f"  - {improvement}")
        else:
            lines.append("  Classification system performing well.")

        # Payoff extraction improvements
        lines.append("\n## PAYOFF EXTRACTION IMPROVEMENTS")
        lines.append("-" * 50)

        payoff_issues = []
        for r in self.results:
            if r.payoff_audit and r.payoff_audit.accuracy < 70:
                for issue in r.payoff_audit.extraction_issues[:2]:
                    payoff_issues.append(f"{r.scenario_name}: {issue.issue}")

        if payoff_issues:
            for issue in payoff_issues[:5]:
                lines.append(f"  - {issue}")
        else:
            lines.append("  Payoff extraction performing well.")

        # Explanation improvements
        lines.append("\n## EXPLANATION CLARITY IMPROVEMENTS")
        lines.append("-" * 50)

        explanation_issues = []
        for r in self.results:
            if r.explanation_audit and r.explanation_audit.overall_score < 70:
                for issue in r.explanation_audit.issues[:2]:
                    explanation_issues.append(f"{r.scenario_name}: {issue}")

        if explanation_issues:
            for issue in explanation_issues[:5]:
                lines.append(f"  - {issue}")
        else:
            lines.append("  Explanations are clear and helpful.")

        # Stress test improvements
        if self.stress_results:
            lines.append("\n## ROBUSTNESS IMPROVEMENTS")
            lines.append("-" * 50)

            failures = [s for s in self.stress_results if s.outcome not in ("PASS", "GRACEFUL_FAIL")]
            if failures:
                for f in failures:
                    lines.append(f"  - Fix handling of {f.test_category}: {f.test_name}")
            else:
                lines.append("  System handles stress tests well.")

        lines.append("\n" + "=" * 70)
        return "\n".join(lines)

    def generate_confusion_matrix(self) -> dict[str, dict[str, int]]:
        """Generate confusion matrix for classification errors."""
        matrix: dict[str, dict[str, int]] = {}

        for r in self.results:
            if r.classification_audit:
                expected = r.classification_audit.expected_type
                classified = r.classification_audit.classified_type

                if expected not in matrix:
                    matrix[expected] = {}

                if classified not in matrix[expected]:
                    matrix[expected][classified] = 0

                matrix[expected][classified] += 1

        return matrix

    def generate_component_heatmap(self) -> dict[str, list[dict[str, Any]]]:
        """Generate component score heatmap data."""
        heatmap = {
            "input_quality": [],
            "classification": [],
            "context": [],
            "payoff": [],
            "solution": [],
            "explanation": [],
        }

        for r in self.results:
            if r.input_quality_audit:
                heatmap["input_quality"].append({
                    "scenario": r.scenario_name,
                    "score": r.input_quality_audit.overall_score * 2,  # Scale to 0-100
                })

            if r.classification_audit:
                heatmap["classification"].append({
                    "scenario": r.scenario_name,
                    "score": 100 if r.classification_audit.is_correct else 0,
                })

            if r.context_audit:
                heatmap["context"].append({
                    "scenario": r.scenario_name,
                    "score": r.context_audit.extraction_accuracy,
                })

            if r.payoff_audit:
                heatmap["payoff"].append({
                    "scenario": r.scenario_name,
                    "score": r.payoff_audit.accuracy,
                })

            if r.solution_audit:
                heatmap["solution"].append({
                    "scenario": r.scenario_name,
                    "score": r.solution_audit.overall_score,
                })

            if r.explanation_audit:
                heatmap["explanation"].append({
                    "scenario": r.scenario_name,
                    "score": r.explanation_audit.overall_score,
                })

        return heatmap

    def save_full_report(self, output_dir: str | Path) -> dict[str, Path]:
        """Save all report types to files."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        files = {}

        # Summary report
        summary_path = output_dir / f"summary_{timestamp}.txt"
        with open(summary_path, "w") as f:
            f.write(self.generate_summary_report())
        files["summary"] = summary_path

        # Improvement roadmap
        roadmap_path = output_dir / f"roadmap_{timestamp}.txt"
        with open(roadmap_path, "w") as f:
            f.write(self.generate_improvement_roadmap())
        files["roadmap"] = roadmap_path

        # Confusion matrix
        matrix_path = output_dir / f"confusion_matrix_{timestamp}.json"
        with open(matrix_path, "w") as f:
            json.dump(self.generate_confusion_matrix(), f, indent=2)
        files["confusion_matrix"] = matrix_path

        # Component heatmap
        heatmap_path = output_dir / f"component_heatmap_{timestamp}.json"
        with open(heatmap_path, "w") as f:
            json.dump(self.generate_component_heatmap(), f, indent=2)
        files["heatmap"] = heatmap_path

        # Raw results
        raw_path = output_dir / f"raw_results_{timestamp}.json"
        with open(raw_path, "w") as f:
            json.dump(
                {
                    "scenarios": [r.to_dict() for r in self.results],
                    "stress_tests": [
                        {
                            "name": s.test_name,
                            "category": s.test_category,
                            "outcome": s.outcome,
                            "response_time_ms": s.response_time_ms,
                            "issues": s.issues_found,
                        }
                        for s in self.stress_results
                    ],
                },
                f,
                indent=2,
            )
        files["raw"] = raw_path

        print(f"\nReports saved to {output_dir}:")
        for name, path in files.items():
            print(f"  {name}: {path.name}")

        return files


def print_scenario_result(result: ScenarioAuditResult) -> None:
    """Print a single scenario result in a readable format."""
    print(f"\n{'='*60}")
    print(f"Scenario: {result.scenario_name}")
    print(f"{'='*60}")

    print(f"\nOverall Score: {result.overall_score:.1f}/100")
    print(f"Priority: {result.priority.value.upper()}")

    if result.input_quality_audit:
        print(f"\nInput Quality: {result.input_quality_audit.overall_score}/50")
        if result.input_quality_audit.critical_issues:
            print("  Issues:")
            for issue in result.input_quality_audit.critical_issues[:3]:
                print(f"    - {issue}")

    if result.classification_audit:
        status = "CORRECT" if result.classification_audit.is_correct else "INCORRECT"
        print(f"\nClassification: {status}")
        print(f"  Classified as: {result.classification_audit.classified_type}")
        print(f"  Expected: {result.classification_audit.expected_type}")
        print(f"  Confidence: {result.classification_audit.confidence:.0%}")

    if result.context_audit:
        print(f"\nContext Understanding: {result.context_audit.extraction_accuracy}%")

    if result.payoff_audit:
        print(f"\nPayoff Extraction: {result.payoff_audit.accuracy}%")
        if result.payoff_audit.structure_analysis.relationship_pattern:
            print(f"  Pattern: {result.payoff_audit.structure_analysis.relationship_pattern}")

    if result.solution_audit:
        print(f"\nSolution Quality: {result.solution_audit.overall_score:.0f}%")

    if result.explanation_audit:
        print(f"\nExplanation Clarity: {result.explanation_audit.overall_score:.0f}%")

    if result.recommendations:
        print("\nTop Recommendations:")
        for rec in result.recommendations[:3]:
            print(f"  - [{rec.component}] {rec.suggestion}")
