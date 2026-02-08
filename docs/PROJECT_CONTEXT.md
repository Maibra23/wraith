# Wraith Project - Context File

## Project Overview

**Wraith** is a strategic decision intelligence tool that applies game theory to competitive scenarios. Users describe situations in natural language; the system recommends optimal strategies with clear explanations and visualizations.

**Status:** Full stack complete. Backend (FastAPI, LLM, solvers, verifiers), frontend (Next.js), and integration are implemented. LLM: Hugging Face Inference API (primary) or Ollama when `USE_OLLAMA=1`.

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
| LLM | Hugging Face Inference API (primary; model registry + fallback chain), or Ollama (Qwen) when USE_OLLAMA=1 |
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
│   │   │   ├── base.py, service.py, exceptions.py
│   │   │   ├── hf_client.py       # HuggingFace InferenceClient (chat_completion; optional text_generation)
│   │   │   ├── qwen_client.py     # Ollama client
│   │   │   ├── stub_client.py
│   │   │   ├── model_registry.py  # Model chain, HF_MODEL_ID, fallbacks
│   │   │   └── prompts/ (parse, classify, explain, schemas)
│   │   ├── solvers/ (matrix, zero_sum, bargaining, extensive, cooperative, auction, fallback)
│   │   ├── verifiers/ (equilibrium_verifier, nash, bargaining)
│   │   ├── game_theory/ (definitions.py, rules.py)
│   │   ├── models/ (requests, responses, game, session, verification)
│   │   └── utils/ (cache, session, secrets, sanitize, validation, logging_config)
│   ├── scripts/
│   │   ├── e2e_hf_auto_model_report.py   # E2E with HF-selected model
│   │   └── (llm_chat_vs_text_generation_report.py if present)
│   ├── _verify_llm.py, test_hf.py
│   └── tests/ (unit/, integration/)
│
├── frontend/
│   ├── src/app/ (page, results/[sessionId], export, analyze)
│   ├── src/components/ (results, visualization, input, etc.)
│   ├── src/lib/ (api, constants), src/types/
│   └── e2e/ (Playwright specs)
│
├── docs/
│   ├── README.md, QUICKSTART.md, ARCHITECTURE.md, API.md
│   ├── END_TO_END_USER_JOURNEYS.md
│   ├── MODEL_REGISTRY.md, HUGGINGFACE_API_AND_E2E.md (if present)
│   ├── E2E_HF_AUTO_MODEL_REPORT.md, LLM_CHAT_VS_TEXT_GENERATION_REPORT.md
│   └── Security: SECURITY_GUIDE, SECURITY_AUDIT, SECURITY_CHECKLIST
│
├── scripts/ (verify_hf_token.py, validate-security.py, kill_dev_ports.py)
├── .env.example, Makefile, docker-compose.yml
└── docs/PROJECT_CONTEXT.md (this file)
```

---

## Completed Work

- **Foundations:** Data models (requests, responses, game), game theory definitions (GameType, rules, classifier), solver router.
- **LLM:** Base interface, HuggingFace client (chat_completion; optional complete_via_text_generation), Qwen/Ollama client, stub; model registry with fallback chain; HF_USE_AUTO_MODEL for router-selected model; prompts (parse, classify, explain, assumptions); LLMService (parse_scenario, disambiguate_classification, explain_solution, surface_assumptions).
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

### LLM Client Selection
- `HF_TOKEN` or `HUGGINGFACE_TOKEN` set → HuggingFaceClient (Inference API; model from registry or HF_MODEL_ID).
- `USE_OLLAMA=1` → QwenClient (Ollama).
- Otherwise → StubLLMClient (health_check false; analyze fails with clear message).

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
# LLM
HF_TOKEN=hf_...                    # Hugging Face; required for analysis (unless USE_OLLAMA=1)
HF_MODEL_ID=...                    # Optional override for primary model
HF_MODEL_FALLBACKS=...             # Optional comma-separated fallbacks
HF_USE_AUTO_MODEL=1                # Optional; let HF router select model (model=None, provider=auto)
USE_OLLAMA=1                       # Use local Ollama instead of HF
LLM_TIMEOUT=60
LLM_MAX_RETRIES=3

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

- **Unit:** `pytest backend/tests/unit/ -v`
- **Integration:** `pytest backend/tests/integration/ -v`
- **E2E (Playwright):** from frontend: `npx playwright test`
- **HF token:** `python scripts/verify_hf_token.py`
- **LLM verification:** `cd backend && python _verify_llm.py` (or with --ollama)

---

## Common Commands

```bash
# From repo root (see Makefile)
make help
make setup-env
make backend-install && make backend-run
make frontend-install && make frontend-dev
make verify-hf-token
make hf-check
make test
```

Backend: `cd backend && PYTHONPATH=.. uvicorn backend.src.api.main:app --reload --host 0.0.0.0 --port 8000`  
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
from backend.src.llm import get_llm_client, LLMService, HuggingFaceClient, QwenClient
from backend.src.core.analyzer import Analyzer
from backend.src.api.dependencies import get_analyzer, get_llm_service
```

### Key Docs
- **QUICKSTART.md** – Run backend and frontend locally or with Docker.
- **ARCHITECTURE.md** – System diagram, components, data flow.
- **API.md** – Endpoints, request/response shapes, errors.
- **END_TO_END_USER_JOURNEYS.md** – User flows and file references.
- **MODEL_REGISTRY.md** – LLM models and fallback strategy.
- **HUGGINGFACE_API_AND_E2E.md** – HF API usage, token limits, workflow (if present).
