# API Contracts Specification

## Overview
This defines the exact HTTP API interface between frontend and backend.

## Core Endpoints

All analyze routes are under the `/analyze` prefix (no `/api` prefix). Base URL example: `http://localhost:8000`.

### POST /analyze/

**Purpose**: Analyze a strategic scenario end-to-end

**Request Body**:
````json
{
  "scenario": "string (min: 10 chars, max: 5000 chars, required)",
  "language": "en" | "sv" (default: "en"),
  "privacy_mode": boolean (default: false)
}
````

**Success Response (200 OK)**:
````json
{
  "analysis_id": "uuid string",
  "classification": {
    "primary_classification": "string (game type name)",
    "confidence": "float 0.0-1.0",
    "reasoning": "string (why this classification)"
  },
  "solution": {
    "recommended_strategy": "string (main action to take)",
    "expected_outcome": "string (predicted result)",
    "success_probability": "float 0.0-1.0 or null",
    "equilibrium": {
      "strategies": {
        "player_id": "action_name"
      },
      "payoffs": {
        "player_id": "float"
      },
      "type": "pure" | "mixed" | "subgame_perfect"
    }
  },
  "explanation": {
    "reasoning": "string (markdown, why strategy works)",
    "tradeoffs": "string (markdown, pros and cons)",
    "assumptions": ["string array of key assumptions"]
  },
  "interactive_params": {
    "param_name": {
      "current": "float",
      "min": "float",
      "max": "float",
      "step": "float",
      "label": "string (display name)"
    }
  },
  "visualization": [
    {
      "type": "matrix" | "bar" | "game_tree" | "pareto_frontier" | "timeline" | "strategy_simplex" | "shapley_breakdown" | "none",
      "title": "string (optional)",
      "description": "string (optional)",
      "data": "object (structure depends on type)",
      "priority": "primary" | "secondary" | "advanced" | null
    }
  ],
  "warnings": ["string array of non-fatal warnings"],
  "metadata": {
    "processing_time_ms": "integer",
    "model_used": "string (e.g. Qwen3-4B-Instruct-2507-F16.gguf)",
    "verification_passed": "boolean",
    "verification_status": "verified" | "skipped" | "failed" | "unknown",
    "verification_scope": "string",
    "verification_was_checked": "boolean"
  }
}
````

**Error Responses**:

**400 Bad Request** - Validation failed:
````json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "string (human readable)",
    "field": "string (which field failed)",
    "details": "object (additional context)"
  }
}
````

**422 Unprocessable Entity** - Pydantic validation:
````json
{
  "detail": [
    {
      "loc": ["body", "scenario"],
      "msg": "ensure this value has at least 10 characters",
      "type": "value_error.any_str.min_length"
    }
  ]
}
````

**500 Internal Server Error** - Analysis failed:
````json
{
  "error": {
    "code": "ANALYSIS_FAILED",
    "message": "string (what went wrong)",
    "details": "object or null"
  }
}
````

---

### GET /analyze/{id}

**Purpose**: Retrieve a previous analysis by session ID. Responses are cached (e.g. 1 hour); cache is invalidated on refine.

**Path**: `id` – analysis/session ID (UUID) returned from POST /analyze/

**Success Response (200 OK)**: Same structure as POST /analyze/ response.

**404 Not Found**: Session not found or expired. Error code: `session_not_found`.

---

### POST /analyze/{id}/refine

**Purpose**: Recalculate analysis with adjusted parameters. Invalidates cached GET response for this session.

**Path**: `id` – analysis/session ID (UUID)

**Request Body**:
````json
{
  "analysis_id": "uuid string (required, must match path id)",
  "param_adjustments": {
    "param_name": "float (new value)"
  }
}
````

**Success Response (200 OK)**:
Same structure as POST /analyze/ response

**Error Responses**:

**404 Not Found** - Analysis expired or invalid:
````json
{
  "error": {
    "code": "session_not_found",
    "message": "Session not found",
    "details": {},
    "request_id": "<uuid>"
  }
}
````

---

### GET /health

**Purpose**: Check system and LLM health

**Response (200 OK)**:
````json
{
  "status": "healthy" | "degraded" | "unhealthy",
  "llm": {
    "healthy": "boolean",
    "loaded": "boolean",
    "active_model": "string (e.g. Qwen3-4B-Instruct-2507-F16.gguf)",
    "config": "object"
  },
  "version": "1.0.0"
}
````

**GET /health/llm** – Returns raw LLM provider status (loaded, active_model, config).

---

## Data Validation Rules

### Scenario Text
- **Minimum**: 10 characters
- **Maximum**: 5000 characters
- **Allowed**: All UTF-8 characters
- **Trimmed**: Leading/trailing whitespace removed

### Language
- **Allowed values**: "en", "sv"
- **Default**: "en"
- **Case insensitive**: "EN" → "en"

### Analysis ID
- **Format**: UUID v4
- **Example**: "550e8400-e29b-41d4-a716-446655440000"

### Parameter Adjustments
- **Values**: Must be within min/max from interactive_params
- **Type**: Must be float
- **Unknown params**: Ignored (no error)

---

## Performance

| Endpoint | Typical (GPU) | Typical (CPU) | Frontend timeout |
|----------|---------------|--------------|------------------|
| POST /analyze/ | 20–50 s | 70–120 s | 300 s |
| POST /analyze/{id}/refine | 20–50 s | 70–120 s | 300 s |
| GET /analyze/{id} | &lt; 100 ms (cached or store) | — | 30 s |
| GET /health | &lt; 200 ms | — | — |

---

## CORS Configuration

**Allowed Origins** (development):
- http://localhost:3000
- http://127.0.0.1:3000

**Allowed Methods**:
- GET, POST, OPTIONS

**Allowed Headers**:
- Content-Type, Authorization

**Max Age**: 3600 seconds (1 hour)

---

## Session Management

**Storage**: In-memory dictionary (no database)

**Structure**:
````python
{
  "analysis_id": {
    "result": AnalysisResponse,
    "context": ParsedContext,
    "expires_at": timestamp (current_time + 3600)
  }
}
````

**TTL**: 1 hour (3600 seconds)

**Cleanup**: Periodic task every 5 minutes removes expired sessions

**Max Sessions**: 1000 (oldest removed when limit reached)

---

## Example Requests

### cURL - Analyze
````bash
curl -X POST http://localhost:8000/analyze/ \
  -H "Content-Type: application/json" \
  -d '{
    "scenario": "I am negotiating salary. They offered $55k but market is $60k. I have another offer at $50k.",
    "language": "en",
    "privacy_mode": false
  }'
````

### cURL - Refine
````bash
curl -X POST http://localhost:8000/analyze/550e8400-e29b-41d4-a716-446655440000/refine \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_id": "550e8400-e29b-41d4-a716-446655440000",
    "param_adjustments": {
      "bargaining_power": 0.7
    }
  }'
````

### Python - Analyze
````python
import httpx

async with httpx.AsyncClient(timeout=300.0) as client:
    response = await client.post(
        "http://localhost:8000/analyze/",
        json={
            "scenario": "Salary negotiation scenario...",
            "language": "en"
        }
    )
    result = response.json()
````