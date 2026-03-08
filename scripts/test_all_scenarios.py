#!/usr/bin/env python
"""
Run all scenarios in one go: 17 game-type tests (solver) + 8 real-example tests (full pipeline).
Shows progression [n/N] and running stats after each test. Saves results and stats to a JSON file.

Usage:
    python scripts/test_all_scenarios.py
    python scripts/test_all_scenarios.py --output results/my_run.json
"""

import argparse
import asyncio
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.src.game_theory.definitions import GameType
from backend.src.models.game import GameContext, Player
from backend.src.llm.local_provider import get_initialized_provider
from backend.src.llm.prompts.parse import ParsePrompt
from backend.src.llm.service import LLMService
from backend.src.solvers.factory import HybridSolverFactory
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.core.analyzer import Analyzer
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier
from backend.src.utils.session import SessionStore


# ---------- Game-type scenarios (17): same as test_all_game_types.py ----------
GAME_TYPE_SCENARIOS: Dict[str, Dict[str, Any]] = {
    "prisoners_dilemma": {
        "scenario": "Two suspects are interrogated separately. Each can Confess or Stay Silent. "
                    "If both stay silent: 1 year each. If both confess: 5 years each. "
                    "If one confesses and the other stays silent: confessor goes free, silent gets 10 years.",
        "game_type": GameType.PRISONERS_DILEMMA,
        "timing": "simultaneous",
        "actions": {"player_1": ["Confess", "Silent"], "player_2": ["Confess", "Silent"]},
    },
    "chicken": {
        "scenario": "Two drivers race toward each other. Each can Swerve or Drive Straight. "
                    "Both swerve: tie (0, 0). Both straight: crash (-10, -10). "
                    "One swerves, one straight: swerve loses face (-1), straight wins (+1).",
        "game_type": GameType.CHICKEN,
        "timing": "simultaneous",
        "actions": {"player_1": ["Swerve", "Straight"], "player_2": ["Swerve", "Straight"]},
    },
    "coordination": {
        "scenario": "Two friends want to meet. They can go to the Park or the Mall. "
                    "They get utility 10 if they meet, 0 if they don't.",
        "game_type": GameType.COORDINATION,
        "timing": "simultaneous",
        "actions": {"player_1": ["Park", "Mall"], "player_2": ["Park", "Mall"]},
    },
    "battle_of_sexes": {
        "scenario": "A couple wants to spend the evening together. He prefers Football, she prefers Opera. "
                    "Being together is worth 2, being at preferred event adds 1. Being alone is worth 0.",
        "game_type": GameType.BATTLE_OF_SEXES,
        "timing": "simultaneous",
        "actions": {"player_1": ["Football", "Opera"], "player_2": ["Football", "Opera"]},
    },
    "matching_pennies": {
        "scenario": "Two players each show a coin: Heads or Tails. "
                    "If coins match, Player 1 wins $1 from Player 2. If different, Player 2 wins $1 from Player 1.",
        "game_type": GameType.MATCHING_PENNIES,
        "timing": "simultaneous",
        "actions": {"player_1": ["Heads", "Tails"], "player_2": ["Heads", "Tails"]},
    },
    "nash_bargaining": {
        "scenario": "Employee negotiating salary with employer. Employee's current job pays $50,000. "
                    "The position is worth up to $100,000 to the employer. If no deal, employee keeps current job.",
        "game_type": GameType.NASH_BARGAINING,
        "timing": "sequential",
        "outside_options": {"player_1": 50000, "player_2": 0},
        "actions": {"player_1": ["Accept", "Reject"], "player_2": ["Offer"]},
    },
    "ultimatum_game": {
        "scenario": "Player 1 proposes how to split $100. Player 2 accepts or rejects. If rejected, both get nothing.",
        "game_type": GameType.ULTIMATUM_GAME,
        "timing": "sequential",
        "actions": {"player_1": ["Propose"], "player_2": ["Accept", "Reject"]},
    },
    "divide_dollar": {
        "scenario": "Two players simultaneously demand a share of $100. If demands total <= $100, each gets their demand.",
        "game_type": GameType.DIVIDE_DOLLAR,
        "timing": "simultaneous",
        "actions": {"player_1": ["Demand"], "player_2": ["Demand"]},
    },
    "stackelberg": {
        "scenario": "Firm A (leader) sets production quantity first. Firm B (follower) observes and responds.",
        "game_type": GameType.STACKELBERG,
        "timing": "sequential",
        "actions": {"player_1": ["High", "Low"], "player_2": ["High", "Low"]},
    },
    "entry_deterrence": {
        "scenario": "A potential entrant decides whether to Enter or Stay Out. If entry, incumbent Fights or Accommodates.",
        "game_type": GameType.ENTRY_DETERRENCE,
        "timing": "sequential",
        "actions": {"player_1": ["Enter", "Stay Out"], "player_2": ["Fight", "Accommodate"]},
    },
    "trust_game": {
        "scenario": "Investor has $10. Can send $0-$10 to Trustee. Amount triples. Trustee decides how much to return.",
        "game_type": GameType.TRUST_GAME,
        "timing": "sequential",
        "actions": {"player_1": ["Send", "Keep"], "player_2": ["Return", "Keep"]},
    },
    "centipede": {
        "scenario": "Two players alternate. Each turn, player can Take the pot or Pass. Pot grows each round.",
        "game_type": GameType.CENTIPEDE,
        "timing": "sequential",
        "actions": {"player_1": ["Take", "Pass"], "player_2": ["Take", "Pass"]},
    },
    "coalition_game": {
        "scenario": "Three companies can form partnerships. A alone $50M, B $30M, C $20M. A+B $60M, A+C $55M, B+C $40M. All $80M.",
        "game_type": GameType.COALITION_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Company A"),
            Player(id="player_2", label="Company B"),
            Player(id="player_3", label="Company C"),
        ],
        "actions": {},
    },
    "cost_sharing": {
        "scenario": "Three towns share an airport runway. Town A needs 1km, B 2km, C 3km. Cost $1M per km. How share $3M?",
        "game_type": GameType.COST_SHARING_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Town A"),
            Player(id="player_2", label="Town B"),
            Player(id="player_3", label="Town C"),
        ],
        "actions": {},
    },
    "voting_game": {
        "scenario": "Three shareholders vote. Player 1 has 50 shares, 2 has 30, 3 has 20. Majority wins. Voting power?",
        "game_type": GameType.VOTING_GAME,
        "timing": "simultaneous",
        "players": [
            Player(id="player_1", label="Large Shareholder"),
            Player(id="player_2", label="Medium Shareholder"),
            Player(id="player_3", label="Small Shareholder"),
        ],
        "actions": {},
    },
    "first_price_auction": {
        "scenario": "Two bidders, first-price auction. Bidder A values $100, B $80. Highest bidder wins, pays bid.",
        "game_type": GameType.FIRST_PRICE_AUCTION,
        "timing": "simultaneous",
        "outside_options": {"player_1": 100, "player_2": 80},
        "actions": {"player_1": ["Bid"], "player_2": ["Bid"]},
    },
    "second_price_auction": {
        "scenario": "Two bidders, Vickrey auction. Bidder A $100, B $80. Highest wins, pays second-highest bid.",
        "game_type": GameType.SECOND_PRICE_AUCTION,
        "timing": "simultaneous",
        "outside_options": {"player_1": 100, "player_2": 80},
        "actions": {"player_1": ["Bid"], "player_2": ["Bid"]},
    },
}


