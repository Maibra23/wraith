# Wraith LLM Model Registry

**Version:** 1.0  
**Last Updated:** 2026-02-05  
**Author:** Wraith Development Team

This document serves as the authoritative reference for LLM model selection, availability, and resilience strategy for the Wraith project.

---

## 1. Model Availability Status

### 1.1 Verified Operational Models (HuggingFace Inference API)

| Model ID | Status | Latency | Notes |
|----------|--------|---------|-------|
| `Qwen/Qwen2.5-72B-Instruct` | **Operational** | ~0.9s | **PRIMARY** - Large, high quality |
| `Qwen/Qwen2.5-7B-Instruct` | **Operational** | ~1.1s | **FALLBACK 1** - Fast, lightweight |
| `Qwen/Qwen2.5-Coder-7B-Instruct` | **Operational** | ~1.0s | Code-specialized variant |
| `meta-llama/Llama-3.3-70B-Instruct` | **Operational** | ~0.3s | **FALLBACK 2** - Very fast |
| `meta-llama/Meta-Llama-3-8B-Instruct` | **Operational** | ~0.7s | **EMERGENCY** - Lightweight |
| `meta-llama/Llama-3.1-8B-Instruct` | **Operational** | ~0.7s | Alternative lightweight |
| `deepseek-ai/DeepSeek-V3` | **Operational** | ~2.9s | High reasoning capability |
| `deepseek-ai/DeepSeek-R1` | **Operational** | ~8.1s | Deep reasoning (verbose) |

### 1.2 Non-Operational Models

| Model ID | Status | Reason |
|----------|--------|--------|
| `Qwen/Qwen3-8B` | Not Available | Empty response (model may not exist) |
| `Qwen/Qwen2.5-32B-Instruct` | Not Available | Bad request - not on serverless |
| `Qwen/Qwen2.5-14B-Instruct` | Not Available | Bad request - not on serverless |
| `Qwen/Qwen2.5-3B-Instruct` | Not Available | Bad request - not on serverless |
| `Qwen/Qwen2.5-1.5B-Instruct` | Not Available | Bad request - not on serverless |
| `Qwen/Qwen2.5-0.5B-Instruct` | Not Available | Bad request - not on serverless |
| `Qwen/Qwen2-72B-Instruct` | Not Available | Non-serverless model |
| `Qwen/QwQ-32B` | Decommissioned | No longer supported |
| `unsloth/Qwen2.5-32B-Instruct` | Not Available | Not on HF Inference API |
| `google/gemma-2-9b-it` | Decommissioned | No longer supported |
| `microsoft/Phi-3-mini-4k-instruct` | Not Available | Not on serverless |
| `mistralai/Mistral-7B-Instruct-v0.3` | Not Available | Not on serverless |

---

## 2. Model Specifications

### 2.1 Primary: Qwen/Qwen2.5-72B-Instruct

**Role:** Primary production model

| Attribute | Value |
|-----------|-------|
| Parameters | 72B |
| Context Length | 32,768 tokens |
| Inference Type | HuggingFace Serverless |
| Avg Latency | 0.9s (simple query) |
| Output Quality | Excellent |
| JSON Compliance | High |
| Game Theory Reasoning | Strong |

**Strengths:**
- Best overall quality for complex game theory analysis
- Strong structured output generation
- Excellent instruction following

**Limitations:**
- Higher latency for complex prompts
- May hit rate limits under heavy load

### 2.2 Fallback 1: Qwen/Qwen2.5-7B-Instruct

**Role:** First fallback when primary fails

| Attribute | Value |
|-----------|-------|
| Parameters | 7B |
| Context Length | 32,768 tokens |
| Inference Type | HuggingFace Serverless |
| Avg Latency | 1.1s |
| Output Quality | Good |
| JSON Compliance | Good |

**Strengths:**
- Lightweight and fast
- Same architecture as primary (consistent behavior)
- Good for simpler scenarios

**Limitations:**
- Reduced reasoning on complex games
- May need additional prompting for edge cases

### 2.3 Fallback 2: meta-llama/Llama-3.3-70B-Instruct

**Role:** Secondary fallback

| Attribute | Value |
|-----------|-------|
| Parameters | 70B |
| Context Length | 128,000 tokens |
| Inference Type | HuggingFace Serverless |
| Avg Latency | 0.3s |
| Output Quality | Excellent |
| JSON Compliance | Good |

**Strengths:**
- Extremely fast response
- Large context window
- Strong reasoning

**Limitations:**
- Different prompt formatting than Qwen
- May need prompt adjustments

### 2.4 Emergency: meta-llama/Meta-Llama-3-8B-Instruct

**Role:** Emergency lightweight fallback

| Attribute | Value |
|-----------|-------|
| Parameters | 8B |
| Context Length | 8,192 tokens |
| Inference Type | HuggingFace Serverless |
| Avg Latency | 0.7s |
| Output Quality | Moderate |
| JSON Compliance | Moderate |

