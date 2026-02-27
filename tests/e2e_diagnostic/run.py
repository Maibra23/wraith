#!/usr/bin/env python
"""
CLI runner for E2E diagnostic testing.

Usage:
    python -m tests.e2e_diagnostic.run --scenario friends_helping
    python -m tests.e2e_diagnostic.run --all
    python -m tests.e2e_diagnostic.run --stress
    python -m tests.e2e_diagnostic.run --category classic_2x2
    python -m tests.e2e_diagnostic.run --load
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.e2e_diagnostic.harness import DiagnosticTestHarness
from tests.e2e_diagnostic.scenarios import ScenarioLoader, ScenarioCategory
from tests.e2e_diagnostic.stress_tests import StressTestSuite, StressTestCategory, LoadTestRunner
from tests.e2e_diagnostic.reporting import DiagnosticReporter, print_scenario_result


async def run_single_scenario(harness: DiagnosticTestHarness, scenario_id: str):
    """Run diagnostic on a single scenario."""
    result = await harness.run_scenario_by_id(scenario_id)
    if result:
        print_scenario_result(result)
    else:
        print(f"Scenario not found: {scenario_id}")
        print("\nAvailable scenarios:")
        for s in ScenarioLoader.get_all_scenarios()[:10]:
            print(f"  {s.id}: {s.name}")
        print("  ...")


async def run_all_scenarios(harness: DiagnosticTestHarness, include_stress: bool = True):
    """Run diagnostic on all scenarios."""
    report = await harness.run_all_scenarios(include_stress_tests=include_stress)

    print("\n" + "=" * 70)
    print("FINAL REPORT")
    print("=" * 70)
    print(f"Total Scenarios: {report.total_scenarios}")
    print(f"Average Score: {report.average_overall_score:.1f}/100")
    print(f"Classification Accuracy: {report.classification_accuracy:.1f}%")
    print("\nComponent Scores:")
    for component, score in report.component_scores.items():
        print(f"  {component}: {score:.1f}")

    # Generate reports
    reporter = DiagnosticReporter(harness.results, harness.stress_results)
    reporter.save_full_report("tests/e2e_diagnostic/results")


async def run_category(harness: DiagnosticTestHarness, category_name: str):
    """Run diagnostic on scenarios in a specific category."""
    try:
        category = ScenarioCategory[category_name.upper()]
    except KeyError:
        print(f"Unknown category: {category_name}")
        print("Available categories:")
        for cat in ScenarioCategory:
            print(f"  {cat.value}")
        return

    scenarios = ScenarioLoader.get_scenarios_by_category(category)
    print(f"\nRunning {len(scenarios)} scenarios in category: {category.value}")

    for scenario in scenarios:
        await harness.run_single_scenario(scenario)

    reporter = DiagnosticReporter(harness.results)
    print(reporter.generate_summary_report())


async def run_stress_tests(harness: DiagnosticTestHarness, category: str | None = None):
    """Run stress tests."""
    if category:
        try:
            cat = StressTestCategory[category.upper()]
            tests = StressTestSuite.get_tests_by_category(cat)
        except KeyError:
            print(f"Unknown stress test category: {category}")
            return
    else:
        tests = StressTestSuite.get_all_tests()

    print(f"\nRunning {len(tests)} stress tests...")

    for test in tests:
        print(f"\n  Testing: {test.name}")
        print(f"  Category: {test.category.value}")

        # Use harness to call API
        import httpx
        import time

        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=test.timeout_ms / 1000) as client:
                response = await client.post(
                    f"{harness.api_base_url.rstrip('/')}/analyze/",
                    json={"scenario": test.input_text},
                )
                elapsed = (time.time() - start) * 1000

                if response.status_code == 200:
                    result = response.json()
                    classification = result.get("classification", {})
                    print(f"    Result: {classification.get('primary_type', 'unknown')}")
                    print(f"    Time: {elapsed:.0f}ms")
                    print(f"    Status: PASS")
                else:
                    print(f"    Status: FAIL (HTTP {response.status_code})")
        except httpx.TimeoutException:
            print(f"    Status: TIMEOUT")
        except Exception as e:
            print(f"    Status: ERROR ({e})")


async def run_load_tests(api_url: str):
    """Run load tests."""
    runner = LoadTestRunner(api_base_url=api_url)
    results = await runner.run_all_load_tests()

    print("\n" + "=" * 70)
    print("LOAD TEST RESULTS")
    print("=" * 70)

    for r in results:
        status = "PASS" if r.get("passed") else "FAIL"
        print(f"\n{r['test_name']}: {status}")
        print(f"  Concurrent: {r['concurrent_requests']}")
        print(f"  Requests: {r.get('successful_requests', 0)}")
        print(f"  Errors: {r.get('errors', 0)}")
        if "latency_ms" in r:
            print(f"  P95: {r['latency_ms']['p95']:.0f}ms (target: {r['expected_p95_ms']}ms)")
            print(f"  Throughput: {r.get('throughput_rps', 0):.1f} req/s")


def list_scenarios():
    """List all available scenarios."""
    print("\n=== STANDARD SCENARIOS ===\n")
    for cat in ScenarioCategory:
        scenarios = ScenarioLoader.get_scenarios_by_category(cat)
        if scenarios and not cat.value.startswith("stress"):
            print(f"\n{cat.value.upper()}:")
            for s in scenarios:
                print(f"  {s.id}: {s.name}")

    print("\n=== STRESS TEST SCENARIOS ===\n")
    for cat in StressTestCategory:
        tests = StressTestSuite.get_tests_by_category(cat)
        if tests:
            print(f"\n{cat.value.upper()}:")
            for t in tests:
                print(f"  {t.name}: {t.description[:50]}...")


async def main():
    parser = argparse.ArgumentParser(
        description="E2E Diagnostic Test Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m tests.e2e_diagnostic.run --list
  python -m tests.e2e_diagnostic.run --scenario classic_pd_move
  python -m tests.e2e_diagnostic.run --category classic_2x2
  python -m tests.e2e_diagnostic.run --all
  python -m tests.e2e_diagnostic.run --stress
  python -m tests.e2e_diagnostic.run --stress-category ambiguity
  python -m tests.e2e_diagnostic.run --load
        """,
    )

    parser.add_argument("--scenario", "-s", help="Run specific scenario by ID")
    parser.add_argument("--category", "-c", help="Run all scenarios in category")
    parser.add_argument("--all", "-a", action="store_true", help="Run all scenarios")
    parser.add_argument("--stress", action="store_true", help="Run stress tests")
    parser.add_argument("--stress-category", help="Run stress tests in specific category")
    parser.add_argument("--load", action="store_true", help="Run load tests")
    parser.add_argument("--list", "-l", action="store_true", help="List all scenarios")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--no-stress", action="store_true", help="Skip stress tests when running all")

    args = parser.parse_args()

    if args.list:
        list_scenarios()
        return

    harness = DiagnosticTestHarness(api_base_url=args.api_url)

    if args.scenario:
        await run_single_scenario(harness, args.scenario)
    elif args.category:
        await run_category(harness, args.category)
    elif args.all:
        await run_all_scenarios(harness, include_stress=not args.no_stress)
    elif args.stress:
        await run_stress_tests(harness, args.stress_category)
    elif args.stress_category:
        await run_stress_tests(harness, args.stress_category)
    elif args.load:
        await run_load_tests(args.api_url)
    else:
        parser.print_help()


if __name__ == "__main__":
    asyncio.run(main())
