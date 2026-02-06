"""Verification script for LLM client implementation.

Usage:
    python _verify_llm.py              # Full verification with HuggingFace
    python _verify_llm.py --ollama     # Test Ollama instead
    python _verify_llm.py --model X    # Test specific model
"""

import argparse
import asyncio
import sys
import time

from src.llm import (
    LLMConfig,
    LLMBase,
    QwenClient,
    HuggingFaceClient,
    get_llm_client,
    MODEL_REGISTRY,
    get_model_chain,
    get_primary_model,
)


async def verify_model_registry() -> list:
    """Verify model registry exports and configuration."""
    errors = []
    print("\n[1] Verifying Model Registry...")
    
    try:
        chain = get_model_chain()
        primary = get_primary_model()
        print(f"    Primary model: {primary}")
        print(f"    Model chain: {chain}")
        
        assert len(chain) >= 2, "Model chain should have at least 2 models"
        assert primary == chain[0], "Primary should be first in chain"
        print("    OK: Model registry configured correctly")
    except Exception as e:
        errors.append(f"Model registry: {e}")
        print(f"    FAIL: {e}")
    
    return errors


async def verify_hf_client_init() -> list:
    """Verify HuggingFace client initialization."""
    errors = []
    print("\n[2] Verifying HuggingFace Client initialization...")
    
    try:
        client = HuggingFaceClient()
        assert client._model_ids == get_model_chain(), "Model chain mismatch"
        assert client._current_model_idx == 0, "Should start at index 0"
        print(f"    OK: Client initialized with {len(client._model_ids)} models")
    except ValueError as e:
        if "HF_TOKEN" in str(e):
            errors.append("HF_TOKEN not set - set it in .env file")
            print(f"    FAIL: {e}")
        else:
            errors.append(f"Client init: {e}")
            print(f"    FAIL: {e}")
    except Exception as e:
        errors.append(f"Client init: {e}")
        print(f"    FAIL: {e}")
    
    return errors


async def verify_model_health(client, model_id: str) -> dict:
    """Test a single model's health and capabilities."""
    result = {
        "model": model_id,
        "health": False,
        "latency_ms": 0,
        "json_capable": False,
        "error": None,
    }
    
    start = time.time()
    try:
        # Simple completion test
        response = await asyncio.wait_for(
            client.complete(
                prompt="What is 2+2? Reply with just the number.",
                temperature=0.1,
                max_tokens=10,
            ),
            timeout=30.0,
        )
        elapsed = (time.time() - start) * 1000
        result["latency_ms"] = int(elapsed)
        
        if response and "4" in response:
            result["health"] = True
        else:
            result["health"] = True  # Got response, just not exact
            result["note"] = f"Response: {response[:50]}"
            
    except asyncio.TimeoutError:
        result["error"] = "Timeout (30s)"
    except Exception as e:
        result["error"] = str(e)[:100]
    
    return result


async def verify_json_output(client) -> list:
    """Verify JSON output capability."""
    errors = []
    print("\n[4] Verifying JSON output capability...")
    
    try:
        schema = {
            "type": "object",
            "properties": {
                "players": {"type": "array"},
                "game_type": {"type": "string"},
            }
        }
        result = await client.complete_json(
            prompt="Describe a simple 2-player game. Players are Alice and Bob. Game type is coordination.",
            schema=schema,
            temperature=0.1,
        )
        
        assert isinstance(result, dict), "Result should be a dict"
        print(f"    OK: Got valid JSON: {result}")
    except Exception as e:
        errors.append(f"JSON output: {e}")
        print(f"    FAIL: {e}")
    
    return errors


