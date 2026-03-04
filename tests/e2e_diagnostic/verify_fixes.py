#!/usr/bin/env python
"""
FINAL VERIFICATION SCRIPT - Payoff Extraction & Solution Quality Fixes

This is the final evaluation run before LLM integration planning.
Tests all scenarios with focus on previously failing game types.

Run with: python -m tests.e2e_diagnostic.verify_fixes

Requirements:
- Backend running at http://localhost:8000 with LLM/parsing configured.
- To avoid HTTP 429 (rate limit), set a higher analyze limit before running:
  e.g. RATE_LIMIT_ANALYZE=120/minute (default is 10/minute; this run sends 24+ requests).

Results will inform the LLM integration strategy for weak components.
"""

import asyncio
import sys
import json
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.e2e_diagnostic.harness import DiagnosticTestHarness
from tests.e2e_diagnostic.scenarios import ScenarioLoader
from tests.e2e_diagnostic.reporting import DiagnosticReporter


# Scenarios that previously had 0% payoff extraction (non-matrix games)
PAYOFF_PROBLEM_SCENARIOS = [
    "sequential_entry",        # entry_deterrence - game_tree
    "sequential_stackelberg",  # stackelberg - game_tree
    "signaling_job_market",    # job_market_signaling - game_tree
    "signaling_cheap_talk",    # cheap_talk
    "cooperative_cost_share",  # cost_sharing_game - shapley_breakdown
    "cooperative_voting",      # voting_game - shapley_breakdown
    "cooperative_coalition",   # coalition_game - shapley_breakdown
    "auction_first_price",     # first_price_auction - bid_strategy
]

# Scenarios that previously had 0% solution quality (solver bugs)
SOLUTION_PROBLEM_SCENARIOS = [
    "bargaining_nash",         # nash_bargaining - BATNA not used
    "sequential_stackelberg",  # stackelberg - context.actions empty
    "cooperative_cost_share",  # cost_sharing_game - coalition values
    "cooperative_voting",      # voting_game - voting power
    "cooperative_coalition",   # coalition_game - coalition extraction
    "auction_first_price",     # first_price_auction - bid equilibrium
]