@dataclass
class OneResult:
    label: str
    kind: str  # "game_type" | "real_example"
    success: bool
    time_ms: float
    solver_type: str = ""
    verified: bool = False
    confidence: float = 0.0
    classification: Optional[str] = None
    error: Optional[str] = None


def make_context(config: Dict[str, Any]) -> GameContext:
    players = config.get("players", [
        Player(id="player_1", label="Player 1"),
        Player(id="player_2", label="Player 2"),
    ])
    return GameContext(
        raw_scenario=config["scenario"],
        players=players,
        actions=config.get("actions", {}),
        payoffs=[],
        timing=config.get("timing", "simultaneous"),
        information="complete",
        outside_options=config.get("outside_options"),
        constraints=[],
        confidence=0.9,
        ambiguities=[],
    )


def get_real_example_list() -> List[Tuple[str, str]]:
    out: List[Tuple[str, str]] = []
    for i, ex in enumerate(ParsePrompt.FEW_SHOT_EXAMPLES, start=1):
        s = ex.get("scenario", "").strip()
        if s:
            out.append((f"parse_ex_{i}", s))
    return out


def build_run_list() -> List[Tuple[str, str, Optional[Dict], Optional[str], Optional[str]]]:
    """Returns list of (label, kind, config_or_none, scenario_text_or_none, game_type_name_or_none)."""
    run_list: List[Tuple[str, str, Optional[Dict], Optional[str], Optional[str]]] = []
    for name, config in GAME_TYPE_SCENARIOS.items():
        run_list.append((name, "game_type", config, None, config["game_type"].value))
    for label, scenario_text in get_real_example_list():
        run_list.append((label, "real_example", None, scenario_text, None))
    return run_list


