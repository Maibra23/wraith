"""Verification script for LLM client implementation."""

import asyncio
import sys

from src.llm import LLMConfig, LLMBase, QwenClient


async def main() -> int:
    print("=" * 60)
    print("LLM CLIENT VERIFICATION")
    print("=" * 60)
    
    errors = []
    
    # 1. Check exports
    print("\n[1] Checking module exports...")
    try:
        assert LLMConfig is not None, "LLMConfig not exported"
        assert LLMBase is not None, "LLMBase not exported"
        assert QwenClient is not None, "QwenClient not exported"
        print("    OK: LLMConfig, LLMBase, QwenClient exported")
    except Exception as e:
        errors.append(f"Export check failed: {e}")
        print(f"    FAIL: {e}")
    
    # 2. Check LLMConfig defaults
    print("\n[2] Checking LLMConfig defaults...")
    try:
        cfg = LLMConfig()
        assert cfg.base_url == "http://localhost:11434", f"base_url={cfg.base_url}"
        assert cfg.model == "qwen3:8b", f"model={cfg.model}"
        assert cfg.timeout == 60.0, f"timeout={cfg.timeout}"
        assert cfg.max_retries == 3, f"max_retries={cfg.max_retries}"
        assert cfg.retry_delay == 1.0, f"retry_delay={cfg.retry_delay}"
        print("    OK: All defaults correct")
    except Exception as e:
        errors.append(f"LLMConfig defaults: {e}")
        print(f"    FAIL: {e}")
    
    # 3. Check QwenClient is subclass of LLMBase
    print("\n[3] Checking QwenClient inherits from LLMBase...")
    try:
        assert issubclass(QwenClient, LLMBase), "QwenClient not subclass of LLMBase"
        print("    OK: QwenClient inherits from LLMBase")
    except Exception as e:
        errors.append(f"Inheritance check: {e}")
        print(f"    FAIL: {e}")
    
    # 4. Check abstract methods implemented
    print("\n[4] Checking abstract methods are implemented...")
    try:
        client = QwenClient()
        assert hasattr(client, "complete"), "complete method missing"
        assert hasattr(client, "complete_json"), "complete_json method missing"
        assert hasattr(client, "stream"), "stream method missing"
        assert hasattr(client, "health_check"), "health_check method missing"
        assert hasattr(client, "close"), "close method missing"
        assert hasattr(client, "_extract_json"), "_extract_json method missing"
        print("    OK: All required methods present")
    except Exception as e:
        errors.append(f"Method check: {e}")
        print(f"    FAIL: {e}")
    
    # 5. Test _extract_json
    print("\n[5] Testing _extract_json()...")
    client = QwenClient()
    test_cases = [
        ('{"a": 1}', {"a": 1}, "direct JSON"),
        ('```json\n{"b": 2}\n```', {"b": 2}, "fenced code block"),
        ('Here is the result: {"c": 3} done.', {"c": 3}, "embedded JSON"),
        ('{"nested": {"x": 1, "y": 2}}', {"nested": {"x": 1, "y": 2}}, "nested JSON"),
        ('text ```json\n{"d": 4}\n``` more text', {"d": 4}, "fenced with surrounding text"),
    ]
    for text, expected, desc in test_cases:
        try:
            result = client._extract_json(text)
            assert result == expected, f"Expected {expected}, got {result}"
            print(f"    OK: {desc}")
        except Exception as e:
            errors.append(f"_extract_json ({desc}): {e}")
            print(f"    FAIL ({desc}): {e}")
    
    # 6. Test health_check with real Ollama
    print("\n[6] Testing health_check() with Ollama...")
    try:
        healthy = await client.health_check()
        if healthy:
            print("    OK: Ollama is healthy and qwen3:8b model available")
        else:
            errors.append("health_check returned False - model may not be pulled")
            print("    FAIL: health_check returned False")
    except Exception as e:
        errors.append(f"health_check error: {e}")
        print(f"    FAIL: {e}")
    
    # 7. Test complete() with real Ollama
    print("\n[7] Testing complete() with real prompt...")
    try:
        response = await client.complete(
            prompt="Reply with exactly: HELLO",
            system_prompt="You are a test assistant. Follow instructions exactly.",
            temperature=0.1,
            max_tokens=20,
        )
        print(f"    Response: {response[:100]}...")
        if "HELLO" in response.upper():
            print("    OK: Got expected response")
        else:
            print("    WARN: Response doesn't contain HELLO but request succeeded")
    except Exception as e:
        errors.append(f"complete() error: {e}")
        print(f"    FAIL: {e}")
    
    # 8. Test complete_json() with real Ollama
    print("\n[8] Testing complete_json()...")
    try:
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "count": {"type": "integer"}
            }
        }
        result = await client.complete_json(
            prompt="Generate a JSON with name='test' and count=42",
            schema=schema,
            system_prompt="Return only valid JSON, no explanation.",
            temperature=0.1,
        )
        print(f"    Result: {result}")
        assert isinstance(result, dict), "Result is not a dict"
        print("    OK: Got valid JSON dict")
    except Exception as e:
        errors.append(f"complete_json() error: {e}")
        print(f"    FAIL: {e}")
    
    # 9. Test stream() with real Ollama
    print("\n[9] Testing stream()...")
    try:
        chunks = []
        async for chunk in client.stream(
            prompt="Count from 1 to 3",
            system_prompt="Be brief.",
            temperature=0.1,
        ):
            chunks.append(chunk)
            if len(chunks) >= 20:  # Limit for test
                break
        full_response = "".join(chunks)
        print(f"    Streamed {len(chunks)} chunks, total: {len(full_response)} chars")
        print(f"    Preview: {full_response[:80]}...")
        print("    OK: Streaming works")
    except Exception as e:
        errors.append(f"stream() error: {e}")
        print(f"    FAIL: {e}")
    
    # 10. Test close()
    print("\n[10] Testing close()...")
    try:
        await client.close()
        print("    OK: Client closed")
    except Exception as e:
        errors.append(f"close() error: {e}")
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
