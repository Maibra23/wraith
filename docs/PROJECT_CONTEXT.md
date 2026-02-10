# Wraith Project - Context File

## Project Overview

**Wraith** is a strategic decision intelligence tool that applies game theory to competitive scenarios. Users describe situations in natural language; the system recommends optimal strategies with clear explanations and visualizations.

**Status:** Full stack complete. Backend (FastAPI, local LLM, solvers, verifiers), frontend (Next.js), and integration are implemented. LLM: Local inference via llama-cpp-python with Qwen3 GGUF models (GPU/CPU fallback).

---

## Core Design Principle

> **"LLM for language, deterministic code for math."**

| Component | LLM Does | LLM Does NOT |
|-----------|----------|--------------|
| **Parsing** | Extract structure from text | Invent payoff values |
| **Classification** | Disambiguate close candidates | Override rule-based results |
| **Solving** | Nothing | Calculate equilibria |
| **Explanation** | Generate readable output | Verify solutions |
| **Verification** | Nothing | Check mathematical correctness |

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.10+, FastAPI, Pydantic |
| LLM | llama-cpp-python with Qwen3 GGUF models (local inference, GPU/CPU fallback) |
| Database | Redis optional (rate limit, session); PostgreSQL future |
| Frontend | Next.js 14 (App Router), React, TypeScript, Tailwind |
| Testing | pytest (unit + integration), Playwright (e2e) |
| Container | Docker, docker-compose |

---

## Key Directories

```
wraith/
├── specs/                          # Specifications
│   ├── 00-foundation/
│   ├── 01-backend/ (llm, engine, solvers, verification)
│   ├── 02-frontend/
│   ├── 03-game-theory/
│   └── 04-integration/
│
├── backend/
│   ├── src/
│   │   ├── api/
│   │   │   ├── main.py
│   │   │   ├── dependencies.py
│   │   │   ├── routes/ (analyze.py, refine.py)
│   │   │   ├── middleware/ (auth, rate_limit, security_headers, error_handler)
│   │   │   └── visualization_builder.py
│   │   ├── core/
│   │   │   └── analyzer.py
│   │   ├── llm/
│   │   │   ├── __init__.py        # LLM provider factory
│   │   │   ├── base.py            # Base LLM interface
│   │   │   ├── service.py         # LLMService (parse, classify, explain)
│   │   │   ├── local_provider.py  # LocalLLMProvider (llama-cpp-python, Qwen3 GGUF)
│   │   │   ├── config.py          # LLM configuration (WRAITH_* env vars)
│   │   │   └── prompts/ (parse.py, classify.py, explain.py)
│   │   ├── solvers/ (matrix, zero_sum, bargaining, extensive, cooperative, auction, fallback)
│   │   ├── verifiers/ (equilibrium_verifier, nash, bargaining)
│   │   ├── game_theory/ (definitions.py, rules.py)
│   │   ├── models/ (requests, responses, game, session, verification)
│   │   └── utils/ (cache, session, secrets, sanitize, validation, logging_config)
│   ├── scripts/
│   │   └── run_e2e_timing.py      # E2E timing and performance tests
│   ├── test_llm_direct.py, test_real_llm.py, test_api.ps1
│   └── tests/ (unit/, integration/)
│
├── frontend/
│   ├── src/app/ (page, results/[sessionId], export, analyze)
│   ├── src/components/ (results, visualization, input, etc.)
│   ├── src/lib/ (api, constants), src/types/
│   └── e2e/ (Playwright specs)
│
├── docs/
│   ├── README.md, QUICKSTART.md, ARCHITECTURE.md, API.md, PROJECT_CONTEXT.md
│   ├── END_TO_END_USER_JOURNEYS.md
│   ├── VISUALIZATION_COVERAGE.md
│   ├── LOCAL_LLM_ISSUES_AND_FIXES.md
│   └── SECURITY.md (consolidated security guide)
│
├── scripts/ (verify_hf_token.py, validate-security.py, kill_dev_ports.py)
├── .env.example, Makefile, docker-compose.yml
└── docs/PROJECT_CONTEXT.md (this file)
```

---

## Completed Work

- **Foundations:** Data models (requests, responses, game), game theory definitions (GameType, rules, classifier), solver router.
- **LLM:** Base interface, LocalLLMProvider (llama-cpp-python with Qwen3 GGUF models, GPU/CPU fallback, 90% VRAM cap, Qwen3 thinking tag handling); config (WRAITH_* env vars); prompts (parse, classify, explain); LLMService (parse_scenario, disambiguate_classification, explain_solution, surface_assumptions).
- **Solvers:** Matrix, zero-sum, bargaining, extensive, cooperative, auction, fallback.
- **Verifiers:** Equilibrium verifier, Nash and bargaining verifiers.
- **Core engine:** Analyzer (parse → classify → [disambiguate] → solve → verify → explain → assumptions).
- **API:** FastAPI app; POST /analyze, GET /analyze/{id}, POST /analyze/{id}/refine; /health, /health/llm; rate limiting, optional API key (X-API-Key), CORS, security headers, error handlers; session store and response cache.
- **Frontend:** Next.js app with input page, results (recommendation, tabs, visualizations), export; API client with retries.
- **Security:** Input sanitization, rate limits, secret management framework, security docs.
- **Docs:** QUICKSTART, ARCHITECTURE, API, END_TO_END_USER_JOURNEYS, MODEL_REGISTRY, security guides; HF API and E2E reports.

