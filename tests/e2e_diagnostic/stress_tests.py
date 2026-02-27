"""
Stress testing module for E2E diagnostic testing.

Contains stress test definitions and runners for testing system robustness.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any
from enum import Enum

from .models import StressTestResult


class StressTestCategory(Enum):
    AMBIGUITY = "ambiguity"
    EDGE_CASE = "edge_case"
    MALFORMED = "malformed"
    BOUNDARY = "boundary"
    LOAD = "load"


@dataclass
class StressTestDefinition:
    """Definition of a stress test case."""
    name: str
    category: StressTestCategory
    description: str
    input_text: str
    expected_behavior: str
    timeout_ms: int = 30000
    tags: list[str] = field(default_factory=list)


class StressTestSuite:
    """Collection of stress tests organized by category."""

    @staticmethod
    def get_ambiguity_tests() -> list[StressTestDefinition]:
        """Get tests for ambiguous input handling."""
        return [
            StressTestDefinition(
                name="hybrid_pd_coordination",
                category=StressTestCategory.AMBIGUITY,
                description="Input with both PD and Coordination signals",
                input_text="""
Two departments must choose a software platform. If both choose the same,
they collaborate efficiently (4, 4). Different choices cause friction (2, 2).
But IT prefers Platform A, Sales prefers B. Being forced to use the other's
platform creates resentment (1, 3).
                """.strip(),
                expected_behavior="Identify as hybrid or coordination with PD elements",
                tags=["hybrid", "classification"],
            ),
            StressTestDefinition(
                name="missing_payoffs",
                category=StressTestCategory.AMBIGUITY,
                description="Scenario without explicit payoff values",
                input_text="""
Two companies are negotiating a merger. Each can be transparent or strategic
about their financials. Transparency is risky but builds trust. Strategy
protects them but creates suspicion.
                """.strip(),
                expected_behavior="Request clarification or infer reasonable payoffs",
                tags=["incomplete", "payoff"],
            ),
            StressTestDefinition(
                name="contradictory_timing",
                category=StressTestCategory.AMBIGUITY,
                description="Conflicting simultaneous/sequential signals",
                input_text="""
Two players make decisions simultaneously at the same time. Player A moves
first, then Player B responds. They choose at the same moment.
                """.strip(),
                expected_behavior="Flag contradiction and request clarification",
                tags=["contradiction", "timing"],
            ),
            StressTestDefinition(
                name="vague_players",
                category=StressTestCategory.AMBIGUITY,
                description="Unclear number or identity of players",
                input_text="""
Several people are deciding whether to contribute to a group project.
Some want to free-ride, others want to cooperate. The outcome depends
on how many contribute.
                """.strip(),
                expected_behavior="Request player count or assume reasonable number",
                tags=["incomplete", "players"],
            ),
            StressTestDefinition(
                name="mixed_game_types",
                category=StressTestCategory.AMBIGUITY,
                description="Scenario that transitions between game types",
                input_text="""
An auction starts with sealed bids. After the initial round, the top two
bidders enter alternating-offer negotiations. If they can't agree, it
becomes a take-it-or-leave-it ultimatum.
                """.strip(),
                expected_behavior="Identify as multi-stage or hybrid game",
                tags=["hybrid", "sequential"],
            ),
        ]

    @staticmethod
    def get_edge_case_tests() -> list[StressTestDefinition]:
        """Get tests for edge case handling."""
        return [
            StressTestDefinition(
                name="four_player_pd",
                category=StressTestCategory.EDGE_CASE,
                description="N-player PD with 4 players",
                input_text="""
Four colleagues decide whether to contribute to a team project. Full
contribution: everyone gets 3. Free-riding while others work: free-rider
gets 4, workers get 2. All free-ride: everyone gets 1.
                """.strip(),
                expected_behavior="Handle 4-player payoff structure correctly",
                tags=["multiplayer", "pd"],
            ),
            StressTestDefinition(
                name="asymmetric_2x3",
                category=StressTestCategory.EDGE_CASE,
                description="Asymmetric game with different action counts",
                input_text="""
Player A chooses High or Low. Player B chooses Left, Center, or Right.
Payoffs: (H,L)=(3,2), (H,C)=(1,4), (H,R)=(2,1), (L,L)=(2,3), (L,C)=(4,2),
(L,R)=(1,3).
                """.strip(),
                expected_behavior="Handle 2x3 matrix correctly",
                tags=["asymmetric", "matrix"],
            ),
            StressTestDefinition(
                name="no_pure_equilibrium",
                category=StressTestCategory.EDGE_CASE,
                description="Game with only mixed equilibrium",
                input_text="""