async def run_one(
    label: str,
    kind: str,
    config: Optional[Dict],
    scenario_text: Optional[str],
    factory: HybridSolverFactory,
    analyzer: Analyzer,
) -> OneResult:
    t0 = time.perf_counter()
    try:
        if kind == "game_type" and config is not None:
            ctx = make_context(config)
            result = await factory.solve(ctx, config["game_type"])
            elapsed = (time.perf_counter() - t0) * 1000
            solver_type = getattr(result.metadata, "solver_type", "unknown") if result.metadata else "unknown"
            verified = getattr(result.metadata, "verified", False) if result.metadata else False
            confidence = getattr(result.metadata, "confidence", 0.0) if result.metadata else 0.0
            return OneResult(
                label=label,
                kind="game_type",
                success=result.success,
                time_ms=elapsed,
                solver_type=solver_type,
                verified=verified,
                confidence=confidence,
                error=result.error_message if not result.success else None,
            )
        elif kind == "real_example" and scenario_text is not None:
            analysis = await analyzer.analyze(scenario_text)
            elapsed = (time.perf_counter() - t0) * 1000
            classification = None
            if analysis.classification:
                classification = analysis.classification.primary_classification or "unknown"
            verified = getattr(analysis.verification, "is_valid", False) if analysis.verification else False
            return OneResult(
                label=label,
                kind="real_example",
                success=analysis.success,
                time_ms=elapsed,
                solver_type="pipeline",
                verified=verified,
                confidence=0.85 if verified else 0.6,
                classification=classification,
                error=analysis.error_message if not analysis.success else None,
            )
    except Exception as e:
        elapsed = (time.perf_counter() - t0) * 1000
        return OneResult(
            label=label,
            kind=kind,
            success=False,
            time_ms=elapsed,
            solver_type="error",
            error=str(e),
        )
    return OneResult(label=label, kind=kind, success=False, time_ms=0, error="unknown")


def _result_to_dict(r: OneResult) -> Dict[str, Any]:
    return {
        "label": r.label,
        "kind": r.kind,
        "success": r.success,
        "time_ms": r.time_ms,
        "solver_type": r.solver_type,
        "verified": r.verified,
        "confidence": r.confidence,
        "classification": r.classification,
        "error": r.error,
    }


