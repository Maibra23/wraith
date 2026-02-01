# Qwen Client Specification

<!-- Specification for Qwen LLM client implementation -->
# qwen 3:8b Local Client Specification

## Ollama Integration
```python
import httpx
from typing import Optional, Dict
import time

class QwenClient(LLMClient):
    """
    Client for local qwen 3:8b via Ollama
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen2.5:8b",
        timeout: int = 60
    ):
        self.base_url = base_url
        self._model = model
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)
    
    async def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.1,
        max_tokens: int = 2000,
        response_format: Optional[Dict] = None
    ) -> LLMResponse:
        """
        Call Ollama API
        """
        start_time = time.time()
        
        # Construct full prompt
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        
        payload = {
            "model": self._model,
            "prompt": full_prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            }
        }
        
        # Request JSON format if specified
        if response_format or "json" in prompt.lower():
            payload["format"] = "json"
        
        try:
            response = await self.client.post(
                f"{self.base_url}/api/generate",
                json=payload
            )
            response.raise_for_status()
            
            data = response.json()
            text = data["response"]
            
            latency_ms = int((time.time() - start_time) * 1000)
            
            return LLMResponse(
                text=text,
                model=self._model,
                tokens_used=data.get("eval_count", 0) + data.get("prompt_eval_count", 0),
                latency_ms=latency_ms,
                cost_usd=0.0,  # Local = free
                success=True
            )
        
        except httpx.TimeoutException:
            raise LLMTimeoutError(f"Qwen timeout after {self.timeout}s")
        
        except httpx.HTTPError as e:
            return LLMResponse(
                text="",
                model=self._model,
                tokens_used=0,
                latency_ms=int((time.time() - start_time) * 1000),
                cost_usd=0,
                success=False,
                error=f"HTTP error: {e}"
            )
        
        except Exception as e:
            return LLMResponse(
                text="",
                model=self._model,
                tokens_used=0,
                latency_ms=int((time.time() - start_time) * 1000),
                cost_usd=0,
                success=False,
                error=str(e)
            )
    
    async def health_check(self) -> bool:
        """Check if Ollama is running and model is available"""
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            
            models = response.json().get("models", [])
            return any(m["name"].startswith(self._model) for m in models)
        
        except:
            return False
    
    @property
    def model_name(self) -> str:
        return f"qwen2.5:8b (local)"
    
    @property
    def is_local(self) -> bool:
        return True
    
    async def close(self):
        """Close HTTP client"""
        await self.client.aclose()
```

## Docker Setup for Ollama
```yaml
# docker-compose.yml
services:
  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    environment:
      - OLLAMA_KEEP_ALIVE=24h
    command: serve

volumes:
  ollama_data:
```

## Model Pull Script
```bash
#!/bin/bash
# scripts/setup_qwen.sh

echo "Pulling qwen 3:8b model..."
docker exec -it wraith-ollama-1 ollama pull qwen2.5:8b

echo "Testing model..."
docker exec -it wraith-ollama-1 ollama run qwen2.5:8b "Test: What is 2+2?"

echo "Qwen setup complete!"
```

## Testing
```python
@pytest.mark.asyncio
async def test_qwen_client():
    client = QwenClient()
    
    # Check if Ollama is running
    is_available = await client.health_check()
    if not is_available:
        pytest.skip("Ollama not running")
    
    response = await client.call(
        prompt="What is 2+2? Answer with just the number.",
        max_tokens=10
    )
    
    assert response.success
    assert "4" in response.text
    assert response.cost_usd == 0  # Local is free
    assert response.latency_ms > 0

@pytest.mark.asyncio
async def test_qwen_json_output():
    client = QwenClient()
    
    if not await client.health_check():
        pytest.skip("Ollama not running")
    
    response = await client.call(
        prompt='Return this exact JSON: {"answer": 4}',
        response_format={"type": "json"}
    )
    
    data = response.as_json()
    assert data["answer"] == 4
```
```