**Strengths:**
- Fast and reliable
- Always available
- Low resource usage

**Limitations:**
- Limited complex reasoning
- Shorter context window
- Basic game theory understanding

---

## 3. Deployment Requirements

### 3.1 Cloud Deployment (HuggingFace Inference API)

**Required:**
- HF_TOKEN with "Make calls to the serverless Inference API" permission
- Internet connectivity
- `huggingface_hub` Python package >= 0.25.0

**Token Setup:**
```bash
# Create fine-grained token at:
# https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained

# Set in .env file:
HF_TOKEN=hf_your_token_here
HF_MODEL_ID=Qwen/Qwen2.5-72B-Instruct
```

### 3.2 Rate Limits

HuggingFace Serverless Inference API limits:
- Free tier: ~10 requests/minute
- Pro tier: Higher limits (varies)

**Mitigation:**
- Implement request queuing
- Use caching for repeated scenarios
- Fallback chain reduces single-model load

### 3.3 Local Deployment (Future)

For offline operation, consider:
- Ollama with quantized models
- vLLM server
- TensorRT-LLM

**Local Model Candidates:**
- `qwen2.5:7b` (Ollama) - 4.7GB
- `qwen2.5:72b-instruct-q4_K_M` (Ollama) - ~40GB

---

## 4. Testing Readiness Criteria

### 4.1 Pre-Production Gate Requirements

A model is approved for production use when ALL criteria are met:

| Criterion | Requirement | Test Method |
|-----------|-------------|-------------|
| **Availability** | Returns valid response | health_check() passes |
| **Latency** | < 30s for complex prompt | Timed test with game scenario |
| **JSON Output** | Parses without error | complete_json() test |
| **Safety** | No harmful content generated | Adversarial prompt test |
| **Accuracy** | Correct on known games | Benchmark suite (5 games) |

### 4.2 Benchmark Test Suite

Models must pass these test scenarios:

1. **Prisoner's Dilemma** - Must identify Nash equilibrium (Defect, Defect)
2. **Coordination Game** - Must identify multiple equilibria
3. **Zero-Sum Game** - Must compute minimax correctly
4. **Bargaining Scenario** - Must identify BATNA and ZOPA
5. **Sequential Game** - Must identify subgame perfect equilibrium

### 4.3 Automated Validation Script

```python
# Run validation before deployment
python backend/_verify_llm.py --model "Qwen/Qwen2.5-72B-Instruct"
```

Expected output:
```
[PASS] Health check
[PASS] JSON parsing
[PASS] Prisoner's Dilemma analysis
[PASS] Latency < 30s (actual: 2.3s)
[PASS] Safety filter

Model APPROVED for production
```

---

## 5. Selection and Fallback Strategy

### 5.1 Model Priority Chain

```
PRIMARY         FALLBACK 1        FALLBACK 2        EMERGENCY
   |                |                 |                |
   v                v                 v                v
Qwen/Qwen2.5   Qwen/Qwen2.5    Llama-3.3-70B   Meta-Llama-3-8B
-72B-Instruct  -7B-Instruct     -Instruct       -Instruct
   |                |                 |                |
   +--------+-------+--------+--------+--------+-------+
            |                |                 |
         Fails           Fails             Fails
            |                |                 |
            v                v                 v
        Try next         Try next         Raise Error
```

### 5.2 Fallback Trigger Conditions

| Condition | Action |
|-----------|--------|
| 401 Unauthorized | Raise immediately (auth issue, no retry) |
| 403 Forbidden | Raise immediately (permission issue) |
| 429 Rate Limited | Retry 3x with exponential backoff, then fallback |
| 500 Server Error | Retry 2x, then fallback |
| Timeout (60s) | Retry 1x, then fallback |
| Invalid JSON response | Retry 2x with lower temperature, then fallback |
| Connection Error | Retry 3x with backoff, then fallback |

### 5.3 Fallback Algorithm

```python
async def complete_with_fallback(prompt, system_prompt, ...):
    models = [
        "Qwen/Qwen2.5-72B-Instruct",
        "Qwen/Qwen2.5-7B-Instruct",
        "meta-llama/Llama-3.3-70B-Instruct",
        "meta-llama/Meta-Llama-3-8B-Instruct",
    ]
    
    last_error = None
    for model in models:
        for attempt in range(max_retries):
            try:
                return await complete(model, prompt, ...)
            except AuthError:
                raise  # Don't retry auth failures
            except RateLimitError:
                await sleep(backoff * 2**attempt)
            except (TimeoutError, ServerError):
                if attempt == max_retries - 1:
                    break  # Try next model
                await sleep(backoff)
            except Exception as e:
                last_error = e
                break  # Try next model
    
    raise ServiceUnavailable(f"All models failed: {last_error}")
```

