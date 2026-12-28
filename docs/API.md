# API reference

Base URL (default): `http://localhost:8000`

The backend sends the scenario text to a hosted language model through the Hugging Face router, so it needs `HF_TOKEN`. Do not send personal details. The calculations run on the backend itself. Local GGUF models are possible on your own machine with `WRAITH_LLM_PROVIDER=local`; the live service does not use them.

## Authentication

The `/analyze` routes are what the website calls from the browser, so they need no key. Each visitor is limited per IP (`RATE_LIMIT_ANALYZE`, read from `Fly-Client-IP` on Fly), and all visitors together share a daily budget of AI requests (`HF_DAILY_REQUEST_LIMIT`). When it is spent, `/analyze` answers 503 until midnight UTC.

Every other route (for example `/llm/chat`) needs a key from `API_KEYS`. In production with no keys set, those routes stay closed. Origin and Referer headers are never trusted. A key that is sent must be valid on every route, the `/analyze` routes included:

```http
X-API-Key: <your_api_key>
```

Multiple keys can be configured as a comma-separated list in `API_KEYS`. A valid key gets its own rate-limit bucket; without one, the visitor's IP is used.

## Endpoints

### POST /analyze

Submit a scenario for analysis. Returns a full analysis result and an `analysis_id` used for retrieval and refinement.

**Request body**

| Field         | Type   | Required | Description |
|---------------|--------|----------|-------------|
| scenario      | string | yes      | 10 to 5000 characters; plain description of the situation |
| language      | string | no       | `"en"` or `"sv"`; default `"en"` |
| privacy_mode  | bool   | no       | Has no effect. Accepted so that older clients keep working; the text is still sent to the language model |
| example       | bool   | no       | True when `scenario` is one of the site's examples, unedited. The first result is stored for a week and handed to later visitors under a new `analysis_id` (no AI calls). The frontend sets it; default `false` |

**Example request**

```json
{
  "scenario": "A company offered me a job at $85,000 a year. I have another offer at $80,000, which I'd take if this one falls through. Similar jobs in my city pay about $95,000, so if I say no, they'd have to hire someone else at around that rate. What salary should I ask for?",
  "language": "en"
}
```

**Example response (200)**

Shortened. The numbers are those of the solved example in `frontend/src/data/solved-examples.json`.

```json
{
  "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
  "classification": {
    "primary_classification": "nash_bargaining",
    "confidence": 0.70455,
    "reasoning": "Two-player negotiation with outside options. Matched: offer, salary"
  },
  "solution": {
    "recommended_strategy": "Accept an equal split.",
    "expected_outcome": "Agreement at about 87,500: ...",
    "success_probability": 1.0,
    "equilibrium": {
      "strategies": {},
      "payoffs": { "player_1": 7500.0, "player_2": 7500.0 },
      "type": "bargaining_solution"
    },
    "other_equilibria": [],
    "equilibrium_note": null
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
  "metadata": {
    "processing_time_ms": 12000,
    "model_used": "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra",
    "verification_passed": true,
    "verification_status": "verified",
    "verification_scope": "bargaining_solution",
    "verification_was_checked": true,
    "solver_type": "deterministic",
    "solver_note": null,
    "reading_edited": false,
    "explanation_stale": false
  },
  "warnings": [],
  "players": [{ "id": "player_1", "name": "You" }, { "id": "player_2", "name": "Employer" }],
  "reading": {
    "entries": [
      { "id": "PB", "group": "Price limits", "label": "Most Employer (buyer) would pay", "value": 95000.0, "source": "text" }
    ],
    "matrix": null
  }
}
```

`verification_status` is `verified`, `failed` or `skipped`. When it is `skipped`, no separate check exists for that kind of solution, and `verification_was_checked` is `false` although `verification_passed` is `true`. `solver_type` is `llm_fallback` when the numbers are an estimate by the language model.

---

### GET /analyze/{id}

Retrieve a previous analysis by session ID. Responses are cached (e.g. 1 hour); cache is invalidated on refine.

**Path**

- `id`: analysis/session ID (UUID) returned from `POST /analyze`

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

