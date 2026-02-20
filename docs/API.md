# API reference

Base URL (default): `http://localhost:8000`

The backend uses a **local LLM** (GGUF models via llama-cpp-python). No Hugging Face or Ollama is required for the default setup.

## Authentication

No authentication is required by default. If `API_KEYS` is set on the server, send a valid key in the header:

```http
X-API-Key: <your_api_key>
```

Multiple keys can be configured as a comma-separated list in `API_KEYS`; rate limiting can be applied per API key or per IP when no key is provided.

## Endpoints

### POST /analyze

Submit a scenario for analysis. Returns a full analysis result and an `analysis_id` used for retrieval and refinement.

**Request body**

| Field         | Type   | Required | Description |
|---------------|--------|----------|-------------|
| scenario      | string | yes      | 10–5000 chars; natural-language description of the situation |
| language      | string | no       | `"en"` or `"sv"`; default `"en"` |
| privacy_mode  | bool   | no       | If true, restrict to local LLM only; default `false` |

**Example request**

```json
{
  "scenario": "I'm negotiating salary with my employer. They offered $55k but market rate is $60k. I have another offer at $50k.",
  "language": "en",
  "privacy_mode": false
}
```

**Example response (200)**

```json
{
  "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
  "classification": {
    "primary_classification": "nash_bargaining",
    "confidence": 0.92,
    "reasoning": "Two parties, divisible surplus, negotiation over split."
  },
  "solution": {
    "recommended_strategy": "Propose split consistent with Nash solution",
    "expected_outcome": "Expected payoffs: {...}",
    "success_probability": 0.85,
    "equilibrium": {
      "strategies": {},
      "payoffs": { "player_1": 0.6, "player_2": 0.4 },
      "type": "bargaining_solution"
    }
  },
  "explanation": {
    "summary": "...",
    "action": "...",
    "opponent_perspective": "...",
    "outcome": "...",
    "insights": "...",
    "caveats": "...",
    "assumptions": []
  },
  "interactive_params": {},
  "visualization": [],
  "warnings": [],
  "metadata": {
    "processing_time_ms": 12000,
    "model_used": "Qwen3-4B-Instruct-2507-F16.gguf",
    "verification_passed": true,
    "verification_status": "verified",
    "verification_scope": "",
    "verification_was_checked": true
  }
}
```

---

### GET /analyze/{id}

Retrieve a previous analysis by session ID. Responses are cached (e.g. 1 hour); cache is invalidated on refine.

**Path**

- `id` – analysis/session ID (UUID) returned from `POST /analyze`

**Example response (200)**

Same shape as `POST /analyze` response above.

**Example response (404)**

```json
{
  "error": {
    "code": "session_not_found",
    "message": "Session not found",
    "details": {},
    "request_id": "<uuid>"
  }
}
```

---

### POST /analyze/{id}/refine

Re-run analysis with updated parameters (e.g. bargaining power). Invalidates cached `GET /analyze/{id}` for this session.

**Path**

- `id` – analysis/session ID (UUID)

**Request body**

| Field              | Type  | Required | Description |
|--------------------|-------|----------|-------------|
| analysis_id        | string| yes      | Same UUID as path `id` |
| param_adjustments  | object| yes      | Map of parameter name → number (e.g. `{"bargaining_power": 0.7}`) |

**Example request**

```json
{
  "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
  "param_adjustments": {
    "bargaining_power": 0.7,
    "risk_tolerance": 0.3
  }
}
```

**Example response (200)**

Same shape as `POST /analyze` response, with updated solution and metadata.

**Example response (404)**

Same as `GET /analyze/{id}` 404.

---

### GET /health

Liveness and LLM readiness. Checks whether the backend and local LLM are available.

**Example response (200)**

```json
{
  "status": "healthy",
  "llm": {
    "healthy": true,
    "loaded": true,
    "active_model": "Qwen3-4B-Instruct-2507-F16.gguf",
    "config": {}
  },
  "version": "1.0.0"
}
```

`status` is `"healthy"` when the LLM is loaded and responsive, `"degraded"` when loaded but not responding, or `"unhealthy"` when the LLM is not loaded.

**GET /health/llm** – Returns the raw LLM provider status (loaded, active_model, config). Use this to confirm the local model in use.

---

## Error codes

| HTTP | Code                 | Meaning |
|------|----------------------|--------|
| 400  | VALIDATION_ERROR     | Invalid input (e.g. scenario too short, invalid language). Check `details` for field/constraint. |
| 404  | session_not_found    | Session not found or expired. |
| 429  | rate_limit_exceeded  | Too many requests; retry after the indicated period. Response includes `Retry-After` header when available. |
| 500  | ANALYSIS_FAILED      | Server error during analysis. |
| 503  | (LLM)                | LLM unavailable (e.g. model failed to load, inference timeout, or GPU/CPU error). |

**Error response shape**

Errors return a consistent envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Scenario must be at least 10 characters",
    "details": { "validation_errors": [...] },
    "request_id": "<uuid>"
  }
}
```

Common codes: `validation_error` (400), `session_not_found` (404), `rate_limit_exceeded` (429), `analysis_failed` (500). A `request_id` is included for support and logging.

---

## Response times (POST /analyze)

Typical time from request to response (user journey until results):

- **With GPU** (e.g. 8B quantized): **20–50 seconds**; up to ~70 s if disambiguation is used.
- **CPU fallback**: **70–120 seconds**; worst case up to backend inference timeout (180 s).

The frontend uses a 300 s request timeout for analyze/refine. Slow runs may still time out on CPU; using a faster model or GPU improves UX.