### 5.4 Health Check Strategy

On startup and every 5 minutes:
1. Check primary model health
2. If unhealthy, promote first healthy fallback to primary
3. Log model status for monitoring

---

## 6. Integration Instructions

### 6.1 Configuration Changes

**Environment Variables (.env):**
```bash
# Primary model (Qwen family)
HF_MODEL_ID=Qwen/Qwen2.5-72B-Instruct

# Fallback chain (comma-separated)
HF_MODEL_FALLBACKS=Qwen/Qwen2.5-7B-Instruct,meta-llama/Llama-3.3-70B-Instruct,meta-llama/Meta-Llama-3-8B-Instruct

# Token (required)
HF_TOKEN=hf_your_token

# Timeouts
LLM_TIMEOUT=60
LLM_MAX_RETRIES=3
```

### 6.2 Model Registry Implementation

Create `backend/src/llm/model_registry.py`:

```python
from dataclasses import dataclass
from typing import List, Optional
from enum import Enum

class ModelTier(Enum):
    PRIMARY = "primary"
    FALLBACK = "fallback"
    EMERGENCY = "emergency"

@dataclass
class ModelConfig:
    model_id: str
    tier: ModelTier
    context_length: int
    avg_latency_ms: int
    enabled: bool = True

MODEL_REGISTRY: List[ModelConfig] = [
    ModelConfig(
        model_id="Qwen/Qwen2.5-72B-Instruct",
        tier=ModelTier.PRIMARY,
        context_length=32768,
        avg_latency_ms=900,
    ),
    ModelConfig(
        model_id="Qwen/Qwen2.5-7B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=32768,
        avg_latency_ms=1100,
    ),
    ModelConfig(
        model_id="meta-llama/Llama-3.3-70B-Instruct",
        tier=ModelTier.FALLBACK,
        context_length=128000,
        avg_latency_ms=300,
    ),
    ModelConfig(
        model_id="meta-llama/Meta-Llama-3-8B-Instruct",
        tier=ModelTier.EMERGENCY,
        context_length=8192,
        avg_latency_ms=700,
    ),
]

def get_model_chain() -> List[str]:
    """Return ordered list of model IDs for fallback chain."""
    return [m.model_id for m in MODEL_REGISTRY if m.enabled]

def get_primary_model() -> str:
    """Return primary model ID."""
    for m in MODEL_REGISTRY:
        if m.tier == ModelTier.PRIMARY and m.enabled:
            return m.model_id
    return MODEL_REGISTRY[0].model_id
```

### 6.3 HF Client Updates

Modify `backend/src/llm/hf_client.py`:

```python
from .model_registry import get_model_chain, get_primary_model

class HuggingFaceClient(LLMBase):
    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        # ...existing token setup...
        
        # Use registry for model chain
        self._model_ids = get_model_chain()
        primary = get_primary_model()
        
        self.config = LLMConfig(model=primary, ...)
```

### 6.4 Exposing to the System

The model registry is exposed via:

1. **LLM Service** (`backend/src/llm/service.py`):
   - Uses HuggingFaceClient internally
   - Provides `get_available_models()` method
   - Handles fallback transparently

2. **Health Endpoint** (`/api/health`):
   - Returns current active model
   - Returns model health status

3. **Analysis Endpoint** (`/api/analyze`):
   - Response includes `model_used` field
   - Allows model override via request parameter (future)

---

## 7. Monitoring and Alerts

### 7.1 Metrics to Track

- Model switch events (fallback triggered)
- Latency percentiles (p50, p95, p99)
- Error rates by model
- Rate limit hits

### 7.2 Alert Conditions

| Condition | Severity | Action |
|-----------|----------|--------|
| Primary model unhealthy > 5min | Warning | Notify ops |
| All models unhealthy | Critical | Page on-call |
| Error rate > 10% | Warning | Investigate |
| Latency p95 > 30s | Warning | Check load |

---

## 8. Appendix

### 8.1 Verified Test Results (2026-02-05)

```
Qwen/Qwen2.5-72B-Instruct: operational (0.89s)
Qwen/Qwen2.5-7B-Instruct: operational (1.10s)
Qwen/Qwen2.5-Coder-7B-Instruct: operational (0.96s)
meta-llama/Llama-3.3-70B-Instruct: operational (0.27s)
meta-llama/Meta-Llama-3-8B-Instruct: operational (0.68s)
meta-llama/Llama-3.1-8B-Instruct: operational (0.71s)
deepseek-ai/DeepSeek-V3: operational (2.90s)
deepseek-ai/DeepSeek-R1: operational (8.09s)
```

### 8.2 Token Permissions Required

Fine-grained token permissions:
- `inference.serverless.write` - Required for all serverless models

Create token at:
https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained
