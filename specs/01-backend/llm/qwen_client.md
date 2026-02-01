LLM Client Specification
Overview
The LLM layer provides natural language processing capabilities for Wraith:

Parsing - Extract structured GameContext from scenarios
Disambiguation - Choose between close classification candidates
Explanation - Generate human-readable solution explanations

Critical Constraint: The LLM NEVER performs mathematical calculations. All equilibrium computation is handled by deterministic solvers.

1. Architecture
┌─────────────────────────────────────────────────────────────┐
│                       LLMService                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │ QwenClient  │  │   Prompts   │  │  Response Parser    │  │
│  │             │  │             │  │                     │  │
│  │ - complete()│  │ - parse     │  │ - validate_json()   │  │
│  │ - stream()  │  │ - classify  │  │ - extract_context() │  │
│  │             │  │ - explain   │  │ - handle_errors()   │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │     Ollama      │
                    │   (qwen3:8b)  │
                    └─────────────────┘


2. LLM Base Interface
pythonfrom abc import ABC, abstractmethod
from typing import Optional, Dict, Any, AsyncIterator


class LLMBase(ABC):
    """Abstract base class for LLM clients."""
    
    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Generate a completion for the given prompt.
        
        Args:
            prompt: User prompt text
            system_prompt: Optional system instructions
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            
        Returns:
            Generated text completion
        """
        pass
    
    @abstractmethod
    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """
        Generate a JSON completion matching the schema.
        
        Args:
            prompt: User prompt text
            schema: JSON schema for output validation
            system_prompt: Optional system instructions
            temperature: Lower for structured output
            
        Returns:
            Parsed JSON dictionary
            
        Raises:
            JSONDecodeError: If output is not valid JSON
            ValidationError: If output doesn't match schema
        """
        pass
    
    @abstractmethod
    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """
        Stream completion tokens.
        
        Yields:
            Individual tokens as they're generated
        """
        pass

3. Configuration
pythonfrom dataclasses import dataclass

@dataclass
class LLMConfig:
    """Configuration for LLM client."""
    base_url: str = "http://localhost:11434"
    model: str = "qwen3:8b"
    timeout: float = 60.0
    max_retries: int = 3
    retry_delay: float = 1.0

4. Ollama API Reference
Endpoint: POST /api/generate
Request:
json{
    "model": "qwen3:8b",
    "prompt": "...",
    "system": "...",
    "stream": false,
    "options": {
        "temperature": 0.7,
        "num_predict": 2048
    }
}
Response:
json{
    "model": "qwen3:8b",
    "response": "...",
    "done": true
}
Streaming Response: (when stream=true)
Each line is a JSON object:
json{"model": "qwen3:8b", "response": "token", "done": false}
{"model": "qwen3:8b", "response": "", "done": true}

5. Error Handling
ErrorHandlingConnection refusedRetry with exponential backoffTimeoutRetry up to max_retriesInvalid JSON responseAttempt to extract JSON, then retryModel not foundRaise clear error with instructions
Retry Logic
pythonfor attempt in range(max_retries):
    try:
        response = await client.post(...)
        return response
    except (ConnectError, TimeoutException):
        if attempt == max_retries - 1:
            raise
        await asyncio.sleep(retry_delay * (2 ** attempt))

6. JSON Extraction
When complete_json() is called, the response may contain markdown code blocks or extra text. The client must extract JSON in this order:

Try direct json.loads(response)
If fails, extract content between json and 
If fails, extract first {...} block (matching braces)
If fails, raise JSONDecodeError

pythondef _extract_json(self, text: str) -> Dict[str, Any]:
    """Extract JSON from response text."""
    # Try 1: Direct parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    
    # Try 2: Extract from markdown code block
    if "```json" in text:
        start = text.find("```json") + 7
        end = text.find("```", start)
        if end > start:
            try:
                return json.loads(text[start:end].strip())
            except json.JSONDecodeError:
                pass
    
    # Try 3: Extract first JSON object
    start = text.find("{")
    if start >= 0:
        depth = 0
        for i, char in enumerate(text[start:], start):
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i+1])
                    except json.JSONDecodeError:
                        break
    
    raise json.JSONDecodeError("Could not extract JSON", text, 0)

7. Health Check
pythonasync def health_check(self) -> bool:
    """Check if Ollama is running and model is available."""
    try:
        response = await self._client.get("/api/tags")
        models = response.json().get("models", [])
        model_name = self.config.model.split(":")[0]
        return any(m["name"].startswith(model_name) for m in models)
    except Exception:
        return False

8. Environment Variables
bashOLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3:8b
LLM_TIMEOUT=60
LLM_MAX_RETRIES=3

9. Dependencies
httpx>=0.25.0

10. Testing Requirements
Unit Tests (Mocked)

test_complete_returns_response
test_complete_retries_on_failure
test_complete_json_extracts_json
test_extract_json_from_markdown
test_extract_json_from_raw_text
test_health_check_success
test_health_check_failure

Integration Tests (Real Ollama)

test_real_completion (skip if Ollama not running)
test_real_json_completion
test_real_streaming