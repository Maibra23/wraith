# Local LLM Migration: Issues Summary and Resolution Guide

This document describes issues encountered during the Wraith backend migration from cloud/Ollama to local `llama-cpp-python` inference with Vulkan (AMD GPU), and the files and changes needed to resolve them.

---

## 1. Slowapi Rate Limiter and Response Type

### Description

Routes decorated with `@limiter.limit(...)` from the `slowapi` library expect to inject rate-limit headers into the HTTP response. When the route returns a Pydantic model or a plain dict, FastAPI converts it to a `JSONResponse` internally. Slowapi's wrapper then receives this and tries to call `_inject_headers(response)`. In some versions or code paths, it raises:

```
Exception: parameter `response` must be an instance of starlette.responses.Response
```

So the object slowapi receives is not considered a valid `Response` instance (e.g. due to decorator order or how FastAPI wraps return values), and rate-limit headers are not applied correctly.

### Example Error

```
File "...\slowapi\extension.py", line 738, in async_wrapper
    ...
File "...\slowapi\extension.py", line 382, in _inject_headers
    raise Exception(
Exception: parameter `response` must be an instance of starlette.responses.Response
INFO: 127.0.0.1:xxxxx - "POST /analyze/ HTTP/1.1" 500 Internal Server Error
```

### Files Involved

| File | Role |
|------|------|
| `backend/src/api/routes/analyze.py` | Analyze, get_analysis, refine_analysis routes use `@limiter.limit()`. Must return a proper `Response` and include `response: Response` for slowapi. |
| `backend/src/api/routes/health.py` | Health routes already use `request: Request, response: Response` and return dicts; slowapi works when the signature includes `response`. |
| `backend/src/api/middleware/` | Where `limiter` and rate limits are defined. |

### Important Points to Solve

1. **Include `response: Response` in the route signature**  
   Slowapi injects rate-limit headers into this parameter. If it is missing, the decorator may receive the wrong object and raise the exception above.

2. **Return an explicit `Response` (e.g. `JSONResponse`)**  
   Do not rely on FastAPI converting a Pydantic model to JSON. Build the body and return `JSONResponse(content=...)` so the handler always returns a `starlette.responses.Response` instance.

3. **Example – correct pattern (analyze route):**

```python
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

@router.post("/", ...)
@limiter.limit(rate_limits["analyze"])
async def analyze_scenario(
    request: Request,
    response: Response,   # Required for slowapi
    analyze_request: AnalyzeRequest,
    ...
) -> JSONResponse:
    ...
    result = _format_response(analysis_result)
    return JSONResponse(content=result.model_dump(mode="json"))
```

4. **Cache and GET:**  
   If the route caches the result and returns it (e.g. get analysis by session_id), return `JSONResponse(content=cached_dict)` so the cached value is a JSON-serializable dict, not a Pydantic model.

---

## 2. Explanation Assumptions: Schema vs API Contract

### Description

The LLM is asked to return **critical assumptions** in a structured form. The schema used for the LLM defines each assumption as an object with `assumption`, `impact`, and `if_wrong`. The API response model `Explanation` instead defines `assumptions` as a **list of strings**. The analyzer stores the raw LLM output (list of objects) in `result.assumptions`, so when building `Explanation` the code was passing a list of dicts into a field that expects `List[str]`, causing Pydantic validation errors.

### Example Error

```
pydantic_core._pydantic_core.ValidationError: 3 validation errors for Explanation
assumptions.0
  Input should be a valid string [type=string_type, input_value={'assumption': 'The syste...no equilibrium at all.'}, input_type=dict]
assumptions.1
  Input should be a valid string [type=string_type, input_value={'assumption': 'The user ... no clear equilibrium.'}, input_type=dict]
assumptions.2
  Input should be a valid string [type=string_type, input_value={'assumption': 'The payof...egy for either player.'}, input_type=dict]
```

### Files Involved

