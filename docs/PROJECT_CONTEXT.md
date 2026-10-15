# Wraith Project - Context File

## Project Overview

**Wraith** is a strategic decision intelligence tool that applies game theory to competitive scenarios. Users describe situations in natural language; the system recommends optimal strategies with clear explanations and visualizations.

**Status:** Full stack complete. Backend (FastAPI, local LLM, solvers, verifiers), frontend (Next.js), and integration are implemented. LLM: Local inference via llama-cpp-python with Qwen3 GGUF models (GPU/CPU fallback).

---

## Core Design Principle

> **"LLM for language, deterministic code for math."**

| Component | LLM Does | LLM Does NOT |
|-----------|----------|--------------|
| **Parsing** | Extract structure from text (players, actions, payoffs, timing, BATNAs) | Invent payoff values or guess missing data |
| **Classification** | Disambiguate close candidates when confidence < 0.6 | Override rule-based results; classification is rule-first |
| **Solving** | Nothing | All equilibria, Nash splits, bargaining solutions are computed by solvers |
| **Explanation** | Generate readable markdown (summary, action, outcome, caveats) | Verify solutions or compute math |
| **Verification** | Nothing | Nash conditions, bargaining feasibility are checked by verifiers |

**Why:** LLMs are strong at language understanding but unreliable at arithmetic and formal logic. Math errors in equilibria would undermine trust. Keeping solving and verification deterministic ensures correctness.

---

## End-to-End Workflow (User to Displayed Result)

### 1. User Input (Frontend)

- **Page:** `frontend/src/app/page.tsx`
- **Components:** HeroSection, ScenarioInput, QuickExamples, ExampleTemplates, AnalysisProgress
- **Flow:** User types scenario (min 10 chars) → clicks "Analyze scenario" → `analyzeScenario(scenario)` from `frontend/src/lib/api.ts`
- **API call:** POST `/analyze/` with `{ scenario }` body. Timeout: 600s (10 min).

### 2. Backend Receives Request

- **Entry:** `backend/src/api/main.py` → `analyze_router` from `backend/src/api/routes/analyze.py`
- **Middleware order:** Request ID → GZip → Security headers → API key auth (if API_KEYS set) → CORS
- **Route:** POST `/analyze/` → `analyze_scenario()` → Depends on `get_analyzer`, `get_session_store`, `get_provider`
- **Dependencies:** `backend/src/api/dependencies.py` wires Analyzer (LLM + SolverFactory + EquilibriumVerifier + SessionStore)

### 3. Analysis Pipeline (Analyzer)

- **File:** `backend/src/core/analyzer.py`
- **PipelineContext:** `backend/src/core/pipeline_context.py` — carries upstream results (parse stats, classification, solver name, verification status) so the explanation LLM can reference them.

**Step 1 — Parse (LLM):**
- `LLMService.parse_scenario(scenario)` → `LocalLLMProvider.complete_json()` with `ParsePrompt`
- Output: JSON matching `GameContext` (players, actions, payoffs, timing, information, outside_options, etc.)
- Optional structures the solvers prefer when present: `group_payoff_rule` (3-10 player games: payoff by own action and TOTAL number choosing the counted action, or given as `amounts` that code expands), `payoff_components` (2-3 player simultaneous games: each fixed amount once, with the choices it depends on; code sums them into the table), `price_negotiation` (buyer max / seller min), `signaling` (sender types, priors, payoff per type x message x response; or `amounts` that code expands: worth/pay/message costs for a signal before a payment, or `by_type_response` for cheap talk; amounts not stated in the text are rejected). Payoffs need not be money: stated ratings, grades and minutes are used as given; word rankings ("best", "worst") are scored 0-10 in order. Incomplete ones are dropped, never fatal. Payoffs written as symbols ("x") are dropped with a warning.
- The amounts instructions are left out of the prompt for "split a shared cost/gain" scenarios (they pulled those away from coalition values in live tests).
- Optional payoff check against the text (`WRAITH_PAYOFF_AUDIT=off|warn|fix`, default off: measured unreliable at auto-fixing)
- No numbers at all and no rule match -> HTTP 422 "Not enough detail" instead of a guessed game
- PipelineContext records: num_players, num_payoffs

**Step 2 — Classify (Rule-based + optional LLM):**
- `GameClassifier.classify(context)` in `backend/src/game_theory/rules.py`
- Rule-based: checks player count, timing, keywords, structure → returns GameType + confidence + reasoning
- If confidence < 0.6: `LLMService.disambiguate_classification(context, candidates)` picks among top candidates
- PipelineContext records: game_type, confidence, reasoning

