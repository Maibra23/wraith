# Wraith Project - Claude Context File

## Project Overview

**Wraith** is a strategic decision intelligence tool that applies game theory to competitive scenarios. Users describe situations in natural language; the system recommends optimal strategies with clear explanations.

**Status:** Day 1 Complete (Foundations) | Day 2 In Progress (LLM Integration)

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
| LLM | Qwen 2.5:8b via Ollama |
| Database | PostgreSQL (future), Redis (caching) |
| Frontend | Next.js 14, React, TypeScript, Tailwind |
| Testing | pytest, Playwright |
| Container | Docker, docker-compose |

---

## Key Directories

```
wraith/
├── specs/                          # Specifications (SOURCE OF TRUTH)
│   ├── 00-foundation/
│   │   ├── project_structure.md
│   │   ├── api_contracts.md
│   │   └── data_models.md
│   ├── 01-backend/
│   │   ├── llm/
│   │   │   ├── qwen_client.md      # LLM client spec
│   │   │   └── prompts.md          # Prompt templates spec
│   │   ├── verification/
│   │   └── engine/
│   ├── 02-frontend/
│   ├── 03-game-theory/
│   │   └── game_definitions.md     # Game types, characteristics, rules
│   └── 04-integration/
│
├── backend/
│   ├── src/
│   │   ├── api/                    # FastAPI routes
│   │   │   ├── main.py
│   │   │   └── routes/
│   │   ├── core/                   # Orchestration engine
│   │   │   └── analyzer.py
│   │   ├── llm/                    # LLM integration (Day 2)
│   │   │   ├── base.py             # Abstract LLM interface
│   │   │   ├── qwen_client.py      # Ollama/Qwen client
│   │   │   ├── service.py          # LLM service layer
│   │   │   └── prompts/            # Prompt templates
│   │   ├── solvers/                # Deterministic solvers (Day 3-4)
│   │   │   ├── base.py
│   │   │   ├── matrix.py
│   │   │   ├── zero_sum.py
│   │   │   ├── bargaining.py
│   │   │   └── ...
│   │   ├── verifiers/              # Solution verification (Day 4)
│   │   ├── game_theory/            # Game definitions (Day 1 ✅)
│   │   │   ├── definitions.py      # Enums, characteristics, router
│   │   │   └── rules.py            # Classification rules
│   │   ├── models/                 # Pydantic models (Day 1 ✅)
│   │   │   ├── requests.py
│   │   │   ├── responses.py
│   │   │   └── game.py
│   │   └── utils/
│   └── tests/
│       ├── unit/
│       └── integration/
│
├── frontend/
│   ├── app/
│   ├── components/
│   └── lib/
│
├── docs/
│   └── implementation-plan-v2.md   # Full implementation plan
│
└── docker-compose.yml
```

---

## Completed Work (Day 1)

### Phase 1.1: Project Setup ✅
- Directory structure created
- Docker Compose with Ollama
- Requirements files
- Basic documentation

### Phase 1.2: Data Models ✅
- `backend/src/models/requests.py` - API request models
- `backend/src/models/responses.py` - API response models
- `backend/src/models/game.py` - Game theory models (GameContext, etc.)

### Phase 1.3: Game Theory Definitions ✅
- `backend/src/game_theory/definitions.py`:
  - GameType enum (31 types)
  - SolutionConcept enum (21 concepts)
  - GameCharacteristics dataclass
  - GAME_CHARACTERISTICS registry
  - SolverRouter class
- `backend/src/game_theory/rules.py`:
  - ClassificationCriterion, GameClassificationRule
  - 25+ check functions
  - CLASSIFICATION_RULES registry
  - classify_game() function

---

## Current Phase (Day 2)

### Phase 2.1: LLM Base & Client
- Abstract LLM interface
- Qwen client via Ollama
- JSON extraction utilities

### Phase 2.2: Parsing Prompts
- ParsePrompt template
- JSON schema for GameContext
- Few-shot examples

### Phase 2.3: Classification & Explanation Prompts
- ClassifyPrompt for disambiguation
- ExplainPrompt for solution explanation
- AssumptionPrompt for surfacing assumptions

### Phase 2.4: LLM Service Layer
- LLMService orchestrator
- parse_scenario() method
- explain_solution() method
- Unit tests

---

## Key Models

### GameContext (from game.py)
```python
class GameContext(BaseModel):
    raw_scenario: str                           # Original text
    players: List[Player]                       # 2-5 players
    actions: Dict[str, List[str]]               # Player → actions
    payoffs: List[Payoff]                       # Known payoffs
    timing: str                                 # simultaneous/sequential/repeated
    information: str                            # complete/incomplete/asymmetric
    outside_options: Optional[Dict[str, float]] # BATNAs
    power_dynamics: Optional[str]
    constraints: List[str]
    confidence: float                           # 0.0-1.0
    ambiguities: List[str]
```