| File | Role |
|------|------|
| `backend/src/llm/prompts/schemas.py` | `ASSUMPTIONS_OUTPUT_SCHEMA` defines `critical_assumptions` as array of objects: `{ "assumption", "impact", "if_wrong" }`. |
| `backend/src/models/responses.py` | `Explanation` model defines `assumptions: List[str]`. |
| `backend/src/core/analyzer.py` | Sets `result.assumptions = assumptions_data.get("critical_assumptions", [])` (list of dicts). |
| `backend/src/api/routes/analyze.py` | `_format_response()` builds `Explanation`; must convert list-of-dicts to list-of-strings here. |

### Important Points to Solve

1. **Two different shapes:**
   - **LLM / analyzer:** `critical_assumptions` = `[ {"assumption": "...", "impact": "...", "if_wrong": "..."}, ... ]`
   - **API:** `Explanation.assumptions` = `["...", "..."]`

2. **Where to normalize:**  
   The conversion belongs in the API layer when building the response (e.g. in `_format_response` in `analyze.py`), so the rest of the pipeline can keep the richer structure internally if needed.

3. **Conversion logic:**

```python
# In _format_response() in backend/src/api/routes/analyze.py
assumptions_list = []
for item in (result.assumptions or []):
    if isinstance(item, dict) and "assumption" in item:
        assumptions_list.append(item["assumption"])
    elif isinstance(item, str):
        assumptions_list.append(item)

explanation_response = Explanation(
    reasoning=...,
    tradeoffs=...,
    assumptions=assumptions_list,
)
```

4. **Type consistency (optional):**  
   `AnalysisResult.assumptions` in `backend/src/core/analyzer.py` is typed as `List[str]` but actually holds the raw list of dicts. Consider typing it as `List[Union[str, Dict[str, Any]]]` or a small dataclass, and keep the normalization in one place (e.g. only in `_format_response`).

---

## 3. Qwen3 “Thinking” Output Breaking JSON Parsing

### Description

Qwen3 models can emit a “thinking” section wrapped in `<think>...</think>` (or leave it unclosed) before the actual answer. For endpoints that expect **JSON only** (e.g. parse scenario, classify, surface assumptions), this leads to:

- Invalid JSON at the start of the string (e.g. `<think>\n...\n</think>\n{"key": ...`).
- Or truncated/unclosed thinking: `<think>\n...` with no `</think>`, so the first `{` is inside the thinking block.

The local provider’s `_extract_json()` then fails or returns wrong data.

### Example Raw LLM Output

```
<think>
The user wants a list of fruits in JSON. I should output only valid JSON with a "fruits" array.
</think>
{"fruits": ["apple", "banana"]}
```

Or incomplete:

```
<think>
I need to extract game context. The scenario says...
```

(no closing tag, and the real JSON may follow later or be cut off)

### Files Involved

| File | Role |
|------|------|
| `backend/src/llm/local_provider.py` | `complete_json()`, `_extract_json()`. Must strip thinking and optionally instruct the model not to think for JSON. |

### Important Points to Solve

1. **Strip thinking before parsing:**  
   In `_extract_json()`:
   - Remove full `<think>...</think>` with a regex (e.g. `r"<think>[\s\S]*?</think>\s*"`).
   - If the text still starts with `<think>`, handle unclosed tags: e.g. skip until `</think>` or until the first `{` for JSON.

2. **Reduce thinking for JSON tasks:**  
   In `complete_json()`, prepend an instruction so the model is more likely to answer with pure JSON:
   - e.g. `/no_think` if the model supports it, or: “Respond with ONLY valid JSON. No thinking, no markdown. Start with `{`.”

3. **Example – stripping in `_extract_json()`:**

```python
# Remove complete <think>...</think>
think_pattern = r"<think>[\s\S]*?</think>\s*"
text = re.sub(think_pattern, "", text).strip()

# Handle unclosed <think>
if text.startswith("<think>"):
    think_end = text.find("</think>")
    json_start = text.find("{")
    if think_end >= 0:
        text = text[think_end + 8:].strip()
    elif json_start >= 0:
        text = text[json_start:]
```

4. **Keep existing fallbacks:**  
   Continue to try: raw `json.loads`, ```json``` code blocks, and “first balanced `{...}`” extraction after stripping thinking.

---

## 4. Vulkan/AMD GPU Model Load Failure (Intermittent)

