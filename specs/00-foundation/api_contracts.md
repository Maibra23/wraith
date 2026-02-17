# API Contracts Specification

## Overview
This defines the exact HTTP API interface between frontend and backend.

## Core Endpoints

### POST /api/analyze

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
  "visualization": {
    "type": "matrix" | "tree" | "bar" | "none",
    "data": "object (structure depends on type)"
  },
  "metadata": {
    "processing_time_ms": "integer",
    "model_used": "string (e.g. Qwen3-4B-Instruct-2507-F16.gguf or claude-sonnet-4)",
    "verification_passed": "boolean"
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

### POST /api/refine

**Purpose**: Recalculate analysis with adjusted parameters

**Request Body**:
````json
{
  "analysis_id": "uuid string (required)",
  "param_adjustments": {
    "param_name": "float (new value)"
  }
}
````

**Success Response (200 OK)**:
Same structure as /api/analyze response

**Error Responses**:

**404 Not Found** - Analysis expired or invalid:
````json
{
  "error": {
    "code": "ANALYSIS_NOT_FOUND",
    "message": "Analysis not found or session expired (sessions last 1 hour)"
  }
}
````

---

### GET /health

**Purpose**: Check system health

**Response (200 OK)**:
````json
{
  "status": "healthy" | "degraded",
  "qwen": true | false,
  "uptime_seconds": "integer"
}
````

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

## Performance SLAs

| Endpoint | p50 | p95 | p99 | Timeout |
|----------|-----|-----|-----|---------|
| POST /analyze | 2s | 5s | 8s | 30s |
| POST /refine | 500ms | 1s | 2s | 10s |
| GET /health | 50ms | 100ms | 200ms | 1s |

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
curl -X POST http://localhost:8000/api/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "scenario": "I am negotiating salary. They offered $55k but market is $60k. I have another offer at $50k.",
    "language": "en",
    "privacy_mode": false
  }'
````

### cURL - Refine
````bash
curl -X POST http://localhost:8000/api/refine \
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

async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8000/api/analyze",
        json={
            "scenario": "Salary negotiation scenario...",
            "language": "en"
        }
    )
    result = response.json()
````