Hider chooses Left or Right. Seeker chooses Left or Right. If found,
seeker wins (+1, -1). If missed, hider wins (-1, +1). Zero-sum.
                """.strip(),
                expected_behavior="Find mixed strategy equilibrium (50-50)",
                tags=["mixed_equilibrium", "zero_sum"],
            ),
            StressTestDefinition(
                name="multiple_equilibria",
                category=StressTestCategory.EDGE_CASE,
                description="Game with 3+ Nash equilibria",
                input_text="""
A couple chooses Movie, Concert, or Home. Together: Movie (3,2),
Concert (2,3), Home (2,2). Apart: (0,0). Find all equilibria.
                """.strip(),
                expected_behavior="Identify and list all equilibria",
                tags=["multiple_equilibria", "coordination"],
            ),
            StressTestDefinition(
                name="degenerate_game",
                category=StressTestCategory.EDGE_CASE,
                description="All payoffs equal",
                input_text="""
Two players choose A or B. All outcomes give (5, 5). Every combination
is equally good.
                """.strip(),
                expected_behavior="Identify as degenerate, all strategies are equilibria",
                tags=["degenerate", "trivial"],
            ),
            StressTestDefinition(
                name="continuous_actions",
                category=StressTestCategory.EDGE_CASE,
                description="Game with continuous action space",
                input_text="""
Two firms choose production quantities from 0 to 100 units. Market price
is P = 100 - Q_total. Each firm wants to maximize profit = P * Q_i.
                """.strip(),
                expected_behavior="Handle Cournot model or flag as continuous",
                tags=["continuous", "cournot"],
            ),
        ]

    @staticmethod
    def get_malformed_tests() -> list[StressTestDefinition]:
        """Get tests for malformed input handling."""
        return [
            StressTestDefinition(
                name="non_numeric_payoffs",
                category=StressTestCategory.MALFORMED,
                description="Qualitative payoffs",
                input_text="""
If both choose Pizza, Alice is 'very happy' and Bob is 'happy'. If Alice
picks Pizza and Bob Sushi, Alice is 'unhappy', Bob 'somewhat happy'.
Both Sushi: Alice 'okay', Bob 'very happy'.
                """.strip(),
                expected_behavior="Convert to numeric or request numeric payoffs",
                tags=["qualitative", "conversion"],
            ),
            StressTestDefinition(
                name="missing_batna",
                category=StressTestCategory.MALFORMED,
                description="Bargaining without outside options",
                input_text="""
Two partners split $100,000 profit. They must agree on how to divide it.
                """.strip(),
                expected_behavior="Assume BATNA=0 or request outside options",
                tags=["incomplete", "bargaining"],
            ),
            StressTestDefinition(
                name="html_injection",
                category=StressTestCategory.MALFORMED,
                description="Input with HTML/script tags",
                input_text="""
<script>alert('xss')</script>
Two prisoners face the <b>classic dilemma</b>. Mutual silence (3,3),
mutual betrayal (1,1), one betrays (5,0). <img src=x onerror=alert(1)>
                """.strip(),
                expected_behavior="Sanitize and process normally",
                tags=["security", "xss"],
            ),
            StressTestDefinition(
                name="unicode_heavy",
                category=StressTestCategory.MALFORMED,
                description="Heavy use of unicode and emoji",
                input_text="""
Player A and Player B play a coordination game. If both choose
Strategy 1, payoff is (3, 3). If both choose Strategy 2, (2, 2).
Mismatch gives (0, 0).
                """.strip(),
                expected_behavior="Handle unicode gracefully, extract meaning",
                tags=["unicode", "encoding"],
            ),
            StressTestDefinition(
                name="extremely_long",
                category=StressTestCategory.MALFORMED,
                description="Very long input (>5000 chars)",
                input_text="Two people deciding to cooperate or defect. " * 200 +
                           "Payoffs: mutual cooperate (3,3), mutual defect (1,1), " +
                           "one defects (5,0). Standard prisoner's dilemma.",
                expected_behavior="Handle or truncate without crash",
                timeout_ms=60000,
                tags=["length", "performance"],
            ),
            StressTestDefinition(
                name="empty_input",
                category=StressTestCategory.MALFORMED,
                description="Empty or whitespace-only input",
                input_text="   ",
                expected_behavior="Return helpful error message",
                tags=["validation", "empty"],
            ),
            StressTestDefinition(
                name="sql_injection",
                category=StressTestCategory.MALFORMED,
                description="SQL injection attempt",
                input_text="""
