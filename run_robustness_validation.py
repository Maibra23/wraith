"""
LLM-driven robustness validation: 3 game types, full pipeline.
Uses plan scenarios; saves raw responses for report.
"""
import json
import os
import sys
import time

try:
    import requests
except ImportError:
    print("Install requests: pip install requests")
    sys.exit(1)

API_URL = os.environ.get("API_URL", "http://localhost:8000")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "robustness_validation_results.json")

SCENARIOS = [
    {
        "id": "test1_bargaining",
        "name": "Nash Bargaining - Patent Split",
        "expected_type": "nash_bargaining",
        "scenario": """Two business partners, Alex and Jordan, are negotiating how to split $100,000 from selling their jointly-owned patent. Alex has another buyer willing to pay $30,000 for his share alone. Jordan could license her portion independently for $25,000. If they can't agree, each takes their outside option. What's the fair split?""",
    },
    {
        "id": "test2_cooperative",
        "name": "Cooperative Game - Shapley Value Subscription",
        "expected_type": "cost_sharing",  # System classifies as cost_sharing_game (valid cooperative type)
        "scenario": """Three friends Maya, James, and Sam want to share a streaming subscription that costs $40/month. Maya values it at $20/month, James at $15/month, and Sam at $10/month. Together they'd get synergy value: Maya+James worth $35, Maya+Sam worth $30, James+Sam worth $25, and all three together worth $45. Use Shapley value to determine fair cost allocation.""",
    },
    {
        "id": "test3_auction",
        "name": "First-Price Auction - Government Contract",
        "expected_type": "first_price_auction",
        "scenario": """Four companies are bidding in a first-price sealed-bid auction for a government contract. TechCorp values the contract at $2 million, GlobalInc at $1.8 million, StartupX at $1.5 million, and LocalFirm at $1.2 million. Each submits one sealed bid; highest bidder wins and pays their bid. What should TechCorp bid?""",
    },
]


def run_test(entry):
    """Run one scenario; return dict with result and captured response (no binary)."""
    id_ = entry["id"]
    name = entry["name"]
    scenario = entry["scenario"].strip()
    expected_type = entry["expected_type"]

    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")

    start = time.time()
    try:
        r = requests.post(
            f"{API_URL}/analyze/",
            json={"scenario": scenario},
            timeout=300,
        )
        elapsed = time.time() - start
    except requests.Timeout:
        return {
            "id": id_,
            "name": name,
            "passed": False,
            "error": "Request timeout (300s)",
            "elapsed_sec": 300,
            "response": None,
        }
    except Exception as e:
        return {
            "id": id_,
            "name": name,
            "passed": False,
            "error": str(e),
            "elapsed_sec": 0,
            "response": None,
        }

    if r.status_code != 200:
        try:
            body = r.json()
            msg = body.get("detail") or body.get("error", {}).get("message", r.text[:200])
        except Exception:
            msg = r.text[:200]
        return {
            "id": id_,
            "name": name,
            "passed": False,
            "error": f"HTTP {r.status_code}: {msg}",
            "elapsed_sec": round(elapsed, 2),
            "response": None,
        }

    data = r.json()

    # Sanitize for JSON (no non-serializable)
    def sanitize(obj):
        if obj is None:
            return None
        if isinstance(obj, (str, int, float, bool)):
            return obj
        if isinstance(obj, dict):
            return {k: sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [sanitize(x) for x in obj]
        return str(obj)

    captured = {
        "analysis_id": data.get("analysis_id"),
        "classification": data.get("classification"),
        "solution": data.get("solution"),
        "explanation_summary": (data.get("explanation") or {}).get("summary", "")[:500],
        "explanation_action": (data.get("explanation") or {}).get("action", "")[:500],
        "warnings": data.get("warnings", []),
        "visualization_types": [v.get("type") for v in (data.get("visualization") or [])],
        "visualization_count": len(data.get("visualization") or []),
        "metadata": data.get("metadata"),
    }

    # Validations
    errors = []
    primary = (data.get("classification") or {}).get("primary_classification", "")
    if expected_type.lower() not in primary.lower():
        errors.append(f"Expected type containing '{expected_type}', got '{primary}'")
    conf = (data.get("classification") or {}).get("confidence", 0)
    if conf < 0.4:
        errors.append(f"Confidence too low: {conf}")
    sol = data.get("solution") or {}
    if not sol.get("recommended_strategy"):
        errors.append("Missing recommended_strategy")
    expl = data.get("explanation") or {}
    if not expl.get("summary") and not expl.get("action"):
        errors.append("Missing explanation summary and action")
    viz = data.get("visualization") or []
    if not viz:
        errors.append("No visualizations returned")

    passed = len(errors) == 0
    if errors:
        print("  [FAIL] " + "; ".join(errors))
    else:
        print("  [PASS]")
    print(f"  Classification: {primary} (confidence: {conf})")
    print(f"  Strategy: {(sol.get('recommended_strategy') or '')[:80]}...")
    print(f"  Warnings: {len(data.get('warnings') or [])}")
    print(f"  Visualizations: {[v.get('type') for v in viz]}")
    print(f"  Time: {elapsed:.2f}s")

    return {
        "id": id_,
        "name": name,
        "passed": passed,
        "errors": errors if not passed else [],
        "elapsed_sec": round(elapsed, 2),
        "response": sanitize(captured),
        "analysis_id": data.get("analysis_id"),
    }


def main():
    print("LLM-Driven Robustness Validation")
    print("API_URL =", API_URL)

    try:
        h = requests.get(f"{API_URL}/health", timeout=5)
        if h.status_code != 200:
            print("Backend unhealthy:", h.status_code)
            return 1
        print("Backend healthy:", h.json().get("status"))
    except Exception as e:
        print("Backend unreachable:", e)
        return 1

    results = []
    for entry in SCENARIOS:
        results.append(run_test(entry))

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump({"scenarios": results}, f, indent=2, ensure_ascii=False)

    print(f"\nResults saved to {OUTPUT_FILE}")
    passed = sum(1 for r in results if r["passed"])
    print(f"Summary: {passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