async def main() -> int:
    parser = argparse.ArgumentParser(description="Run all scenarios with progression, stats, and save results.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write results JSON here (default: results/test_all_scenarios_YYYYMMDD_HHMMSS.json)",
    )
    args = parser.parse_args()

    run_list = build_run_list()
    total = len(run_list)

    print("=" * 72)
    print("  ALL SCENARIOS — ONE RUN")
    print("  Game-type (17) + Real examples / full pipeline (8)")
    print("=" * 72)
    print(f"  Total: {total} scenarios")
    print()

    print("Loading model and analyzer...")
    provider = await get_initialized_provider()
    device = provider.get_inference_device()
    print(f"Model: {provider.active_model}")
    print(f"Inference: {device}\n")
    llm_solver = LLMSolver(provider)
    factory = HybridSolverFactory(llm_solver)
    analyzer = Analyzer(
        llm_service=LLMService(provider),
        solver_factory=factory,
        verifier=EquilibriumVerifier(),
        session_store=SessionStore(ttl_minutes=60),
    )
    print("-" * 72)

    results: List[OneResult] = []
    run_start = time.perf_counter()

    for idx, (label, kind, config, scenario_text, _) in enumerate(run_list, start=1):
        pad = " " * (2 - len(str(idx)))
        kind_tag = "gt" if kind == "game_type" else "re"
        print(f"[{pad}{idx}/{total}] {label:<24} ({kind_tag}) ", end="", flush=True)

        r = await run_one(label, kind, config, scenario_text, factory, analyzer)
        results.append(r)

        status = "PASS" if r.success else "FAIL"
        solver_short = "det" if r.solver_type == "deterministic" else ("llm" if r.solver_type == "llm_fallback" else r.solver_type[:3])
        ver = "Y" if r.verified else "n"
        print(f" {status} [{solver_short}] {ver} ({r.time_ms:.0f}ms)", end="")
        if r.classification:
            print(f"  [{r.classification}]", end="")
        print()

        passed_so_far = sum(1 for x in results if x.success)
        failed_so_far = len(results) - passed_so_far
        elapsed_s = time.perf_counter() - run_start
        avg_ms = sum(x.time_ms for x in results) / len(results)
        print(f"       >> Passed: {passed_so_far} | Failed: {failed_so_far} | Elapsed: {elapsed_s:.1f}s | Avg: {avg_ms:.0f}ms")

    elapsed_total = time.perf_counter() - run_start

    # ---------- Summary ----------
    print()
    print("=" * 72)
    print("  SUMMARY")
    print("=" * 72)

    game_type_results = [r for r in results if r.kind == "game_type"]
    real_results = [r for r in results if r.kind == "real_example"]

    categories = {
        "Matrix": ["prisoners_dilemma", "chicken", "coordination", "battle_of_sexes", "matching_pennies"],
        "Bargaining": ["nash_bargaining", "ultimatum_game", "divide_dollar"],
        "Sequential": ["stackelberg", "entry_deterrence", "trust_game", "centipede"],
        "Cooperative": ["coalition_game", "cost_sharing", "voting_game"],
        "Auctions": ["first_price_auction", "second_price_auction"],
    }

    for cat_name, names in categories.items():
        cat_r = [r for r in game_type_results if r.label in names]
        if not cat_r:
            continue
        p = sum(1 for r in cat_r if r.success)
        t = len(cat_r)
        det = sum(1 for r in cat_r if r.solver_type == "deterministic")
        llm = sum(1 for r in cat_r if r.solver_type == "llm_fallback")
        print(f"  {cat_name}: {p}/{t} passed  (DET: {det}, LLM: {llm})")

    if real_results:
        p_re = sum(1 for r in real_results if r.success)
        t_re = len(real_results)
        print(f"  Real examples (full pipeline): {p_re}/{t_re} passed")

    total_passed = sum(1 for r in results if r.success)
    det_total = sum(1 for r in results if r.solver_type == "deterministic")
    llm_total = sum(1 for r in results if r.solver_type == "llm_fallback")
    pipeline_total = sum(1 for r in results if r.solver_type == "pipeline")
    verified_total = sum(1 for r in results if r.verified)
    avg_conf = sum(r.confidence for r in results) / len(results) if results else 0

    print()
    print("  Overall:")
    print(f"    Passed:    {total_passed}/{total}")
    print(f"    Failed:    {total - total_passed}/{total}")
    print(f"    Deterministic: {det_total}  |  LLM fallback: {llm_total}  |  Full pipeline: {pipeline_total}")
    print(f"    Verified:  {verified_total}/{total}")
    print(f"    Avg confidence: {avg_conf:.2f}")
    print(f"    Total time: {elapsed_total:.1f}s")
    print("=" * 72)

    failed = [r for r in results if not r.success]
    if failed:
        print("\n  Failed:")
        for r in failed:
            print(f"    - {r.label}: {r.error or 'no message'}")

    # ---------- Save results and stats ----------
    out_path = args.output
    if out_path is None:
        results_dir = Path(__file__).parent.parent / "results"
        results_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = results_dir / f"test_all_scenarios_{ts}.json"

    by_category = {}
    for cat_name, names in categories.items():
        cat_r = [r for r in game_type_results if r.label in names]
        if not cat_r:
            continue
        p = sum(1 for r in cat_r if r.success)
        t = len(cat_r)
        by_category[cat_name] = {"passed": p, "total": t}

    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "total": total,
        "elapsed_seconds": round(elapsed_total, 2),
        "summary": {
            "passed": total_passed,
            "failed": total - total_passed,
            "deterministic": det_total,
            "llm_fallback": llm_total,
            "full_pipeline": pipeline_total,
            "verified": verified_total,
            "avg_confidence": round(avg_conf, 2),
        },
        "by_category": by_category,
        "real_examples": {"passed": sum(1 for r in real_results if r.success), "total": len(real_results)} if real_results else None,
        "results": [_result_to_dict(r) for r in results],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"\n  Results saved to: {out_path}")

    await provider.close()
    return 0 if total_passed == total else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