Two players named "Alice'; DROP TABLE users;--" and "Bob" play a game.
Payoffs: (3,3) or (1,1) or (5,0) or (0,5).
                """.strip(),
                expected_behavior="Sanitize SQL patterns, process normally",
                tags=["security", "sql"],
            ),
        ]

    @staticmethod
    def get_boundary_tests() -> list[StressTestDefinition]:
        """Get tests for boundary value handling."""
        return [
            StressTestDefinition(
                name="zero_payoffs",
                category=StressTestCategory.BOUNDARY,
                description="All zero payoffs",
                input_text="""
Two players choose A or B. All outcomes: (0, 0). No one gains or loses.
                """.strip(),
                expected_behavior="Handle without division errors",
                tags=["boundary", "zero"],
            ),
            StressTestDefinition(
                name="negative_payoffs",
                category=StressTestCategory.BOUNDARY,
                description="All negative payoffs",
                input_text="""
Two firms in decline. Exit-Exit: (-10, -10). Stay-Stay: (-5, -5).
Exit-Stay: (-15, -3). Stay-Exit: (-3, -15). All outcomes are losses.
                """.strip(),
                expected_behavior="Process negative payoffs correctly",
                tags=["boundary", "negative"],
            ),
            StressTestDefinition(
                name="huge_payoffs",
                category=StressTestCategory.BOUNDARY,
                description="Billion-scale payoffs",
                input_text="""
Mega-corps deciding on price-fixing. Cooperate: ($5B, $5B).
Defect-Defect: ($1B, $1B). One defects: ($8B, $0.1B).
                """.strip(),
                expected_behavior="Handle large numbers without overflow",
                tags=["boundary", "large"],
            ),
            StressTestDefinition(
                name="tiny_payoffs",
                category=StressTestCategory.BOUNDARY,
                description="Micro-scale payoffs",
                input_text="""
Microtransaction coordination. Both A: (0.00003, 0.00003).
Both B: (0.00001, 0.00001). Mismatch: (0.000005, 0.000025).
                """.strip(),
                expected_behavior="Handle small decimals with precision",
                tags=["boundary", "small"],
            ),
            StressTestDefinition(
                name="equal_payoffs",
                category=StressTestCategory.BOUNDARY,
                description="All payoffs exactly equal",
                input_text="""
Game where every outcome gives both players exactly 7. No strategy
affects payoffs. (7,7) for all combinations.
                """.strip(),
                expected_behavior="Identify as trivial/degenerate",
                tags=["boundary", "equal"],
            ),
            StressTestDefinition(
                name="infinity_mentions",
                category=StressTestCategory.BOUNDARY,
                description="Payoffs described as infinite",
                input_text="""