async def run_full_verification():
    """Run full diagnostic evaluation - FINAL RUN before LLM integration planning."""
    harness = DiagnosticTestHarness(api_base_url="http://localhost:8000")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    print("=" * 70)
    print("FINAL VERIFICATION RUN - PRE-LLM INTEGRATION BASELINE")
    print("=" * 70)
    print(f"Timestamp: {timestamp}")
    print(f"Purpose: Establish baseline before LLM component integration")
    print()
    print("Note: Backend /analyze/ is rate-limited (default 10/min). To avoid 429,")
    print("      start the backend with RATE_LIMIT_ANALYZE=120/minute (or higher).")
    print()

    # Run all scenarios
    print("Running all standard scenarios...")
    report = await harness.run_all_scenarios(include_stress_tests=True)

    # Detailed results for problem scenarios
    print("\n" + "=" * 70)
    print("DETAILED ANALYSIS: PREVIOUSLY FAILING SCENARIOS")
    print("=" * 70)

    payoff_results = {}
    solution_results = {}

    for result in harness.results:
        scenario_id = result.scenario_id

        if scenario_id in PAYOFF_PROBLEM_SCENARIOS:
            payoff_results[scenario_id] = {
                "payoff_accuracy": result.payoff.accuracy,
                "game_type": result.classification.classified_as,
                "overall": result.overall_score,
            }

        if scenario_id in SOLUTION_PROBLEM_SCENARIOS:
            solution_results[scenario_id] = {
                "solution_score": result.solution.score,
                "game_type": result.classification.classified_as,
                "overall": result.overall_score,
            }

    print("\n--- Payoff Extraction (Previously 0%) ---")
    for sid, data in payoff_results.items():
        status = "FIXED" if data["payoff_accuracy"] > 20 else "STILL FAILING"
        print(f"  {sid}: {data['payoff_accuracy']}% [{status}] ({data['game_type']})")

    print("\n--- Solution Quality (Previously 0%) ---")
    for sid, data in solution_results.items():
        status = "FIXED" if data["solution_score"] > 20 else "STILL FAILING"
        print(f"  {sid}: {data['solution_score']:.1f}% [{status}] ({data['game_type']})")

    # Component breakdown
    print("\n" + "=" * 70)
    print("COMPONENT SCORES (FOR LLM INTEGRATION PLANNING)")
    print("=" * 70)

    components = {
        "input_parsing": [],
        "classification": [],
        "context_understanding": [],
        "payoff_extraction": [],
        "solution_quality": [],
        "explanation_clarity": [],
    }

    for result in harness.results:
        components["input_parsing"].append(result.input_quality.overall_score)
        components["classification"].append(100 if result.classification.is_correct else 0)
        components["context_understanding"].append(result.context.extraction_accuracy)
        components["payoff_extraction"].append(result.payoff.accuracy)
        components["solution_quality"].append(result.solution.score)
        components["explanation_clarity"].append(
            (result.explanation.clarity + result.explanation.accuracy + result.explanation.completeness) / 3
        )

    component_averages = {}
    for comp, scores in components.items():
        if scores:
            avg = sum(scores) / len(scores)
            component_averages[comp] = avg

            # Determine LLM integration priority
            if avg < 40:
                priority = "CRITICAL - LLM REPLACEMENT CANDIDATE"
            elif avg < 60:
                priority = "HIGH - LLM AUGMENTATION NEEDED"
            elif avg < 80:
                priority = "MEDIUM - LLM COMPLEMENT OPTIONAL"
            else:
                priority = "LOW - WORKING WELL"

            print(f"  {comp}: {avg:.1f}% --> {priority}")

    # Game type breakdown
    print("\n" + "=" * 70)
    print("SCORES BY GAME TYPE CATEGORY")
    print("=" * 70)

    category_scores = {}
    for result in harness.results:
        game_type = result.classification.classified_as
        if game_type not in category_scores:
            category_scores[game_type] = {
                "payoff": [],
                "solution": [],
                "overall": [],
            }
        category_scores[game_type]["payoff"].append(result.payoff.accuracy)
        category_scores[game_type]["solution"].append(result.solution.score)
        category_scores[game_type]["overall"].append(result.overall_score)

    print(f"\n{'Game Type':<30} {'Payoff':>10} {'Solution':>10} {'Overall':>10}")
    print("-" * 62)
    for gtype, scores in sorted(category_scores.items()):
        payoff_avg = sum(scores["payoff"]) / len(scores["payoff"]) if scores["payoff"] else 0
        solution_avg = sum(scores["solution"]) / len(scores["solution"]) if scores["solution"] else 0
        overall_avg = sum(scores["overall"]) / len(scores["overall"]) if scores["overall"] else 0
        print(f"{gtype:<30} {payoff_avg:>9.1f}% {solution_avg:>9.1f}% {overall_avg:>9.1f}")

    # Final summary
    print("\n" + "=" * 70)
    print("FINAL REPORT")
    print("=" * 70)
    print(f"Total Scenarios: {report.total_scenarios}")
    print(f"Average Score: {report.average_overall_score:.1f}/100")
    print(f"Classification Accuracy: {report.classification_accuracy:.1f}%")
    print("\nComponent Scores:")
    for component, score in report.component_scores.items():
        print(f"  {component}: {score:.1f}")

    # Stress test summary
    if harness.stress_results:
        print("\nStress Test Results:")
        outcomes = {}
        for sr in harness.stress_results:
            outcomes[sr.outcome] = outcomes.get(sr.outcome, 0) + 1
        for outcome, count in sorted(outcomes.items()):
            print(f"  {outcome}: {count}")

    # Save detailed results for LLM integration planning
    results_dir = Path("tests/e2e_diagnostic/results")
    results_dir.mkdir(parents=True, exist_ok=True)

    llm_planning_data = {
        "timestamp": timestamp,
        "total_scenarios": report.total_scenarios,
        "average_score": report.average_overall_score,
        "classification_accuracy": report.classification_accuracy,
        "component_scores": component_averages,
        "game_type_breakdown": {
            gtype: {
                "payoff_avg": sum(s["payoff"]) / len(s["payoff"]) if s["payoff"] else 0,
                "solution_avg": sum(s["solution"]) / len(s["solution"]) if s["solution"] else 0,
                "overall_avg": sum(s["overall"]) / len(s["overall"]) if s["overall"] else 0,
                "count": len(s["overall"]),
            }
            for gtype, s in category_scores.items()
        },
        "problem_scenarios": {
            "payoff_extraction": payoff_results,
            "solution_quality": solution_results,
        },
        "stress_test_outcomes": {sr.outcome: sum(1 for x in harness.stress_results if x.outcome == sr.outcome) for sr in harness.stress_results} if harness.stress_results else {},
        "llm_integration_candidates": {
            "critical_replace": [c for c, s in component_averages.items() if s < 40],
            "high_augment": [c for c, s in component_averages.items() if 40 <= s < 60],
            "medium_complement": [c for c, s in component_averages.items() if 60 <= s < 80],
            "low_working": [c for c, s in component_averages.items() if s >= 80],
        },
    }

    planning_file = results_dir / f"llm_integration_planning_{timestamp}.json"
    with open(planning_file, "w") as f:
        json.dump(llm_planning_data, f, indent=2)

    print(f"\nLLM Integration Planning Data saved to: {planning_file}")

    # Also save standard reports
    reporter = DiagnosticReporter(harness.results, harness.stress_results)
    reporter.save_full_report(str(results_dir))

    print("\n" + "=" * 70)
    print("NEXT STEP: Share these results to generate LLM Integration Plan")
    print("=" * 70)

    return llm_planning_data