### Description

With **Vulkan**-enabled `llama-cpp-python` and **AMD GPU**, the backend sometimes fails to load the GGUF model when `n_gpu_layers=-1` (all layers on GPU). The same model path and config can work in other runs (e.g. direct script or with `n_gpu_layers=0`). So the failure is environment/runtime dependent, not a simple “file not found” or wrong path.

### Example Error (Backend Startup)

```
2026-02-09 01:48:42 - backend.src.llm.local_provider - ERROR - local_provider.py:89 - Model load failed: Failed to load model from file: C:\wraith-llm\models\Qwen3-8B-Q8_0.gguf
2026-02-09 01:48:42 - backend.src.llm.local_provider - WARNING - local_provider.py:51 - Primary model failed, trying fallback
...
2026-02-09 01:48:48 - backend.src.llm.local_provider - ERROR - local_provider.py:62 - All models failed to load
2026-02-09 01:48:48 - backend.src.api.main - WARNING - main.py:62 - LLM failed to initialize - degraded mode
```

Same path works when:

- Running a direct script (e.g. `test_llm_direct.py`) with `n_gpu_layers=-1`, or  
- Starting the backend with `WRAITH_GPU_LAYERS=0` (CPU only).

### Files Involved

| File | Role |
|------|------|
| `backend/src/llm/local_provider.py` | `_load_model()`: calls `Llama(model_path=..., n_gpu_layers=...)`. Exception from llama-cpp-python is caught and logged. |
| `backend/src/llm/config.py` | `LocalLLMConfig.n_gpu_layers`, `from_env()` reading `WRAITH_GPU_LAYERS`. |
| `.env` | `WRAITH_GPU_LAYERS=-1` (GPU) or `0` (CPU). |
| `run_backend.py` | Loads `.env` and starts uvicorn; no direct GPU config. |

### Important Points to Solve

