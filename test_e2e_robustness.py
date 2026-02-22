"""
End-to-end robustness tests using actual LLM and backend.
Tests 3 different game types to verify system correctness after all changes.
"""

import requests
import json
import time
import sys

API_URL = "http://localhost:8000"

def test_scenario(name: str, scenario: str, expected_game_type: str, validations: dict) -> dict:
    """
    Run a scenario through the full pipeline and validate results.

    Args:
        name: Test name
        scenario: The scenario text to analyze
        expected_game_type: Expected game type classification
        validations: Dict of field paths to validate

    Returns:
        Dict with test results
    """
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")
    print(f"Scenario: {scenario[:100]}...")

    start = time.time()
    try:
        response = requests.post(
            f"{API_URL}/analyze/",
            json={"scenario": scenario},
            timeout=300
        )
        elapsed = time.time() - start

        if response.status_code != 200:
            print(f"  [FAIL] HTTP {response.status_code}: {response.text[:200]}")
            return {"name": name, "passed": False, "error": f"HTTP {response.status_code}"}

        data = response.json()

        # Print key results
        print(f"\n  Response Time: {elapsed:.2f}s")
        print(f"  Classification: {data.get('classification', {}).get('primary_classification', 'N/A')}")
        print(f"  Confidence: {data.get('classification', {}).get('confidence', 'N/A')}")
        print(f"  Reasoning: {data.get('classification', {}).get('reasoning', 'N/A')[:100]}...")

        # Check solution
        solution = data.get('solution', {})
        print(f"  Strategy: {solution.get('recommended_strategy', 'N/A')[:80]}...")
        print(f"  Outcome: {solution.get('expected_outcome', 'N/A')[:80]}...")

        # Check warnings
        warnings = data.get('warnings', [])
        if warnings:
            print(f"  Warnings ({len(warnings)}):")
            for w in warnings[:3]:
                print(f"    - {w[:80]}...")

        # Check visualizations
        viz = data.get('visualization', [])
        if viz:
            print(f"  Visualizations ({len(viz)}):")
            for v in viz[:3]:
                print(f"    - {v.get('type', 'N/A')}: {v.get('title', 'N/A')}")

        # Run validations
        errors = []

        # Check game type (API uses primary_classification, not game_type)
        actual_game_type = data.get('classification', {}).get('primary_classification', '')
        if expected_game_type and expected_game_type.lower() not in actual_game_type.lower():
            errors.append(f"Expected game type '{expected_game_type}' but got '{actual_game_type}'")

        # Check confidence threshold
        confidence = data.get('classification', {}).get('confidence', 0)
        if confidence < 0.5:
            errors.append(f"Confidence too low: {confidence}")

        # Check solution exists
        if not solution.get('recommended_strategy'):
            errors.append("No recommended strategy in solution")

        # Check explanation exists
        explanation = data.get('explanation', {})
        if not explanation.get('summary') and not explanation.get('action'):
            errors.append("No explanation summary or action")

        # Custom validations
        for field_path, expected in validations.items():
            parts = field_path.split('.')
            value = data
            for part in parts:
                if isinstance(value, dict):
                    value = value.get(part)
                elif isinstance(value, list) and part.isdigit():
                    value = value[int(part)] if len(value) > int(part) else None
                else:
                    value = None
                    break

            if expected == "exists":
                if value is None or value == "":
                    errors.append(f"Field '{field_path}' should exist but is missing")
            elif expected == "non_empty_list":
                if not isinstance(value, list) or len(value) == 0:
                    errors.append(f"Field '{field_path}' should be non-empty list")
            elif isinstance(expected, str) and value:
                if expected.lower() not in str(value).lower():
                    errors.append(f"Field '{field_path}' should contain '{expected}' but got '{str(value)[:50]}'")

        if errors:
            print(f"\n  [FAIL] Validation errors:")
            for e in errors:
                print(f"    - {e}")
            return {"name": name, "passed": False, "errors": errors, "data": data}

        print(f"\n  [PASS] All validations passed")
        return {"name": name, "passed": True, "data": data}

    except requests.Timeout:
        print(f"  [FAIL] Request timeout after 300s")
        return {"name": name, "passed": False, "error": "Timeout"}
    except Exception as e:
        print(f"  [FAIL] Exception: {e}")
        return {"name": name, "passed": False, "error": str(e)}