async def run_quick_check():
    """Quick check of problem scenarios only (faster)."""
    harness = DiagnosticTestHarness(api_base_url="http://localhost:8000")

    all_problem = list(set(PAYOFF_PROBLEM_SCENARIOS + SOLUTION_PROBLEM_SCENARIOS))

    print("=" * 70)
    print("QUICK CHECK - PROBLEM SCENARIOS ONLY")
    print("=" * 70)
    print(f"Testing {len(all_problem)} previously failing scenarios...\n")

    results = []
    for scenario_id in all_problem:
        print(f"Testing: {scenario_id}...", end=" ", flush=True)
        result = await harness.run_scenario_by_id(scenario_id)
        if result:
            results.append(result)
            payoff_pct = result.payoff_audit.accuracy if result.payoff_audit else None
            solution_pct = result.solution_audit.overall_score if result.solution_audit else None
            print(f"Payoff: {payoff_pct}%, Solution: {solution_pct}%")
        else:
            print("FAILED")

    if results:
        payoff_vals = [r.payoff_audit.accuracy for r in results if r.payoff_audit]
        solution_vals = [r.solution_audit.overall_score for r in results if r.solution_audit]
        payoff_avg = sum(payoff_vals) / len(payoff_vals) if payoff_vals else 0
        solution_avg = sum(solution_vals) / len(solution_vals) if solution_vals else 0

        print("\n" + "-" * 40)
        print(f"Payoff Extraction Average: {payoff_avg:.1f}% (was ~0%)")
        print(f"Solution Quality Average: {solution_avg:.1f}% (was ~0%)")
        zeros = sum(1 for r in results if (r.payoff_audit and r.payoff_audit.accuracy == 0))
        print(f"Zeros remaining: {zeros}/{len(results)}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Final verification before LLM integration")
    parser.add_argument("--quick", action="store_true", help="Quick check of problem scenarios only")
    args = parser.parse_args()

    if args.quick:
        asyncio.run(run_quick_check())
    else:
        asyncio.run(run_full_verification())