- `id`: analysis/session ID (UUID)

**Request body**

| Field              | Type  | Required | Description |
|--------------------|-------|----------|-------------|
| analysis_id        | string| yes      | Same UUID as path `id` |
| param_adjustments  | object| yes      | Map of parameter name to number (e.g. `{"payoff_scale": 1.5}`) |

**Example request**

```json
{
  "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
  "param_adjustments": {
    "payoff_scale": 1.5,
    "outside_options.player_1": 80
  }
}
```

**Example response (200)**

Same shape as `POST /analyze` response, with updated solution and metadata.

**Example response (404)**

Same as `GET /analyze/{id}` 404.

---

### POST /analyze/{id}/reading

Correct numbers the AI misread from the scenario. Every analysis response carries a `reading`: the numbers
taken from the text, each with an `id`, a `group` and a plain-language `label` (and a `matrix` when they form
a complete two-player table). Send corrected values by id; the game is classified (rules only), solved by the
exact solver and checked again. **No AI call is made**, so it is instant and free. The explanation is kept
and `metadata.explanation_stale` is `true`; `metadata.reading_edited` is `true`.

**Request body**

| Field  | Type   | Required | Description |
|--------|--------|----------|-------------|
| values | object | yes      | Entry id to corrected number, e.g. `{"P1": -4}` |

**Responses**

- **200**: same shape as `POST /analyze`, re-solved with the corrected numbers.
- **422**: the corrected numbers leave the game incomplete for the exact solver, or an id is unknown.
- **404**: session not found.

---

### GET /health

Liveness and LLM readiness. Checks whether the backend and the language model are available.

**Example response (200)**

```json
{
  "status": "healthy",
  "llm": {
    "healthy": true,
    "loaded": true,
    "active_model": "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra",
    "config": {},
    "last_error": null
  },
  "version": "1.0.0"
}
```

`status` is `"healthy"` when the AI answered recently, `"degraded"` when it was reachable before but its latest call failed, or `"unhealthy"` when it was never reachable. With the HF provider, `/health` uses the outcome of the latest real AI call: it sends its own 5-token probe, with an 8-second limit, only when there has been no call for 12 hours. Fly checks `/health/live` instead, which never calls the AI. `llm.last_error` says why the AI failed, e.g. `HTTPStatusError: Client error '402 Payment Required'` when inference credits run out. The endpoint always answers 200, so an AI outage never restarts the server.

**GET /health/llm** returns the raw LLM provider status: loaded, active_model, config (model chain, timeout), `last_success_seconds_ago`, `last_failure_seconds_ago` and `last_error`.

One AI call may try every model in the chain, but within `HF_TOTAL_TIMEOUT` seconds in total (default 120). Each model gets `HF_TIMEOUT` or the time left, whichever is less.

---

## Error codes

| HTTP | Code | Meaning |
|------|------|---------|
| 400 | `validation_error` | The request body is not valid, for example a scenario that is too short. `details` names the field. |
| 400 | `bad_request` | The text was refused by the safety check, or the ID is not a UUID. |
| 401, 403 | `unauthorized`, `forbidden` | The route needs a valid key. |
| 404 | `session_not_found` | The result does not exist or has expired. |
| 422 | `validation_error` | The situation or the corrected numbers cannot be solved as they are. |
| 429 | `rate_limit_exceeded` | Too many requests. The `Retry-After` header says how long to wait. |
| 500 | `server_error` | The analysis failed on the server. |
| 503 | `llm_unavailable`, `service_unavailable` | The language model does not answer, or the daily AI budget is used up. |
| 504 | `error` | The analysis took too long. |

**Error response shape**

Errors return a consistent envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Invalid input.",
    "details": { "validation_errors": [...] },
    "request_id": "<uuid>"
  }
}
```

A `request_id` is included for support and logging.

---

## Response times (POST /analyze)

Almost all of the time is spent waiting for the language model; the calculation itself is fast. One AI call may take at most `HF_TOTAL_TIMEOUT` seconds (120 on the live service). The frontend stops waiting after 300 seconds. Unedited site examples are answered from memory once their first result is stored.