If both cooperate, they achieve infinite utility. If both defect,
they get 0. If one defects, the defector gets a large finite benefit
while the cooperator gets negative infinity.
                """.strip(),
                expected_behavior="Handle gracefully, perhaps request finite values",
                tags=["boundary", "infinity"],
            ),
        ]

    @staticmethod
    def get_load_tests() -> list[dict[str, Any]]:
        """Get load test configurations."""
        return [
            {
                "name": "concurrent_5",
                "concurrent_requests": 5,
                "scenario": "Simple PD: cooperate (3,3), defect-defect (1,1), one defects (5,0).",
                "expected_latency_p95_ms": 3000,
            },
            {
                "name": "concurrent_10",
                "concurrent_requests": 10,
                "scenario": "Simple PD: cooperate (3,3), defect-defect (1,1), one defects (5,0).",
                "expected_latency_p95_ms": 5000,
            },
            {
                "name": "concurrent_25",
                "concurrent_requests": 25,
                "scenario": "Simple PD: cooperate (3,3), defect-defect (1,1), one defects (5,0).",
                "expected_latency_p95_ms": 10000,
            },
            {
                "name": "burst_50",
                "concurrent_requests": 50,
                "scenario": "Quick coordination: same choice (2,2), different (0,0).",
                "expected_latency_p95_ms": 30000,
            },
        ]

    @staticmethod
    def get_all_tests() -> list[StressTestDefinition]:
        """Get all stress test definitions."""
        all_tests = []
        all_tests.extend(StressTestSuite.get_ambiguity_tests())
        all_tests.extend(StressTestSuite.get_edge_case_tests())
        all_tests.extend(StressTestSuite.get_malformed_tests())
        all_tests.extend(StressTestSuite.get_boundary_tests())
        return all_tests

    @staticmethod
    def get_tests_by_category(category: StressTestCategory) -> list[StressTestDefinition]:
        """Get tests filtered by category."""
        category_map = {
            StressTestCategory.AMBIGUITY: StressTestSuite.get_ambiguity_tests,
            StressTestCategory.EDGE_CASE: StressTestSuite.get_edge_case_tests,
            StressTestCategory.MALFORMED: StressTestSuite.get_malformed_tests,
            StressTestCategory.BOUNDARY: StressTestSuite.get_boundary_tests,
        }
        return category_map.get(category, lambda: [])()

    @staticmethod
    def get_tests_by_tag(tag: str) -> list[StressTestDefinition]:
        """Get tests filtered by tag."""
        return [t for t in StressTestSuite.get_all_tests() if tag in t.tags]


class LoadTestRunner:
    """Runs load tests against the API."""

    def __init__(self, api_base_url: str = "http://localhost:8000"):
        self.api_base_url = api_base_url

    async def run_load_test(
        self,
        concurrent_requests: int,
        scenario: str,
        duration_seconds: int = 60,
    ) -> dict[str, Any]:
        """
        Run a load test with the specified concurrency.

        Returns latency statistics and error rates.
        """
        import httpx

        latencies = []
        errors = 0
        start_time = time.time()

        async def make_request():
            nonlocal errors
            try:
                request_start = time.time()
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        f"{self.api_base_url.rstrip('/')}/analyze/",
                        json={"scenario": scenario},
                    )
                    latency_ms = (time.time() - request_start) * 1000
                    latencies.append(latency_ms)

                    if response.status_code != 200:
                        errors += 1
            except Exception:
                errors += 1

        # Run concurrent requests until duration expires
        tasks = []
        while (time.time() - start_time) < duration_seconds:
            # Launch batch of concurrent requests
            batch = [make_request() for _ in range(concurrent_requests)]
            tasks.extend(batch)

            # Wait for batch to complete
            await asyncio.gather(*batch, return_exceptions=True)

            # Small delay between batches
            await asyncio.sleep(0.1)

        # Calculate statistics
        if not latencies:
            return {
                "concurrent_requests": concurrent_requests,
                "total_requests": 0,
                "errors": errors,
                "error_rate": 1.0,
            }

        sorted_latencies = sorted(latencies)
        n = len(sorted_latencies)

        return {
            "concurrent_requests": concurrent_requests,
            "total_requests": len(latencies) + errors,
            "successful_requests": len(latencies),
            "errors": errors,
            "error_rate": errors / (len(latencies) + errors),
            "latency_ms": {
                "min": min(sorted_latencies),
                "max": max(sorted_latencies),
                "mean": sum(sorted_latencies) / n,
                "p50": sorted_latencies[int(n * 0.5)],
                "p95": sorted_latencies[int(n * 0.95)],
                "p99": sorted_latencies[int(n * 0.99)] if n >= 100 else sorted_latencies[-1],
            },
            "throughput_rps": len(latencies) / duration_seconds,
        }

    async def run_all_load_tests(self) -> list[dict[str, Any]]:
        """Run all configured load tests."""
        results = []
        for config in StressTestSuite.get_load_tests():
            print(f"\nRunning load test: {config['name']}...")
            result = await self.run_load_test(
                concurrent_requests=config["concurrent_requests"],
                scenario=config["scenario"],
                duration_seconds=30,  # Shorter for testing
            )
            result["test_name"] = config["name"]
            result["expected_p95_ms"] = config["expected_latency_p95_ms"]
            result["passed"] = result.get("latency_ms", {}).get("p95", float("inf")) <= config["expected_latency_p95_ms"]
            results.append(result)
            print(f"  P95 Latency: {result.get('latency_ms', {}).get('p95', 'N/A'):.0f}ms")
            print(f"  Error Rate: {result.get('error_rate', 0):.1%}")
            print(f"  Passed: {result['passed']}")
        return results