**Step 3 — Solve (Deterministic):**
- `SolverFactory.solve(context, game_type)` in `backend/src/solvers/factory.py`
- Factory routes by GameType to: ZeroSumSolver, MatrixGameSolver, BargainingSolver (incl. ultimatum), ExtensiveFormSolver, CooperativeSolver, AuctionSolver, NPlayerGameSolver (public goods, commons, volunteer, minority)
- Fallbacks: repeated games → matrix (stage game + folk-theorem cooperation threshold); signaling → extensive
- Solvers never invent payoffs (no textbook payoffs for incomplete tables): when the parsed context lacks what a correct answer needs they fail with a reason, and HybridSolverFactory falls back to the LLM solver (marked unverified). Every game type has an LLM fallback.
- Returns `SolverResult` with equilibrium or bargaining_solution
- PipelineContext records: solver_name

**Step 4 — Verify (Deterministic):**
- `EquilibriumVerifier.verify_equilibrium()` or `verify_bargaining()` in `backend/src/verifiers/equilibrium_verifier.py`
- Nash: checks no profitable unilateral deviation (pure, 2- and N-player) or indifference (mixed, exact probabilities)
- Subgame perfect: backward-induction check (a simultaneous Nash check would reject a leader's commitment advantage)
- Shapley, auction and repeated-game results: skipped (not strategy profiles over the action matrix)
- Bargaining: checks feasibility and constraints
- PipelineContext records: status, scope

**Step 5 — Explain + Assumptions (LLM):**
- `LLMService.surface_assumptions()` → returns critical_assumptions, adjustable_parameters (sliders)
- `LLMService.explain_solution()` → receives context, solution, assumptions, and `pipeline_summary=pipe_ctx.summary_for_explanation()` for richer output
- Output: markdown with ## headers parsed into summary, action, opponent_perspective, outcome, insights, caveats

### 4. Visualization Builder

- **File:** `backend/src/api/visualization_builder.py`
- **Function:** `build_visualizations(context, solution, classification_name)`
- **Logic:** Routes by game type category (classic 2×2, bargaining, sequential, repeated, multi-player, signaling, auction, cooperative)
- **Output:** List of `Visualization` objects with type, title, description, data, priority (primary/secondary/advanced)
- **Viz types:** matrix, bar, game_tree, pareto_frontier, timeline, strategy_simplex, shapley_breakdown, bid_strategy, none

### 5. Response Formatting

- **Function:** `_format_response(analysis_result)` in `backend/src/api/routes/analyze.py`
- **Converts:** Internal `AnalysisResult` → `AnalysisResponse` (Pydantic)
- **Sections:** classification, solution (recommended_strategy, expected_outcome, equilibrium), explanation (parsed sections), interactive_params, visualization, metadata, warnings
- **Stores:** `session_store.save(analysis_result)` for GET and refine

### 6. Frontend Receives and Caches

- **API:** `analyzeScenario()` returns full `AnalysisResult`; `cacheAnalysis(data)` writes to sessionStorage under `wraith:analysis:{analysis_id}`
- **Navigation:** `router.push(/results/${analysis_id})` — avoids second GET because cache is checked first

### 7. Results Page Display

- **Page:** `frontend/src/app/results/[sessionId]/page.tsx` → renders `ResultsPageContent`
- **File:** `frontend/src/components/results/results-page-content.tsx`
- **Data source:** `getCachedAnalysis(sessionId)` first; if miss, `getAnalysis(sessionId)` (GET `/analyze/{id}`)

**Display order (4 main sections):**

1. **Recommendation** — GameTypeBadge (game type, confidence, tooltip reasoning) + RecommendationCard (strategy, outcome, verified badge, equilibrium)
2. **Visualizations** — VisualizationTabs: primary/secondary/advanced tabs; each tab routes by `type` to PayoffMatrix, LazyPayoffChart, GameTree, ParetoFrontier, StrategyTimeline, StrategySimplex, ShapleyBreakdown, BidStrategyChart
3. **Explanation** — ExplanationPanel: 6 collapsible sections (Situation Summary, Recommended Action, Opponent's Perspective, Expected Outcome, Key Insights, Important Caveats) + Assumptions list
4. **What-if Explorer** — AssumptionSliders: sliders from interactive_params; on change, calls refine → POST `/analyze/{id}/refine` → updates data and cache

**Check our reading:** below the recommendation, every number read from the scenario (a table for two-player games). Editing one calls POST `/analyze/{id}/reading`, which re-solves with no AI call; the explanation is then flagged as written for the original numbers.

**Warnings:** Shown in a separate card when `response.warnings` is non-empty (e.g., BATNA coercion, verification skipped).

---

## Component Reference

### Backend Components

| Component | Location | Purpose | Interactions |
|-----------|----------|---------|--------------|
| **main.py** | api/main.py | FastAPI app, lifespan, middleware, routers | Loads .env, initializes LLM on startup, mounts analyze + health routers |
| **dependencies.py** | api/dependencies.py | DI: SolverFactory, EquilibriumVerifier, SessionStore, LLMService, Analyzer | lru_cache singletons; Analyzer gets llm_service, solver_factory, verifier, session_store |
| **analyze routes** | api/routes/analyze.py | POST /, GET /{id}, POST /{id}/refine | Uses get_analyzer, get_session_store; _format_response converts internal result to AnalysisResponse |
| **visualization_builder** | api/visualization_builder.py | build_visualizations() | Called after pipeline; routes by GameType category; returns Visualization[] |
| **Analyzer** | core/analyzer.py | Orchestrates parse→classify→solve→verify→explain | Uses LLMService, SolverFactory, EquilibriumVerifier; PipelineContext for explanation |
| **PipelineContext** | core/pipeline_context.py | Carries stage results through pipeline | record_stage(), get_stage(), summary_for_explanation() |
| **LLMService** | llm/service.py | parse_scenario, disambiguate_classification, explain_solution, surface_assumptions | Uses LocalLLMProvider + ParsePrompt, ClassifyPrompt, ExplainPrompt, AssumptionPrompt |
| **LocalLLMProvider** | llm/local_provider.py | llama-cpp-python, Qwen3 GGUF | complete_json() with schema; GPU/CPU fallback; 90% VRAM cap; Qwen3 thinking tag handling |
| **SolverFactory** | solvers/factory.py | solve(context, game_type) | Routes to ZeroSum, Matrix, Bargaining, Extensive, Cooperative, Auction, NPlayer; fallbacks for repeated/signaling |
| **EquilibriumVerifier** | verifiers/equilibrium_verifier.py | verify_equilibrium, verify_bargaining | Nash (pure/mixed), bargaining feasibility |
| **GameClassifier** | game_theory/rules.py | classify(context) | Rule-based; returns ClassificationResult (game_type, confidence, reasoning) |
| **SessionStore** | utils/session.py | save(), get() | In-memory; TTL 60 min; stores AnalysisResult by session_id |
| **Cache** | utils/cache.py | get/set/delete | In-memory; 1h TTL for GET analysis responses; invalidated on refine |

### Frontend Components

| Component | Location | Purpose | Data Source |
|-----------|----------|---------|-------------|
| **page (input)** | src/app/page.tsx | Home: scenario input, analyze button | ScenarioInput value; analyzeScenario() |
| **results page** | src/app/results/[sessionId]/page.tsx | Wrapper for ResultsPageContent | sessionId from URL |
| **ResultsPageContent** | components/results/results-page-content.tsx | Main results layout | getCachedAnalysis / getAnalysis |
| **GameTypeBadge** | components/results/game-type-badge.tsx | Game type + confidence + tooltip | classification |
| **RecommendationCard** | components/results/recommendation-card.tsx | Strategy, outcome, verified | solution, metadata |
| **VisualizationTabs** | components/visualization/visualization-tabs.tsx | Tabs by priority; routes by type | visualization[] |
| **PayoffMatrix, GameTree, etc.** | components/visualization/*.tsx | Render viz by type | visualization[].data |
| **ExplanationPanel** | components/results/explanation-panel.tsx | 6 sections + assumptions | explanation |
| **AssumptionSliders** | components/results/assumption-sliders.tsx | Sliders; refine on change | interactive_params; refineAnalysis() |
| **InlineExportMenu** | components/export/inline-export-menu.tsx | Export PDF/JSON/Markdown | sessionId, data |
| **api.ts** | lib/api.ts | analyzeScenario, getAnalysis, refineAnalysis, cache helpers | API_URL from constants |

### Data Models

**GameContext** (backend/src/models/game.py):
- raw_scenario, players, actions, payoffs, timing, information, outside_options, power_dynamics, constraints, confidence, ambiguities, coercion_warnings

**AnalysisResponse** (backend/src/models/responses.py):
- analysis_id, classification, solution, explanation, interactive_params, visualization, metadata, warnings

**Frontend AnalysisResult** (src/types/analysis.ts): Mirrors AnalysisResponse; used for API responses and component props.

---

## Why Results Display This Way

- **Recommendation first:** The main answer (strategy + outcome) is the primary value; placed at top as hero.
- **Verified badge:** Builds trust; users see that the math was checked (Nash, bargaining).
- **Visualizations by priority:** Primary = most informative for game type; secondary/advanced reduce cognitive load.
- **Explanation in sections:** Structured (summary, action, outcome, caveats) makes scanning easier than one blob.
- **What-if Explorer:** Enables sensitivity analysis without re-typing the scenario.
- **Session cache:** POST returns full response; results page reads from cache first → no redundant GET, faster navigation.
- **Warnings card:** Surfaces coercion or verification issues without blocking the result.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.10+, FastAPI, Pydantic |
| LLM | llama-cpp-python with Qwen3 GGUF models (local inference, GPU/CPU fallback) |
| Storage | In-memory (SessionStore, cache); Redis optional via RATE_LIMIT_STORAGE |
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind |
| Charts | Recharts (lazy-loaded) |
| Animations | Framer Motion |
| Testing | pytest (backend), Playwright (e2e) |
| Container | Docker, docker-compose |

---

## Directory Structure

```
wraith/
├── backend/
│   ├── src/
│   │   ├── api/           main, dependencies, routes/analyze, health, middleware, visualization_builder
│   │   ├── core/          analyzer, pipeline_context
│   │   ├── llm/           service, local_provider, config, prompts/ (parse, classify, explain)
│   │   ├── solvers/       factory, matrix, zero_sum, bargaining, extensive, cooperative, auction, fallback
│   │   ├── verifiers/     equilibrium_verifier, nash, bargaining, equilibrium, format_bridge, status
│   │   ├── game_theory/   definitions (GameType), rules (GameClassifier)
│   │   ├── models/        requests, responses, game, session, verification
│   │   └── utils/         cache, session, secrets, sanitize, validation, logging_config, warning_collector
│   ├── scripts/           benchmark_llm_models, run_e2e_timing
│   └── tests/             unit, integration (e.g. test_results_integration_contract)
├── frontend/
│   ├── src/
│   │   ├── app/           page, results/[sessionId], export/[sessionId], layout, error, not-found
│   │   ├── components/    results, visualization, input, export, layout, ui
│   │   ├── lib/           api, constants, animations, utils
│   │   ├── types/         analysis
│   │   └── hooks/         use-toast
│   └── app/               Legacy/alternate; primary app lives in src/app
├── docs/                  README, QUICKSTART, ARCHITECTURE, API, END_TO_END_USER_JOURNEYS, etc.
├── specs/                 Technical specs (00-foundation through 04-integration)
├── scripts/               validate-security, kill_dev_ports, verify_hf_token
├── .env.example, Makefile, docker-compose.yml, run_backend.py
```

---

## Environment Variables

```bash
# LLM (WRAITH_ prefix)
WRAITH_MODEL_DIR=C:\wraith-llm\models
WRAITH_PRIMARY_MODEL=Qwen3-4B-Instruct-2507-F16.gguf
WRAITH_FALLBACK_MODEL=Qwen3-8B-Q8_0.gguf
WRAITH_CTX_SIZE=8192
WRAITH_GPU_LAYERS=-1
WRAITH_TEMPERATURE=0.7
WRAITH_MAX_TOKENS=2048
WRAITH_INFERENCE_TIMEOUT=300   # Per-call LLM inference timeout in seconds (default 300s)

# API
API_HOST=0.0.0.0
API_PORT=8000
FRONTEND_URL=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:8000   # Frontend

# Rate limiting (RATE_LIMIT_STORAGE=memory:// or redis://...)
RATE_LIMIT_STORAGE=memory://
RATE_LIMIT_DEFAULT=100/minute
RATE_LIMIT_ANALYZE=10/minute
RATE_LIMIT_HEALTH=60/minute

# Auth (optional)
API_KEYS=key1,key2   # When set, X-API-Key required
```

---

## Testing

- **Backend:** `python -m pytest backend/tests/ -v` (from repo root)
- **E2E:** `cd frontend && npx playwright test`
- **LLM:** `cd backend && python test_llm_direct.py` or `python test_real_llm.py`

---

## Common Commands

```bash
# Backend
python run_backend.py   # or: uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000

# Frontend
cd frontend && npm run dev
```

---

## Key Docs

- **QUICKSTART.md** — Run locally or Docker
- **ARCHITECTURE.md** — System diagram, components, data flow
- **API.md** — Endpoints, request/response shapes, errors
- **END_TO_END_USER_JOURNEYS.md** — User flows and file references
- **RESULTS_FLOW_AND_INTEGRATION.md** — How results are presented, frontend-backend contract
- **LOCAL_LLM_ISSUES_AND_FIXES.md** — Troubleshooting local LLM
- **SECURITY.md** — Security guide
- **CHANGE_REPORT_2026-10.md** — October 2026 fixes, engine and visualization audit, suggestions