---

## Key Models

### GameContext (from models/game.py)
- raw_scenario, players, actions, payoffs, timing, information, outside_options, power_dynamics, constraints, confidence, ambiguities.

### GameType (from game_theory/definitions.py)
Many types including prisoners_dilemma, coordination_game, nash_bargaining, zero_sum_game, first_price_auction, etc. SolverRouter maps game types to solvers.

### LLM Provider
- **LocalLLMProvider** (default): Local inference with llama-cpp-python + Qwen3 GGUF models
  - GPU/CPU fallback based on VRAM availability
  - 90% VRAM cap (`max_gpu_usage` config)
  - Qwen3 thinking tag handling (`<think>...</think>`)
  - Config: `backend/src/llm/config.py` (env vars with `WRAITH_` prefix)
  - Provider: `backend/src/llm/local_provider.py`

---

## Analysis Pipeline

```
User Scenario (text)
        │
        ▼
  1. LLM PARSE (scenario → GameContext)
        │
        ▼
  2. CLASSIFY (rule-based + optional LLM disambiguation if confidence < 0.6)
        │
        ▼
  3. SOLVE (deterministic solver by game type)
        │
        ▼
  4. VERIFY (deterministic)
        │
        ▼
  5. EXPLAIN + SURFACE ASSUMPTIONS (LLM)
        │
        ▼
  Session store + cache → Response (analysis_id, classification, solution, explanation, visualization, metadata)
```

---

## Environment Variables

```bash
# LLM Configuration (WRAITH_ prefix)
WRAITH_MODEL_PATH=/path/to/qwen3-8b-q4_k_m.gguf      # Path to GGUF model file
WRAITH_N_CTX=8192                                    # Context window size
WRAITH_N_THREADS=8                                   # CPU threads
WRAITH_N_GPU_LAYERS=35                               # GPU layers (0 for CPU-only)
WRAITH_TEMPERATURE=0.7                               # Sampling temperature
WRAITH_TOP_P=0.9                                     # Nucleus sampling
WRAITH_MAX_TOKENS=2048                               # Max output tokens
WRAITH_VERBOSE=false                                 # Debug logging

# API
API_HOST=0.0.0.0
API_PORT=8000
FRONTEND_URL=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:8000   # Frontend

# Rate limiting
RATE_LIMIT_STORAGE=memory://       # or redis://localhost:6379
RATE_LIMIT_DEFAULT=100/minute
RATE_LIMIT_ANALYZE=10/minute
RATE_LIMIT_HEALTH=60/minute

# Auth (optional)
API_KEYS=key1,key2                 # When set, X-API-Key required

# Optional
REDIS_URL=redis://localhost:6379
SECRETS_BACKEND=env
```

---

## Testing

- **Unit:** `python -m pytest backend/tests/unit/ -v`
- **Integration:** `python -m pytest backend/tests/integration/ -v`
- **All tests:** `python -m pytest backend/tests/ -v`
- **E2E (Playwright):** from frontend: `npx playwright test`
- **LLM verification:** `cd backend && python test_llm_direct.py` or `python test_real_llm.py`
- **API test:** `.\test_api.ps1` (Windows) or equivalent curl commands

---

## Common Commands

```bash
# From repo root
# Backend
cd backend && pip install -r requirements.txt
python run_backend.py                                     # Development server

# Frontend
cd frontend && npm install
npm run dev                                               # Development server

# Testing
python -m pytest backend/tests/ -v                        # All tests
python test_llm_direct.py                                 # Test LLM directly
```

Backend: `python run_backend.py` (uses `WRAITH_*` env vars from `.env`)
Frontend: `cd frontend && npm run dev`

---

## Quick Reference

### Import Paths
```python
from backend.src.models.game import GameContext, Player, Payoff
from backend.src.models.requests import AnalyzeRequest, RefineRequest
from backend.src.models.responses import AnalysisResponse
from backend.src.game_theory.definitions import GameType, GAME_CHARACTERISTICS
from backend.src.game_theory.rules import GameClassifier
from backend.src.llm import LLMService
from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.llm.config import get_llm_config
from backend.src.core.analyzer import Analyzer
from backend.src.api.dependencies import get_analyzer, get_llm_service
```

### Key Docs
- **QUICKSTART.md** – Run backend and frontend locally or with Docker.
- **ARCHITECTURE.md** – System diagram, components, data flow.
- **API.md** – Endpoints, request/response shapes, errors.
- **END_TO_END_USER_JOURNEYS.md** – User flows and file references.
- **VISUALIZATION_COVERAGE.md** – Complete visualization system (all 35 game types, 7 viz types).
- **LOCAL_LLM_ISSUES_AND_FIXES.md** – Troubleshooting local LLM setup.
- **SECURITY.md** – Consolidated security guide (prompt injection, rate limiting, deployment).