def main():
    print("\n" + "="*60)
    print("END-TO-END ROBUSTNESS TESTS")
    print("Testing 3 game types with actual LLM")
    print("="*60)

    # Check backend health
    try:
        health = requests.get(f"{API_URL}/health", timeout=5)
        if health.status_code != 200:
            print(f"Backend not healthy: {health.status_code}")
            return False
        print(f"Backend healthy: {health.json()}")
    except Exception as e:
        print(f"Cannot reach backend: {e}")
        return False

    tests = []

    # =========================================================================
    # TEST 1: Prisoner's Dilemma
    # Tests: Payoff structure analysis, PD classification, matrix visualization
    # =========================================================================
    tests.append(test_scenario(
        name="Prisoner's Dilemma - Friends Moving",
        scenario="""
        Two friends Alex and Jordan promised to help each other move apartments this weekend.
        If both show up to help, the moving goes smoothly and each saves $200 in moving costs.
        If one person shows up but the other skips, the helper wastes their whole day for nothing
        (loses $100 in time) while the skipper gets their stuff moved for free (gains $300).
        If both skip, they each have to hire movers at the last minute (loses $50 each).
        They can't communicate and must decide simultaneously whether to Show Up or Skip.
        """,
        expected_game_type="prisoner",
        validations={
            "solution.recommended_strategy": "exists",
            "solution.equilibrium.type": "exists",
            "visualization": "non_empty_list",
            "explanation.summary": "exists",
        }
    ))

    # =========================================================================
    # TEST 2: Nash Bargaining
    # Tests: BATNA handling, bargaining solver, surplus calculation
    # =========================================================================
    tests.append(test_scenario(
        name="Nash Bargaining - Salary Negotiation",
        scenario="""
        I'm negotiating my salary with TechStartup Inc.
        They value filling this engineering role at $120,000 in productivity gains.
        My BATNA is $85,000 - that's my current offer from another company.
        Their BATNA is $20,000 - the net value they'd get from hiring a contractor instead.
        The total surplus to negotiate is $120,000 - $85,000 - $20,000 = $15,000.
        We're negotiating through alternating offers over several rounds.
        What salary should I aim for?
        """,
        expected_game_type="bargaining",
        validations={
            "solution.recommended_strategy": "exists",
            "classification.confidence": "exists",
            "explanation.action": "exists",
        }
    ))

    # =========================================================================
    # TEST 3: Cooperative Game (Shapley Value)
    # Tests: Coalition parsing with player labels, Shapley computation
    # =========================================================================
    tests.append(test_scenario(
        name="Cooperative Game - Streaming Subscription",
        scenario="""
        Three roommates Maya, James, and Sam want to share a premium streaming subscription
        that costs $30 per month. They need to figure out how to split the cost fairly
        using Shapley value based on how much each values the service.

        Individual values: Maya values it at $25, James at $20, Sam at $15.
        Coalition values:
        - v(Maya) = $25, v(James) = $20, v(Sam) = $15
        - v(Maya,James) = $40, v(Maya,Sam) = $35, v(James,Sam) = $30
        - v(Maya,James,Sam) = $50 (grand coalition)

        The subscription costs $30, so there's $20 surplus to distribute.
        How should they split the $30 cost?
        """,
        expected_game_type="cost_sharing",
        validations={
            "solution.recommended_strategy": "exists",
            "classification.confidence": "exists",
            "explanation.summary": "exists",
        }
    ))

    # =========================================================================
    # TEST 4: First-Price Auction (bonus test)
    # Tests: Auction solver, bid shading, risk warnings
    # =========================================================================
    tests.append(test_scenario(
        name="First-Price Auction - Art Bidding",
        scenario="""
        Three bidders are competing in a first-price sealed-bid auction for a rare painting.
        This is a first-price auction where the highest bidder wins and pays their own bid.
        All bids are submitted simultaneously and secretly.

        The bidders and their private valuations are:
        - Bidder 1 (Collector A): valuation = $10,000
        - Bidder 2 (Collector B): valuation = $8,000
        - Bidder 3 (Collector C): valuation = $6,000

        Each bidder is risk-neutral and wants to maximize expected surplus.
        Surplus = (valuation - bid) if they win, or $0 if they lose.

        With n=3 bidders and uniform value distribution, the optimal bid formula is:
        b*(v) = v × (n-1)/n = v × 2/3

        What should each collector bid to maximize expected payoff?
        """,
        expected_game_type="auction",
        validations={
            "solution.recommended_strategy": "exists",
            "warnings": "non_empty_list",  # Should have risk-neutrality warning
        }
    ))

    # =========================================================================
    # Print Summary
    # =========================================================================
    print("\n" + "="*60)
    print("TEST SUMMARY")
    print("="*60)

    passed = sum(1 for t in tests if t["passed"])
    failed = len(tests) - passed

    for t in tests:
        status = "[PASS]" if t["passed"] else "[FAIL]"
        print(f"  {status} {t['name']}")
        if not t["passed"]:
            if "errors" in t:
                for e in t["errors"]:
                    print(f"         - {e}")
            elif "error" in t:
                print(f"         - {t['error']}")

    print(f"\nResults: {passed} passed, {failed} failed out of {len(tests)} tests")
    print("="*60)

    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