1. **Vulkan SDK:**  
   Build `llama-cpp-python` with Vulkan: e.g. set `CMAKE_ARGS="-DGGML_VULKAN=ON"` and ensure Vulkan SDK (with `glslc`) is on the path. Default SDK path on Windows is often `C:\VulkanSDK\<version>\`.

2. **Use a custom temp dir for pip build** if the build fails with permission errors during cleanup (e.g. `TMP=TEMP=C:\Temp\pip-build`).

3. **Intermittent failure possible causes:**
   - Another process (e.g. another Python process, game, or GPU tool) using the GPU or Vulkan.
   - Vulkan driver/context initialization order when the app runs under uvicorn (reloader, worker).
   - VRAM or system memory pressure when loading a large model with full GPU offload.

4. **Mitigations:**
   - **Fallback to CPU:** Set `WRAITH_GPU_LAYERS=0` in `.env` so the backend still starts and runs (slower).
   - **Retry or delayed init:** Optionally retry model load once after a short delay, or defer LLM init until first request (more complex).
   - **Single process:** Run uvicorn with a single worker so only one process loads the model and uses the GPU.
   - **Logging:** In `local_provider._load_model()`, log the full exception (e.g. `logger.exception(...)`) to see the exact error from llama-cpp-python/Vulkan.

5. **Verification:**  
   Confirm model file exists and is readable (e.g. `dir C:\wraith-llm\models` or equivalent). Confirm GPU works with a minimal script that loads the same model with the same `n_gpu_layers` and `n_ctx` as production.

---

## 5. Inference and Client Timeouts

### Description

A full analysis runs several LLM steps (parse, classify, solve, explain, assumptions). Each step can take many seconds on CPU or GPU. If the client or server timeouts are too low, requests fail with “Inference timeout” or a generic client timeout.

### Example

- **Server:** `LocalLLMConfig.inference_timeout_seconds` (e.g. 60) in `backend/src/llm/config.py` and used in `local_provider.complete()` via `asyncio.wait_for(..., timeout=...)`.  
  If a single completion exceeds this, the provider raises “Inference timeout”.

- **Client:** PowerShell `Invoke-RestMethod` default timeout (often 100 s) can be exceeded by a long analysis, so the client aborts even if the server would eventually respond.

### Files Involved

| File | Role |
|------|------|
| `backend/src/llm/config.py` | `inference_timeout_seconds` (default 180), `WRAITH_INFERENCE_TIMEOUT` in `from_env()`. |
| `backend/src/llm/local_provider.py` | `complete()` and `complete_json()` use `asyncio.wait_for(..., timeout=self.config.inference_timeout_seconds)`. |
| Test scripts (e.g. `test_api.ps1`) | Should set a large enough client timeout (e.g. `-TimeoutSec 300`) for POST /analyze/. |

### Important Points to Solve

1. **Server:** Set `WRAITH_INFERENCE_TIMEOUT` (or default in `LocalLLMConfig`) high enough for the slowest step (e.g. 180 s). Increase if you use a very large context or slow hardware.

2. **Client:** For any client calling `/analyze/` or `/analyze/{id}/refine`, set timeout to at least the sum of (number of LLM steps × inference timeout), or a single large value (e.g. 300 s) for E2E tests.

3. **Example – PowerShell:**

```powershell
Invoke-RestMethod -Uri 'http://localhost:8000/analyze/' -Method POST -Body $body -ContentType 'application/json' -TimeoutSec 300
```

---

## 6. Test and Temporary Files

### Description

- **E2E / integration tests:** Some tests were skipped or failing due to `anyio.EndOfStream` when using the test client with POST + async dependencies; and due to slowapi response type issues. Fixing the slowapi and response format (sections 1 and 2) addresses the latter; the former may need a different test client or async setup.

- **Temporary files:** Remove or exclude from repo any one-off scripts used for verification (e.g. `test_llm_direct.py`, `test_api.ps1`) once they are no longer needed, or move them to a dedicated dev/scripts folder and document their purpose.

### Files Involved

| File | Role |
|------|------|
| `backend/tests/integration/test_api.py` | Uses mocked LLM provider; some POST tests skipped due to async/client issues. |
| `test_llm_direct.py` (project root) | Ad-hoc script to test LLM load and completion; can be removed or kept as dev-only. |
| `test_api.ps1` (project root) | Ad-hoc script to call POST /analyze/; uses `-TimeoutSec 300`. |

---

## Summary Table

| Issue | Main files | Fix / direction |
|-------|------------|----------------|
| Slowapi response type | `analyze.py`, `health.py` | Add `response: Response`, return `JSONResponse(...)`. |
| Explanation assumptions | `analyze.py`, `responses.py`, `schemas.py`, `analyzer.py` | Normalize list-of-dicts to list-of-strings in `_format_response`. |
| Qwen3 thinking + JSON | `local_provider.py` | Strip `<think>` in `_extract_json()`; add /no_think or strict JSON instruction in `complete_json()`. |
| Vulkan GPU load failure | `local_provider.py`, `config.py`, `.env` | Ensure Vulkan build + SDK; add logging; use GPU_LAYERS=0 fallback or retry. |
| Timeouts | `config.py`, `local_provider.py`, clients | Raise inference timeout; set client timeout (e.g. 300 s) for analyze. |
| Tests / temp files | integration tests, root scripts | Fix slowapi/response first; optionally remove or relocate dev-only scripts. |

This document should be enough for someone to reproduce, understand, and fix each issue in the codebase.

---

## Verification Steps

After applying fixes:

1. **Start backend:** From repo root run `python run_backend.py`. Wait until logs show "LLM initialized" or "LLM failed to initialize - degraded mode".
2. **Health:** `curl http://localhost:8000/health` or PowerShell `Invoke-RestMethod -Uri http://localhost:8000/health`. Expect `status`, `llm.loaded`, `llm.active_model`.
3. **Analyze:** POST to `http://localhost:8000/analyze/` with body `{"scenario": "A user wants to login with valid credentials"}` and `Content-Type: application/json`. Use at least 180–300 s client timeout; full analysis runs multiple LLM steps.
4. **Integration tests:** `python -m pytest backend/tests/integration/test_api.py -v`. Expect `test_health_endpoint` and `test_404_for_unknown_session` to pass; POST/analyze tests may remain skipped due to async client issues.