### GameType (from definitions.py)
31 game types including:
- Simultaneous: prisoners_dilemma, coordination_game, chicken, stag_hunt, zero_sum_game
- Sequential: nash_bargaining, ultimatum_game, stackelberg_competition
- Cooperative: coalition_game, cost_sharing_game
- Auctions: first_price_auction, second_price_auction
- Repeated: repeated_prisoners_dilemma
- Incomplete info: signaling_game, bayesian_game

### SolverRouter (from definitions.py)
Routes game types to solvers:
- MatrixGameSolver → PD, coordination, chicken, stag hunt
- ZeroSumSolver → matching pennies, zero-sum
- BargainingSolver → nash bargaining, rubinstein
- ExtensiveFormSolver → ultimatum, stackelberg
- CooperativeSolver → coalition, cost sharing
- AuctionSolver → all auction types

---

## Analysis Pipeline

```
User Scenario (text)
        │
        ▼
┌───────────────────┐
│  1. LLM PARSE     │ ← LLM extracts structure
│  (scenario→ctx)   │
└───────────────────┘
        │
        ▼
┌───────────────────┐
│  2. CLASSIFY      │ ← Rule-based + LLM disambiguation
│  (ctx→game_type)  │
└───────────────────┘
        │
        ▼
┌───────────────────┐
│  3. SOLVE         │ ← DETERMINISTIC (no LLM!)
│  (ctx→solution)   │
└───────────────────┘
        │
        ▼
┌───────────────────┐
│  4. VERIFY        │ ← DETERMINISTIC (no LLM!)
│  (solution check) │
└───────────────────┘
        │
        ▼
┌───────────────────┐
│  5. EXPLAIN       │ ← LLM generates explanation
│  (solution→text)  │
└───────────────────┘
        │
        ▼
   User Response
```

---

## Environment Variables

```bash
# Ollama/LLM
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:8b
LLM_TIMEOUT=60
LLM_MAX_RETRIES=3

# API
API_HOST=0.0.0.0
API_PORT=8000

# Database (future)
DATABASE_URL=postgresql://user:pass@localhost/wraith
REDIS_URL=redis://localhost:6379
```

---

## Testing Strategy

### Unit Tests
- Mock LLM client for deterministic tests
- Test each solver against textbook examples
- Test classification rules independently

### Integration Tests
- Full pipeline with real LLM (marked separately)
- API endpoint tests
- Session management tests

### E2E Tests
- User journeys through frontend
- Cross-browser testing

### Running Tests
```bash
# Unit tests only
pytest backend/tests/unit/ -v

# Integration tests (requires Ollama)
pytest backend/tests/integration/ -v -m integration

# All tests
pytest backend/tests/ -v

# With coverage
pytest backend/tests/ -v --cov=backend.src
```

---

## Common Commands

```bash
# Start Ollama
docker-compose up -d

# Pull Qwen model
docker exec ollama ollama pull qwen2.5:8b

# Run backend
cd backend && uvicorn src.api.main:app --reload

# Run frontend
cd frontend && npm run dev

# Run tests
pytest backend/tests/ -v
```

---

## Risk Mitigations

| Risk | Mitigation |
|------|------------|
| LLM produces wrong math | Deterministic solvers only |
| Game misclassification | Multi-stage classification + confidence |
| Slow response times | Caching + optimized solvers |
| User misunderstands | Clear explanations + confidence display |

---

## Implementation Schedule

| Day | Phase | Status |
|-----|-------|--------|
| 1 | Foundations (Setup, Models, Game Theory) | ✅ Complete |
| 2 | LLM Integration (Client, Prompts, Service) | 🔄 In Progress |
| 3 | Core Solvers (Matrix, Zero-Sum, Bargaining) | ⏳ Planned |
| 4 | Advanced Solvers & Verification | ⏳ Planned |
| 5 | Core Engine & API | ⏳ Planned |
| 6 | Frontend | ⏳ Planned |
| 7 | Integration & Polish | ⏳ Planned |

---

## Quick Reference

### Import Paths
```python
# Models
from backend.src.models.game import GameContext, Player, Payoff
from backend.src.models.requests import AnalyzeRequest
from backend.src.models.responses import AnalyzeResponse

# Game Theory
from backend.src.game_theory import GameType, SolutionConcept, SolverRouter
from backend.src.game_theory import GAME_CHARACTERISTICS, classify_game

# LLM (after Day 2)
from backend.src.llm import LLMService, QwenClient, LLMConfig
from backend.src.llm.prompts import ParsePrompt, ExplainPrompt

# Solvers (after Day 3)
from backend.src.solvers import MatrixGameSolver, BargainingSolver
```

### Key Functions
```python
# Classification
result = classify_game(context)  # Returns ClassificationResult

# Solver routing
solver_class = SolverRouter.get_solver_class(GameType.PRISONERS_DILEMMA)
requires_llm = SolverRouter.requires_llm(GameType.SIGNALING_GAME)

# Validation
missing = validate_game_characteristics()  # Should be []
unknown = validate_solver_routing()  # Should be []
```

---

## Contact & Resources

- Implementation Plan: `docs/implementation-plan-v2.md`
- Specifications: `specs/` directory
- Day 2 Prompts: `prompts/day-2-prompts.md`