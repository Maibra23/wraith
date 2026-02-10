"""Test direct LLM inference without the full API stack."""

import os
import sys
import time

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()

from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.llm.config import get_config
import asyncio


async def test_simple_completion():
    print("=" * 60)
    print("Testing direct LLM inference")
    print("=" * 60)
    
    config = get_config()
    print(f"\nConfig:")
    print(f"  Model Dir: {config.model_dir}")
    print(f"  Primary Model: {config.primary_model}")
    print(f"  n_ctx: {config.n_ctx}")
    print(f"  n_gpu_layers: {config.n_gpu_layers}")
    print(f"  inference_timeout: {config.inference_timeout_seconds}s")
    
    provider = LocalLLMProvider(config)
    
    print("\nInitializing provider...")
    start = time.time()
    ok = await provider.initialize()
    load_time = time.time() - start
    print(f"  Initialized in {load_time:.2f}s: {ok}")
    print(f"  Active model: {provider.active_model}")
    
    # Test 1: Very simple completion
    print("\n--- Test 1: Simple completion ---")
    prompt = "Say hello in exactly 3 words."
    print(f"Prompt: {prompt}")
    
    start = time.time()
    try:
        result = await provider.complete(prompt, max_tokens=20, temperature=0.1)
        elapsed = time.time() - start
        print(f"Response ({elapsed:.2f}s): {result}")
    except Exception as e:
        elapsed = time.time() - start
        print(f"ERROR ({elapsed:.2f}s): {e}")
    
    # Test 2: JSON completion
    print("\n--- Test 2: JSON completion ---")
    prompt = "List 2 fruits."
    schema = {"type": "object", "properties": {"fruits": {"type": "array"}}}
    print(f"Prompt: {prompt}")
    
    start = time.time()
    try:
        result = await provider.complete_json(prompt, schema, temperature=0.1)
        elapsed = time.time() - start
        print(f"Response ({elapsed:.2f}s): {result}")
    except Exception as e:
        elapsed = time.time() - start
        print(f"ERROR ({elapsed:.2f}s): {e}")
    
    await provider.close()
    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(test_simple_completion())