async def verify_game_theory_benchmark(client) -> list:
    """Run game theory benchmark tests."""
    errors = []
    print("\n[5] Running Game Theory Benchmark...")
    
    benchmarks = [
        {
            "name": "Prisoner's Dilemma",
            "prompt": """In a Prisoner's Dilemma game, two players can Cooperate or Defect.
If both cooperate: both get 3 points.
If both defect: both get 1 point.
If one defects while other cooperates: defector gets 5, cooperator gets 0.

What is the Nash equilibrium? Reply with just the strategy pair like "(Defect, Defect)" """,
            "expected": "defect",
        },
        {
            "name": "Zero-Sum Identification",
            "prompt": """Is Rock-Paper-Scissors a zero-sum game? Reply with just "Yes" or "No".""",
            "expected": "yes",
        },
    ]
    
    for bench in benchmarks:
        try:
            response = await client.complete(
                prompt=bench["prompt"],
                temperature=0.1,
                max_tokens=100,
            )
            
            if bench["expected"].lower() in response.lower():
                print(f"    OK: {bench['name']} - correct")
            else:
                print(f"    WARN: {bench['name']} - response: {response[:60]}")
        except Exception as e:
            errors.append(f"Benchmark {bench['name']}: {e}")
            print(f"    FAIL: {bench['name']} - {e}")
    
    return errors


async def main() -> int:
    parser = argparse.ArgumentParser(description="Verify LLM client implementation")
    parser.add_argument("--ollama", action="store_true", help="Test Ollama instead of HuggingFace")
    parser.add_argument("--model", type=str, help="Test specific model ID")
    args = parser.parse_args()
    
    print("=" * 60)
    print("LLM CLIENT VERIFICATION")
    print("=" * 60)
    
    errors = []
    
    # 1. Verify model registry
    errors.extend(await verify_model_registry())
    
    # 2. Check exports
    print("\n[1b] Checking module exports...")
    try:
        assert LLMConfig is not None, "LLMConfig not exported"
        assert LLMBase is not None, "LLMBase not exported"
        assert QwenClient is not None, "QwenClient not exported"
        assert HuggingFaceClient is not None, "HuggingFaceClient not exported"
        print("    OK: All core classes exported")
    except Exception as e:
        errors.append(f"Export check failed: {e}")
        print(f"    FAIL: {e}")
    
    # 2. Initialize appropriate client
    errors.extend(await verify_hf_client_init())
    
    print("\n[3] Creating LLM client...")
    try:
        if args.ollama:
            client = QwenClient()
            print("    Using: Ollama/QwenClient")
        else:
            client = HuggingFaceClient()
            print(f"    Using: HuggingFaceClient")
            print(f"    Models: {client._model_ids}")
    except Exception as e:
        errors.append(f"Client creation: {e}")
        print(f"    FAIL: {e}")
        # Continue with summary since we can't test further
        print("\n" + "=" * 60)
        print(f"VERIFICATION FAILED: {len(errors)} error(s)")
        for err in errors:
            print(f"  - {err}")
        return 1
    
    # 3. Test health check
    print("\n[3b] Testing health_check()...")
    try:
        start = time.time()
        healthy = await client.health_check()
        elapsed = (time.time() - start) * 1000
        if healthy:
            print(f"    OK: Health check passed ({int(elapsed)}ms)")
        else:
            errors.append("health_check returned False")
            print(f"    FAIL: health_check returned False")
    except Exception as e:
        errors.append(f"health_check: {e}")
        print(f"    FAIL: {e}")
    
    # 4. Test JSON output
    errors.extend(await verify_json_output(client))
    
    # 5. Test game theory benchmarks
    errors.extend(await verify_game_theory_benchmark(client))
    
    # 6. Test complete() 
    print("\n[6] Testing complete()...")
    try:
        start = time.time()
        response = await client.complete(
            prompt="Reply with exactly: HELLO",
            system_prompt="You are a test assistant. Follow instructions exactly.",
            temperature=0.1,
            max_tokens=20,
        )
        elapsed = (time.time() - start) * 1000
        print(f"    Response: {response[:100]}... ({int(elapsed)}ms)")
        if "HELLO" in response.upper():
            print("    OK: Got expected response")
        else:
            print("    WARN: Response doesn't contain HELLO but request succeeded")
    except Exception as e:
        errors.append(f"complete(): {e}")
        print(f"    FAIL: {e}")
    
    # 7. Test close()
    print("\n[7] Testing close()...")
    try:
        await client.close()
        print("    OK: Client closed")
    except Exception as e:
        errors.append(f"close(): {e}")
        print(f"    FAIL: {e}")
    
    # Summary
    print("\n" + "=" * 60)
    if errors:
        print(f"VERIFICATION FAILED: {len(errors)} error(s)")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("VERIFICATION PASSED: All tests successful")
        return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
